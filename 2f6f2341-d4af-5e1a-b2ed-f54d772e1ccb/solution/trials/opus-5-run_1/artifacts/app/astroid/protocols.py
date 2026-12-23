# Licensed under the LGPL: https://www.gnu.org/licenses/old-licenses/lgpl-2.1.en.html
# For details: https://github.com/pylint-dev/astroid/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/astroid/blob/main/CONTRIBUTORS.txt

"""This module contains a set of functions to handle python protocols for nodes
where it makes sense.
"""

from __future__ import annotations

import collections
import itertools
import operator as operator_mod
import re
import string
from collections.abc import Callable, Generator, Iterator, Sequence
from typing import TYPE_CHECKING, Any, TypeVar

from astroid import bases, decorators, nodes, util
from astroid.builder import extract_node
from astroid.const import Context
from astroid.context import InferenceContext, copy_context
from astroid.exceptions import (
    AstroidIndexError,
    AstroidTypeError,
    AttributeInferenceError,
    InferenceError,
    MroError,
    NoDefault,
)
from astroid.nodes import node_classes

if TYPE_CHECKING:
    _TupleListNodeT = TypeVar("_TupleListNodeT", nodes.Tuple, nodes.List)
    from astroid.typing import (
        ConstFactoryResult,
        InferenceResult,
        SuccessfulInferenceResult,
    )

_CONTEXTLIB_MGR = "contextlib.contextmanager"

_MAX_INFERRED_SIZE = 10_000
"""Ceiling, in characters or elements, above which inference declines to
construct a value and yields :data:`astroid.util.Uninferable` instead."""

_UNARY_OPERATORS: dict[str, Callable[[Any], Any]] = {
    "+": operator_mod.pos,
    "-": operator_mod.neg,
    "~": operator_mod.invert,
    "not": operator_mod.not_,
}


def _infer_unary_op(obj: Any, op: str) -> ConstFactoryResult:
    """Perform unary operation on `obj`, unless it is `NotImplemented`.

    Can raise TypeError if operation is unsupported.
    """
    if obj is NotImplemented:
        value = obj
    else:
        func = _UNARY_OPERATORS[op]
        value = func(obj)
    return nodes.const_factory(value)


def tuple_infer_unary_op(self, op):
    return _infer_unary_op(tuple(self.elts), op)


def list_infer_unary_op(self, op):
    return _infer_unary_op(self.elts, op)


def set_infer_unary_op(self, op):
    return _infer_unary_op(set(self.elts), op)


def const_infer_unary_op(self, op):
    return _infer_unary_op(self.value, op)


def dict_infer_unary_op(self, op):
    return _infer_unary_op(dict(self.items), op)


# Binary operations

BIN_OP_IMPL = {
    "+": lambda a, b: a + b,
    "-": lambda a, b: a - b,
    "/": lambda a, b: a / b,
    "//": lambda a, b: a // b,
    "*": lambda a, b: a * b,
    "**": lambda a, b: a**b,
    "%": lambda a, b: a % b,
    "&": lambda a, b: a & b,
    "|": lambda a, b: a | b,
    "^": lambda a, b: a ^ b,
    "<<": lambda a, b: a << b,
    ">>": lambda a, b: a >> b,
    "@": operator_mod.matmul,
}
for _KEY, _IMPL in list(BIN_OP_IMPL.items()):
    BIN_OP_IMPL[_KEY + "="] = _IMPL


def _parse_percent_specifiers(fmt: str) -> Iterator[dict[str, Any]]:
    """Yield a description of every conversion specifier in a ``%`` format string.

    Each description holds the mapping ``key`` (or None), the ``width`` and the
    ``precision`` (an int, the string ``"*"`` or None) and the conversion
    character.
    """
    i = 0
    length = len(fmt)
    while i < length:
        if fmt[i] != "%":
            i += 1
            continue
        i += 1
        if i >= length:
            return

        key: str | None = None
        if fmt[i] == "(":
            # The mapping key may itself contain balanced parentheses.
            depth = 1
            i += 1
            start = i
            while i < length:
                if fmt[i] == "(":
                    depth += 1
                elif fmt[i] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                i += 1
            key = fmt[start:i]
            i += 1

        while i < length and fmt[i] in "-+ #0":
            i += 1

        width: int | str | None = None
        if i < length and fmt[i] == "*":
            width = "*"
            i += 1
        else:
            start = i
            while i < length and fmt[i].isdigit():
                i += 1
            if i > start:
                width = int(fmt[start:i])

        precision: int | str | None = None
        if i < length and fmt[i] == ".":
            i += 1
            if i < length and fmt[i] == "*":
                precision = "*"
                i += 1
            else:
                start = i
                while i < length and fmt[i].isdigit():
                    i += 1
                precision = int(fmt[start:i]) if i > start else 0

        while i < length and fmt[i] in "hlL":
            i += 1

        conversion = fmt[i] if i < length else ""
        i += 1
        yield {
            "key": key,
            "width": width,
            "precision": precision,
            "conversion": conversion,
        }


def _percent_interpolation_too_large(fmt: str | bytes, values: Any) -> bool:
    """Return whether ``fmt % values`` would build an oversized value."""
    text = fmt.decode("latin-1") if isinstance(fmt, bytes) else fmt
    if isinstance(values, tuple):
        positional: tuple[Any, ...] = values
    elif isinstance(values, dict):
        positional = ()
    else:
        positional = (values,)

    total = len(text)
    index = 0
    for spec in _parse_percent_specifiers(text):
        if spec["conversion"] == "%":
            continue
        sizes: list[int | str | None] = [spec["width"], spec["precision"]]
        resolved: list[int | None] = []
        for size in sizes:
            if size == "*":
                if index < len(positional) and isinstance(positional[index], int):
                    resolved.append(positional[index])
                else:
                    resolved.append(None)
                index += 1
            elif isinstance(size, int):
                resolved.append(size)
            else:
                resolved.append(None)
        if spec["key"] is None:
            index += 1
        for size in resolved:
            if size is None:
                continue
            if abs(size) > _MAX_INFERRED_SIZE:
                return True
            total += abs(size)
        if total > _MAX_INFERRED_SIZE:
            return True
    return total > _MAX_INFERRED_SIZE


def _const_values_for_interpolation(
    other: InferenceResult, context: InferenceContext | None = None
) -> tuple[bool, Any]:
    """Return ``(ok, value)`` with the runtime value standing in for ``other``."""
    if isinstance(other, nodes.Const):
        return True, other.value
    if isinstance(other, nodes.Tuple):
        if any(isinstance(elt, util.UninferableBase) for elt in other.elts):
            return False, None
        elements = []
        for elt in other.elts:
            inferred = util.safe_infer(elt, context)
            if not isinstance(inferred, nodes.Const):
                return False, None
            elements.append(inferred.value)
        return True, tuple(elements)
    if isinstance(other, nodes.Dict):
        mapping = {}
        for key, value in other.items:
            inferred_key = util.safe_infer(key, context)
            inferred_value = util.safe_infer(value, context)
            if not isinstance(inferred_key, nodes.Const) or not isinstance(
                inferred_value, nodes.Const
            ):
                return False, None
            mapping[inferred_key.value] = inferred_value.value
        return True, mapping
    return False, None


def infer_str_interpolation(
    instance: nodes.Const,
    other: InferenceResult,
    context: InferenceContext | None = None,
) -> tuple[ConstFactoryResult | util.UninferableBase, ...]:
    """Infer the result of old style ``%`` interpolation.

    Handles both string and bytes templates and declines to build a value
    larger than :data:`_MAX_INFERRED_SIZE`.
    """
    ok, values = _const_values_for_interpolation(other, context)
    if not ok:
        return (util.Uninferable,)

    if _percent_interpolation_too_large(instance.value, values):
        return (util.Uninferable,)

    try:
        return (nodes.const_factory(instance.value % values),)
    except Exception:  # pylint: disable=broad-except
        # TypeError, KeyError, ValueError, OverflowError, ...
        return (util.Uninferable,)


_FORMAT_SPEC_RE = re.compile(
    r"\A(?:(?P<fill>[^{}])?(?P<align>[<>=^]))?"
    r"(?P<sign>[-+ ])?z?#?0?"
    r"(?P<width>\d+)?"
    r"(?P<grouping>[,_])?"
    r"(?:\.(?P<precision>\d+))?"
    r"(?P<type>[bcdeEfFgGnosxX%])?\Z"
)


def format_spec_too_large(spec: Any) -> bool:
    """Return whether a format specification asks for an oversized result."""
    if not isinstance(spec, str) or not spec:
        return False
    match = _FORMAT_SPEC_RE.match(spec)
    if match is None:
        return False
    for group in ("width", "precision"):
        value = match.group(group)
        if value is not None and int(value) > _MAX_INFERRED_SIZE:
            return True
    return False


def _resolve_nested_spec(
    format_spec: str,
    args: Sequence[Any],
    kwargs: dict[str, Any],
    auto_index: int,
) -> tuple[str, int]:
    """Substitute the replacement fields nested in a format specification."""
    parts: list[str] = []
    try:
        nested = list(string.Formatter().parse(format_spec))
    except ValueError:
        return format_spec, auto_index

    for literal_text, field_name, _spec, _conversion in nested:
        parts.append(literal_text or "")
        if field_name is None:
            continue
        value: Any = None
        if field_name == "":
            if auto_index < len(args):
                value = args[auto_index]
            auto_index += 1
        elif field_name.isdigit():
            index = int(field_name)
            if index < len(args):
                value = args[index]
        else:
            value = kwargs.get(field_name)
        parts.append("" if value is None else str(value))
    return "".join(parts), auto_index


def format_call_too_large(
    template: str, args: Sequence[Any], kwargs: dict[str, Any]
) -> bool:
    """Return whether ``template.format(*args, **kwargs)`` would be oversized."""
    try:
        fields = list(string.Formatter().parse(template))
    except ValueError:
        return False

    total = 0
    auto_index = 0
    for literal_text, field_name, format_spec, _conversion in fields:
        total += len(literal_text or "")
        if field_name is None:
            continue
        if field_name == "":
            auto_index += 1
        if not format_spec:
            continue
        if "{" in format_spec:
            # The specification itself contains replacement fields; resolve
            # them so that the width and precision can be read. Nested fields
            # draw from the same automatic numbering as the outer ones.
            format_spec, auto_index = _resolve_nested_spec(
                format_spec, args, kwargs, auto_index
            )
        if format_spec_too_large(format_spec):
            return True
        match = _FORMAT_SPEC_RE.match(format_spec)
        if match is None:
            continue
        for group in ("width", "precision"):
            value = match.group(group)
            if value is not None:
                total += int(value)
        if total > _MAX_INFERRED_SIZE:
            return True
    return total > _MAX_INFERRED_SIZE


def _binop_result_too_large(value: Any, operator: str, other: Any) -> bool:
    """Return whether the result of a binary operation would be oversized."""
    op = operator.rstrip("=")
    if op == "*":
        if isinstance(value, (str, bytes, bytearray)) and isinstance(other, int):
            return len(value) * other > _MAX_INFERRED_SIZE
        if isinstance(other, (str, bytes, bytearray)) and isinstance(value, int):
            return len(other) * value > _MAX_INFERRED_SIZE
    elif op == "+":
        if isinstance(value, (str, bytes, bytearray)) and isinstance(
            other, (str, bytes, bytearray)
        ):
            return len(value) + len(other) > _MAX_INFERRED_SIZE
    elif op == "<<":
        if (
            isinstance(value, int)
            and not isinstance(value, bool)
            and isinstance(other, int)
            and not isinstance(other, bool)
        ):
            if other < 0:
                return False
            return value.bit_length() + other > _MAX_INFERRED_SIZE
    return False


@decorators.yes_if_nothing_inferred
def const_infer_binary_op(
    self: nodes.Const,
    opnode: nodes.AugAssign | nodes.BinOp,
    operator: str,
    other: InferenceResult,
    context: InferenceContext,
    _: SuccessfulInferenceResult,
) -> Generator[ConstFactoryResult | util.UninferableBase]:
    not_implemented = nodes.Const(NotImplemented)
    if isinstance(self.value, (str, bytes)) and operator in {"%", "%="}:
        yield from infer_str_interpolation(self, other, context)
        return
    if isinstance(other, nodes.Const):
        if (
            operator == "**"
            and isinstance(self.value, (int, float))
            and isinstance(other.value, (int, float))
            and (self.value > 1e5 or other.value > 1e5)
        ):
            yield not_implemented
            return
        if _binop_result_too_large(self.value, operator, other.value):
            yield util.Uninferable
            return
        try:
            impl = BIN_OP_IMPL[operator]
            try:
                yield nodes.const_factory(impl(self.value, other.value))
            except TypeError:
                # ArithmeticError is not enough: float >> float is a TypeError
                yield not_implemented
            except Exception:  # pylint: disable=broad-except
                yield util.Uninferable
        except TypeError:
            yield not_implemented
    else:
        yield not_implemented


def _multiply_seq_by_int(
    self: _TupleListNodeT,
    opnode: nodes.AugAssign | nodes.BinOp,
    value: int,
    context: InferenceContext,
) -> _TupleListNodeT:
    node = self.__class__(parent=opnode)
    if not (value > 0 and self.elts):
        node.elts = []
        return node
    if len(self.elts) * value > 1e8:
        node.elts = [util.Uninferable]
        return node
    filtered_elts = (
        util.safe_infer(elt, context) or util.Uninferable
        for elt in self.elts
        if not isinstance(elt, util.UninferableBase)
    )
    node.elts = list(filtered_elts) * value
    return node


def _filter_uninferable_nodes(
    elts: Sequence[InferenceResult], context: InferenceContext
) -> Iterator[SuccessfulInferenceResult]:
    """Yield exactly one node per element of ``elts``.

    An element that cannot be inferred, or that has several possible values, is
    represented by a single unknown node so that the length of the result still
    matches the length of the input.
    """
    for elt in elts:
        if isinstance(elt, util.UninferableBase):
            yield node_classes.UNATTACHED_UNKNOWN
            continue
        inferred_elt: SuccessfulInferenceResult | None = None
        try:
            for inferred in elt.infer(context):
                if isinstance(inferred, util.UninferableBase) or (
                    inferred_elt is not None and inferred is not inferred_elt
                ):
                    inferred_elt = None
                    break
                inferred_elt = inferred
        except InferenceError:
            inferred_elt = None
        yield inferred_elt if inferred_elt is not None else (
            node_classes.UNATTACHED_UNKNOWN
        )


@decorators.yes_if_nothing_inferred
def tl_infer_binary_op(
    self: _TupleListNodeT,
    opnode: nodes.AugAssign | nodes.BinOp,
    operator: str,
    other: InferenceResult,
    context: InferenceContext,
    method: SuccessfulInferenceResult,
) -> Generator[_TupleListNodeT | nodes.Const | util.UninferableBase]:
    """Infer a binary operation on a tuple or list.

    The instance on which the binary operation is performed is a tuple
    or list. This refers to the left-hand side of the operation, so:
    'tuple() + 1' or '[] + A()'
    """
    from astroid import helpers  # pylint: disable=import-outside-toplevel

    # For tuples and list the boundnode is no longer the tuple or list instance
    context.boundnode = None
    not_implemented = nodes.Const(NotImplemented)
    # ``list += <any sequence>`` is accepted at runtime, while ``list + tuple``
    # is not. Only the augmented form widens the accepted right-hand side.
    accepts_other = isinstance(other, self.__class__) or (
        isinstance(opnode, nodes.AugAssign)
        and isinstance(self, nodes.List)
        and isinstance(other, (nodes.Tuple, nodes.List, nodes.Set))
    )
    if accepts_other and operator in {"+", "+="}:
        if len(self.elts) + len(other.elts) > _MAX_INFERRED_SIZE:
            yield util.Uninferable
            return
        node = self.__class__(parent=opnode)
        node.elts = list(
            itertools.chain(
                _filter_uninferable_nodes(self.elts, context),
                _filter_uninferable_nodes(other.elts, context),
            )
        )
        yield node
    elif isinstance(other, nodes.Const) and operator == "*":
        if not isinstance(other.value, int):
            yield not_implemented
            return
        yield _multiply_seq_by_int(self, opnode, other.value, context)
    elif isinstance(other, bases.Instance) and operator == "*":
        # Verify if the instance supports __index__.
        as_index = helpers.class_instance_as_index(other)
        if not as_index:
            yield util.Uninferable
        elif not isinstance(as_index.value, int):  # pragma: no cover
            # already checked by class_instance_as_index() but faster than casting
            raise AssertionError("Please open a bug report.")
        else:
            yield _multiply_seq_by_int(self, opnode, as_index.value, context)
    else:
        yield not_implemented


@decorators.yes_if_nothing_inferred
def instance_class_infer_binary_op(
    self: nodes.ClassDef,
    opnode: nodes.AugAssign | nodes.BinOp,
    operator: str,
    other: InferenceResult,
    context: InferenceContext,
    method: SuccessfulInferenceResult,
) -> Generator[InferenceResult]:
    return method.infer_call_result(self, context)


# assignment ##################################################################
# pylint: disable-next=pointless-string-statement
"""The assigned_stmts method is responsible to return the assigned statement
(e.g. not inferred) according to the assignment type.

The `assign_path` argument is used to record the lhs path of the original node.
For instance if we want assigned statements for 'c' in 'a, (b,c)', assign_path
will be [1, 1] once arrived to the Assign node.

The `context` argument is the current inference context which should be given
to any intermediary inference necessary.
"""


def _resolve_looppart(parts, assign_path, context):
    """Recursive function to resolve multiple assignments on loops."""
    assign_path = assign_path[:]
    index = assign_path.pop(0)
    for part in parts:
        if isinstance(part, util.UninferableBase):
            continue
        if not hasattr(part, "itered"):
            continue
        try:
            itered = part.itered()
        except TypeError:
            continue
        try:
            if isinstance(itered[index], (nodes.Const, nodes.Name)):
                itered = [part]
        except IndexError:
            pass
        for stmt in itered:
            index_node = nodes.Const(index)
            try:
                assigned = stmt.getitem(index_node, context)
            except (AttributeError, AstroidTypeError, AstroidIndexError):
                continue
            if not assign_path:
                # we achieved to resolved the assignment path,
                # don't infer the last part
                yield assigned
            elif isinstance(assigned, util.UninferableBase):
                break
            else:
                # we are not yet on the last part of the path
                # search on each possibly inferred value
                try:
                    yield from _resolve_looppart(
                        assigned.infer(context), assign_path, context
                    )
                except InferenceError:
                    break


@decorators.raise_if_nothing_inferred
def for_assigned_stmts(
    self: nodes.For | nodes.Comprehension,
    node: node_classes.AssignedStmtsPossibleNode = None,
    context: InferenceContext | None = None,
    assign_path: list[int] | None = None,
) -> Any:
    if isinstance(self, nodes.AsyncFor) or getattr(self, "is_async", False):
        # Skip inferring of async code for now
        return {
            "node": self,
            "unknown": node,
            "assign_path": assign_path,
            "context": context,
        }
    if assign_path is None:
        for lst in self.iter.infer(context):
            if isinstance(lst, (nodes.Tuple, nodes.List)):
                yield from lst.elts
    else:
        yield from _resolve_looppart(self.iter.infer(context), assign_path, context)
    return {
        "node": self,
        "unknown": node,
        "assign_path": assign_path,
        "context": context,
    }


def sequence_assigned_stmts(
    self: nodes.Tuple | nodes.List,
    node: node_classes.AssignedStmtsPossibleNode = None,
    context: InferenceContext | None = None,
    assign_path: list[int] | None = None,
) -> Any:
    if assign_path is None:
        assign_path = []
    try:
        index = self.elts.index(node)  # type: ignore[arg-type]
    except ValueError as exc:
        raise InferenceError(
            "Tried to retrieve a node {node!r} which does not exist",
            node=self,
            assign_path=assign_path,
            context=context,
        ) from exc

    assign_path.insert(0, index)
    return self.parent.assigned_stmts(
        node=self, context=context, assign_path=assign_path
    )


def assend_assigned_stmts(
    self: nodes.AssignName | nodes.AssignAttr,
    node: node_classes.AssignedStmtsPossibleNode = None,
    context: InferenceContext | None = None,
    assign_path: list[int] | None = None,
) -> Any:
    return self.parent.assigned_stmts(node=self, context=context)


def _arguments_infer_argname(
    self, name: str | None, context: InferenceContext
) -> Generator[InferenceResult]:
    # arguments information may be missing, in which case we can't do anything
    # more
    from astroid import arguments  # pylint: disable=import-outside-toplevel

    if not self.arguments:
        yield util.Uninferable
        return

    if [getattr(arg, "name", None) for arg in self.arguments].count(name) > 1:
        # A parameter list may repeat a name (it parses even though it does
        # not compile); which parameter is meant is then ambiguous.
        yield util.Uninferable
        return

    # The name of a variadic parameter does not identify it on its own, so the
    # variadic parameters are recognised by node rather than by name.
    variadics = {
        id(node) for node in (self.vararg_node, self.kwarg_node) if node is not None
    }
    args = [arg for arg in self.arguments if id(arg) not in variadics]
    functype = self.parent.type
    # first argument of instance/class method
    if (
        args
        and getattr(self.arguments[0], "name", None) == name
        and functype != "staticmethod"
    ):
        cls = self.parent.parent.scope()
        is_metaclass = isinstance(cls, nodes.ClassDef) and cls.type == "metaclass"
        boundnode = context.boundnode if context is not None else None
        # If this is a metaclass, then the first argument will always
        # be the class, not an instance.
        if boundnode is not None and isinstance(boundnode, bases.Instance):
            proxied = boundnode._proxied
            # Only an owner the method actually belongs to says anything about
            # its first parameter: the value a method returns may well be
            # stored on an unrelated object.
            if not isinstance(cls, nodes.ClassDef) or not isinstance(
                proxied, nodes.ClassDef
            ):
                cls = proxied
            elif proxied is not cls:
                try:
                    related = any(
                        ancestor is cls for ancestor in proxied.ancestors(context=None)
                    )
                except MroError:  # pragma: no cover
                    related = False
                if related:
                    cls = proxied
        if is_metaclass or functype == "classmethod":
            yield cls
            return
        if functype == "method":
            yield cls.instantiate_class()
            return

    if context and context.callcontext:
        callee = context.callcontext.callee
        while hasattr(callee, "_proxied"):
            callee = callee._proxied
        if getattr(callee, "name", None) == self.parent.name:
            call_site = arguments.CallSite(context.callcontext, context.extra_context)
            yield from call_site.infer_argument(self.parent, name, context)
            return

    if name == self.vararg:
        vararg = nodes.const_factory(())
        vararg.parent = self
        if not args and self.parent.name == "__init__":
            cls = self.parent.parent.scope()
            vararg.elts = [cls.instantiate_class()]
        yield vararg
        return
    if name == self.kwarg:
        kwarg = nodes.const_factory({})
        kwarg.parent = self
        yield kwarg
        return
    # if there is a default value, yield it. And then yield Uninferable to reflect
    # we can't guess given argument value
    try:
        context = copy_context(context)
        yield from self.default_value(name).infer(context)
        yield util.Uninferable
    except NoDefault:
        yield util.Uninferable


def arguments_assigned_stmts(
    self: nodes.Arguments,
    node: node_classes.AssignedStmtsPossibleNode = None,
    context: InferenceContext | None = None,
    assign_path: list[int] | None = None,
) -> Any:
    from astroid import arguments  # pylint: disable=import-outside-toplevel

    try:
        node_name = node.name  # type: ignore[union-attr]
    except AttributeError:
        # Added to handle edge cases where node.name is not defined.
        # https://github.com/pylint-dev/astroid/pull/1644#discussion_r901545816
        node_name = None  # pragma: no cover

    if context and context.callcontext:
        callee = context.callcontext.callee
        while hasattr(callee, "_proxied"):
            callee = callee._proxied
    else:
        return _arguments_infer_argname(self, node_name, context)
    if node and getattr(callee, "name", None) == node.frame().name:
        # reset call context/name
        callcontext = context.callcontext
        context = copy_context(context)
        context.callcontext = None
        args = arguments.CallSite(callcontext, context=context)
        return args.infer_argument(self.parent, node_name, context)
    return _arguments_infer_argname(self, node_name, context)


@decorators.raise_if_nothing_inferred
def assign_assigned_stmts(
    self: nodes.AugAssign | nodes.Assign | nodes.AnnAssign | nodes.TypeAlias,
    node: node_classes.AssignedStmtsPossibleNode = None,
    context: InferenceContext | None = None,
    assign_path: list[int] | None = None,
) -> Any:
    if not assign_path:
        annotation = getattr(self, "type_annotation", None)
        if (
            annotation is not None
            and isinstance(self.value, nodes.Const)
            and self.value.value is Ellipsis
            and getattr(self.root(), "is_stub", False)
        ):
            # ``x = ...  # type: int`` in a stub describes the value by its
            # type comment rather than by the placeholder it is assigned.
            yield from infer_instance_from_annotation(annotation, context)
            return None
        yield self.value
        return None
    yield from _resolve_assignment_parts(
        self.value.infer(context), assign_path, context
    )

    return {
        "node": self,
        "unknown": node,
        "assign_path": assign_path,
        "context": context,
    }


def type_alias_assigned_stmts(
    self: nodes.TypeAlias,
    node: node_classes.AssignedStmtsPossibleNode = None,
    context: InferenceContext | None = None,
    assign_path: list[int] | None = None,
) -> Any:
    """A ``type`` statement binds a type alias object, not the aliased value."""
    # pylint: disable-next=import-outside-toplevel
    from astroid.brain.brain_typing import build_type_alias_object

    yield build_type_alias_object(self)


def assign_annassigned_stmts(
    self: nodes.AnnAssign,
    node: node_classes.AssignedStmtsPossibleNode = None,
    context: InferenceContext | None = None,
    assign_path: list[int] | None = None,
) -> Any:
    for inferred in assign_assigned_stmts(self, node, context, assign_path):
        if inferred is None:
            if self.value is None and getattr(self.root(), "is_stub", False):
                # In a stub the annotation itself describes the value.
                yield from infer_instance_from_annotation(self.annotation, context)
                continue
            yield util.Uninferable
        else:
            yield inferred


_TYPING_WRAPPER_NAMES = frozenset({"Annotated", "ClassVar", "Final"})
"""The typing wrappers that an annotation is unwrapped from."""

_TYPING_MODULE_NAMES = frozenset({"typing", "typing_extensions"})

_INFERABLE_TYPING_TYPES = frozenset(("Dict", "FrozenSet", "List", "Set", "Tuple"))


def _is_typing_wrapper(
    node: nodes.NodeNG, context: InferenceContext | None = None, depth: int = 0
) -> bool:
    """Whether ``node`` names one of the typing wrappers that are unwrapped.

    The name is resolved rather than matched textually, so a user-defined
    object of the same name is not treated as a wrapper while an aliased or
    re-exported one is.
    """
    if depth > 5:  # pragma: no cover
        return False

    if isinstance(node, nodes.Attribute):
        if node.attrname not in _TYPING_WRAPPER_NAMES:
            return False
        owner = util.safe_infer(node.expr, context)
        return isinstance(owner, nodes.Module) and owner.name in _TYPING_MODULE_NAMES

    if not isinstance(node, nodes.Name):
        return False

    try:
        _, stmts = node.lookup(node.name)
    except Exception:  # pylint: disable=broad-except # pragma: no cover
        return False

    for stmt in stmts:
        if isinstance(stmt, nodes.ImportFrom):
            if stmt.modname not in _TYPING_MODULE_NAMES:
                continue
            for name, asname in stmt.names:
                if (asname or name) == node.name and name in _TYPING_WRAPPER_NAMES:
                    return True
        elif isinstance(stmt, nodes.AssignName):
            assign = stmt.parent
            if isinstance(assign, nodes.Assign) and _is_typing_wrapper(
                assign.value, context, depth + 1
            ):
                return True
    return False


def _unwrap_typing_wrappers(
    node: nodes.NodeNG, context: InferenceContext | None = None
) -> nodes.NodeNG:
    """Strip the typing wrappers this release handles from an annotation."""
    for _ in range(5):
        if not isinstance(node, nodes.Subscript):
            break
        if not _is_typing_wrapper(node.value, context):
            break
        inner = node.slice
        if isinstance(inner, nodes.Tuple) and inner.elts:
            # e.g. ``Annotated[int, "metadata"]``
            inner = inner.elts[0]
        node = inner
    return node


def _lookup_without_line_filtering(
    node: nodes.NodeNG, name: str
) -> nodes.NodeNG | None:
    """Find the definition of ``name`` around ``node``, ignoring positions.

    A forward reference names something that is defined later on, so the
    ordinary line filtering of a name lookup must not be applied.
    """
    try:
        scope: nodes.NodeNG | None = node.scope()
    except Exception:  # pylint: disable=broad-except # pragma: no cover
        return None
    while scope is not None:
        scope_locals = getattr(scope, "locals", None)
        if scope_locals and scope_locals.get(name):
            return scope_locals[name][-1]
        parent = scope.parent
        scope = parent.scope() if parent is not None else None
    return None


def _resolve_forward_reference(
    node: nodes.Const, context: InferenceContext | None = None
) -> nodes.NodeNG | None:
    """Parse a forward reference written as a string annotation."""
    value = node.value.strip()
    if not value:
        return None

    if value.isidentifier():
        found = _lookup_without_line_filtering(node, value)
        if found is not None:
            return found

    try:
        expr = extract_node(value)
    except Exception:  # pylint: disable=broad-except
        return None
    if isinstance(expr, list):
        return None
    expr.parent = node.parent if node.parent is not None else node
    return expr


def infer_instance_from_annotation(
    node: nodes.NodeNG, ctx: InferenceContext | None = None
) -> Iterator[InferenceResult]:
    """Infer the instances the annotation ``node`` describes.

    The typing wrappers this release handles are unwrapped and a forward
    reference written as a string is resolved. The uninferable sentinel is
    yielded when the annotation resolves to nothing.
    """
    node = _unwrap_typing_wrappers(node, ctx)

    if isinstance(node, nodes.Const) and isinstance(node.value, str):
        resolved = _resolve_forward_reference(node, ctx)
        if resolved is None:
            yield util.Uninferable
            return
        node = _unwrap_typing_wrappers(resolved, ctx)

    try:
        klass = next(node.infer(context=ctx), None)
    except (InferenceError, StopIteration):
        klass = None

    if not isinstance(klass, nodes.ClassDef):
        yield util.Uninferable
    elif (
        klass.root().name in {"typing", "_collections_abc"}
        and klass.name not in _INFERABLE_TYPING_TYPES
    ):
        yield util.Uninferable
    else:
        yield klass.instantiate_class()


def _resolve_assignment_parts(parts, assign_path, context):
    """Recursive function to resolve multiple assignments."""
    assign_path = assign_path[:]
    index = assign_path.pop(0)
    for part in parts:
        assigned = None
        if isinstance(part, nodes.Dict):
            # A dictionary in an iterating context
            try:
                assigned, _ = part.items[index]
            except IndexError:
                return

        elif hasattr(part, "getitem"):
            index_node = nodes.Const(index)
            try:
                assigned = part.getitem(index_node, context)
            except (AstroidTypeError, AstroidIndexError):
                return

        if not assigned:
            return

        if not assign_path:
            # we achieved to resolved the assignment path, don't infer the
            # last part
            yield assigned
        elif isinstance(assigned, util.UninferableBase):
            return
        else:
            # we are not yet on the last part of the path search on each
            # possibly inferred value
            try:
                yield from _resolve_assignment_parts(
                    assigned.infer(context), assign_path, context
                )
            except InferenceError:
                return


@decorators.raise_if_nothing_inferred
def excepthandler_assigned_stmts(
    self: nodes.ExceptHandler,
    node: node_classes.AssignedStmtsPossibleNode = None,
    context: InferenceContext | None = None,
    assign_path: list[int] | None = None,
) -> Any:
    from astroid import objects  # pylint: disable=import-outside-toplevel

    def _generate_assigned():
        for assigned in node_classes.unpack_infer(self.type):
            if isinstance(assigned, nodes.ClassDef):
                assigned = objects.ExceptionInstance(assigned)

            yield assigned

    if isinstance(self.parent, node_classes.TryStar):
        # except * handler has assigned ExceptionGroup with caught
        # exceptions under exceptions attribute
        # pylint: disable-next=stop-iteration-return
        eg = next(node_classes.unpack_infer(extract_node("""
from builtins import ExceptionGroup
ExceptionGroup
""")))
        assigned = objects.ExceptionInstance(eg)
        assigned.instance_attrs["exceptions"] = [
            nodes.Tuple.from_elements(_generate_assigned())
        ]
        yield assigned
    else:
        yield from _generate_assigned()
    return {
        "node": self,
        "unknown": node,
        "assign_path": assign_path,
        "context": context,
    }


def _infer_context_manager(self, mgr, context):
    try:
        inferred = next(mgr.infer(context=context))
    except StopIteration as e:
        raise InferenceError(node=mgr) from e
    if isinstance(inferred, bases.Generator):
        # Check if it is decorated with contextlib.contextmanager.
        func = inferred.parent
        if not func.decorators:
            raise InferenceError(
                "No decorators found on inferred generator %s", node=func
            )

        for decorator_node in func.decorators.nodes:
            decorator = next(decorator_node.infer(context=context), None)
            if isinstance(decorator, nodes.FunctionDef):
                if decorator.qname() == _CONTEXTLIB_MGR:
                    break
        else:
            # It doesn't interest us.
            raise InferenceError(node=func)
        try:
            yield next(inferred.infer_yield_types())
        except StopIteration as e:
            raise InferenceError(node=func) from e

    elif isinstance(inferred, bases.Instance):
        try:
            enter = next(inferred.igetattr("__enter__", context=context))
        except (InferenceError, AttributeInferenceError, StopIteration) as exc:
            raise InferenceError(node=inferred) from exc
        if not isinstance(enter, bases.BoundMethod):
            raise InferenceError(node=enter)
        yield from enter.infer_call_result(self, context)
    else:
        raise InferenceError(node=mgr)


@decorators.raise_if_nothing_inferred
def with_assigned_stmts(
    self: nodes.With,
    node: node_classes.AssignedStmtsPossibleNode = None,
    context: InferenceContext | None = None,
    assign_path: list[int] | None = None,
) -> Any:
    """Infer names and other nodes from a *with* statement.

    This enables only inference for name binding in a *with* statement.
    For instance, in the following code, inferring `func` will return
    the `ContextManager` class, not whatever ``__enter__`` returns.
    We are doing this intentionally, because we consider that the context
    manager result is whatever __enter__ returns and what it is binded
    using the ``as`` keyword.

        class ContextManager(object):
            def __enter__(self):
                return 42
        with ContextManager() as f:
            pass

        # ContextManager().infer() will return ContextManager
        # f.infer() will return 42.

    Arguments:
        self: nodes.With
        node: The target of the assignment, `as (a, b)` in `with foo as (a, b)`.
        context: Inference context used for caching already inferred objects
        assign_path:
            A list of indices, where each index specifies what item to fetch from
            the inference results.
    """
    try:
        mgr = next(mgr for (mgr, vars) in self.items if vars == node)
    except StopIteration:
        return None
    if assign_path is None:
        yield from _infer_context_manager(self, mgr, context)
    else:
        for result in _infer_context_manager(self, mgr, context):
            # Walk the assign_path and get the item at the final index.
            obj = result
            for index in assign_path:
                if not hasattr(obj, "elts"):
                    raise InferenceError(
                        "Wrong type ({targets!r}) for {node!r} assignment",
                        node=self,
                        targets=node,
                        assign_path=assign_path,
                        context=context,
                    )
                try:
                    obj = obj.elts[index]
                except IndexError as exc:
                    raise InferenceError(
                        "Tried to infer a nonexistent target with index {index} "
                        "in {node!r}.",
                        node=self,
                        targets=node,
                        assign_path=assign_path,
                        context=context,
                    ) from exc
                except TypeError as exc:
                    raise InferenceError(
                        "Tried to unpack a non-iterable value in {node!r}.",
                        node=self,
                        targets=node,
                        assign_path=assign_path,
                        context=context,
                    ) from exc
            yield obj
    return {
        "node": self,
        "unknown": node,
        "assign_path": assign_path,
        "context": context,
    }


@decorators.raise_if_nothing_inferred
def named_expr_assigned_stmts(
    self: nodes.NamedExpr,
    node: node_classes.AssignedStmtsPossibleNode,
    context: InferenceContext | None = None,
    assign_path: list[int] | None = None,
) -> Any:
    """Infer names and other nodes from an assignment expression."""
    if self.target == node:
        yield from self.value.infer(context=context)
    else:
        raise InferenceError(
            "Cannot infer NamedExpr node {node!r}",
            node=self,
            assign_path=assign_path,
            context=context,
        )


@decorators.yes_if_nothing_inferred
def starred_assigned_stmts(  # noqa: C901
    self: nodes.Starred,
    node: node_classes.AssignedStmtsPossibleNode = None,
    context: InferenceContext | None = None,
    assign_path: list[int] | None = None,
) -> Any:
    """
    Arguments:
        self: nodes.Starred
        node: a node related to the current underlying Node.
        context: Inference context used for caching already inferred objects
        assign_path:
            A list of indices, where each index specifies what item to fetch from
            the inference results.
    """

    # pylint: disable = too-many-locals, too-many-statements, too-many-branches

    def _is_same_starred(element: nodes.NodeNG, starred: nodes.Starred) -> bool:
        """Whether ``element`` is the starred target being resolved.

        The target may be an attribute or a subscript rather than a plain
        name, so it is not identified by a name alone.
        """
        if not isinstance(element, nodes.Starred):
            return False
        if not isinstance(starred.value, (nodes.AssignName, nodes.Name)):
            # An attribute or a subscript target is not identified by a name,
            # so nothing can be said about it.
            return False
        return (
            isinstance(element.value, (nodes.AssignName, nodes.Name))
            and element.value.name == starred.value.name
        )

    def _determine_starred_iteration_lookups(
        starred: nodes.Starred, target: nodes.Tuple, lookups: list[tuple[int, int]]
    ) -> None:
        # Determine the lookups for the rhs of the iteration
        itered = target.itered()
        for index, element in enumerate(itered):
            if _is_same_starred(element, starred):
                lookups.append((index, len(itered)))
                break
            if isinstance(element, nodes.Tuple):
                lookups.append((index, len(element.itered())))
                _determine_starred_iteration_lookups(starred, element, lookups)

    stmt = self.statement()
    if not isinstance(stmt, (nodes.Assign, nodes.For)):
        raise InferenceError(
            "Statement {stmt!r} enclosing {node!r} must be an Assign or For node.",
            node=self,
            stmt=stmt,
            unknown=node,
            context=context,
        )

    if context is None:
        context = InferenceContext()

    if isinstance(stmt, nodes.Assign):
        value = stmt.value
        lhs = stmt.targets[0]
        if not isinstance(lhs, nodes.BaseContainer):
            yield util.Uninferable
            return

        if sum(1 for _ in lhs.nodes_of_class(nodes.Starred)) > 1:
            raise InferenceError(
                "Too many starred arguments in the assignment targets {lhs!r}.",
                node=self,
                targets=lhs,
                unknown=node,
                context=context,
            )

        try:
            rhs = next(value.infer(context))
        except (InferenceError, StopIteration):
            yield util.Uninferable
            return
        if isinstance(rhs, util.UninferableBase) or not hasattr(rhs, "itered"):
            yield util.Uninferable
            return

        try:
            elts = collections.deque(rhs.itered())  # type: ignore[union-attr]
        except TypeError:
            yield util.Uninferable
            return

        # Unpack iteratively the values from the rhs of the assignment,
        # until the find the starred node. What will remain will
        # be the list of values which the Starred node will represent
        # This is done in two steps, from left to right to remove
        # anything before the starred node and from right to left
        # to remove anything after the starred node.

        for index, left_node in enumerate(lhs.elts):
            if not isinstance(left_node, nodes.Starred):
                if not elts:
                    break
                elts.popleft()
                continue
            lhs_elts = collections.deque(reversed(lhs.elts[index:]))
            for right_node in lhs_elts:
                if not isinstance(right_node, nodes.Starred):
                    if not elts:
                        break
                    elts.pop()
                    continue

                # We're done unpacking.
                packed = nodes.List(
                    ctx=Context.Store,
                    parent=self,
                    lineno=lhs.lineno,
                    col_offset=lhs.col_offset,
                )
                packed.postinit(elts=list(elts))
                yield packed
                break

    if isinstance(stmt, nodes.For):
        try:
            inferred_iterable = next(stmt.iter.infer(context=context))
        except (InferenceError, StopIteration):
            yield util.Uninferable
            return
        if isinstance(inferred_iterable, util.UninferableBase) or not hasattr(
            inferred_iterable, "itered"
        ):
            yield util.Uninferable
            return
        try:
            itered = inferred_iterable.itered()  # type: ignore[union-attr]
        except TypeError:
            yield util.Uninferable
            return

        target = stmt.target

        if not isinstance(target, nodes.Tuple):
            yield util.Uninferable
            return

        lookups: list[tuple[int, int]] = []
        _determine_starred_iteration_lookups(self, target, lookups)
        if not lookups:
            yield util.Uninferable
            return

        # Make the last lookup a slice, since that what we want for a Starred node.
        # The elements that follow the starred target are counted from the end of
        # the iterable rather than from the arity of the target itself.
        last_element_index, last_element_length = lookups[-1]
        is_starred_last = last_element_index == (last_element_length - 1)
        trailing = last_element_length - last_element_index - 1

        lookup_slice = slice(
            last_element_index,
            None if is_starred_last else -trailing,
        )
        last_lookup = lookup_slice

        for element in itered:
            # We probably want to infer the potential values *for each* element in an
            # iterable, but we can't infer a list of all values, when only a list of
            # step values are expected:
            #
            # for a, *b in [...]:
            #   b
            #
            # *b* should now point to just the elements at that particular iteration step,
            # which astroid can't know about.

            found_element = None
            for index, lookup in enumerate(lookups):
                if not hasattr(element, "itered"):
                    break
                if index + 1 is len(lookups):
                    cur_lookup: slice | int = last_lookup
                else:
                    # Grab just the index, not the whole length
                    cur_lookup = lookup[0]
                try:
                    itered_inner_element = element.itered()
                    element = itered_inner_element[cur_lookup]
                except IndexError:
                    break
                except TypeError:
                    # Most likely the itered() call failed, cannot make sense of this
                    yield util.Uninferable
                    return
                else:
                    found_element = element

            if found_element is None:
                # The element could not be seen into.
                yield util.Uninferable
                return

            unpacked = nodes.List(
                ctx=Context.Store,
                parent=self,
                lineno=self.lineno,
                col_offset=self.col_offset,
            )
            unpacked.postinit(elts=found_element)
            yield unpacked
            return

        yield util.Uninferable


@decorators.yes_if_nothing_inferred
def match_mapping_assigned_stmts(
    self: nodes.MatchMapping,
    node: nodes.AssignName,
    context: InferenceContext | None = None,
    assign_path: None = None,
) -> Generator[nodes.NodeNG]:
    """Return empty generator (return -> raises StopIteration) so inferred value
    is Uninferable.
    """
    return
    yield


@decorators.yes_if_nothing_inferred
def match_star_assigned_stmts(
    self: nodes.MatchStar,
    node: nodes.AssignName,
    context: InferenceContext | None = None,
    assign_path: None = None,
) -> Generator[nodes.NodeNG]:
    """Return empty generator (return -> raises StopIteration) so inferred value
    is Uninferable.
    """
    return
    yield


@decorators.yes_if_nothing_inferred
def match_as_assigned_stmts(
    self: nodes.MatchAs,
    node: nodes.AssignName,
    context: InferenceContext | None = None,
    assign_path: None = None,
) -> Generator[nodes.NodeNG]:
    """Infer MatchAs as the Match subject if it's the only MatchCase pattern
    else raise StopIteration to yield Uninferable.
    """
    if (
        isinstance(self.parent, nodes.MatchCase)
        and isinstance(self.parent.parent, nodes.Match)
        and self.pattern is None
    ):
        yield self.parent.parent.subject


@decorators.yes_if_nothing_inferred
def generic_type_assigned_stmts(
    self: nodes.TypeVar | nodes.TypeVarTuple | nodes.ParamSpec,
    node: nodes.AssignName,
    context: InferenceContext | None = None,
    assign_path: None = None,
) -> Generator[nodes.NodeNG]:
    """A type parameter is inferred as itself.

    Asking the name a type parameter binds for the statement that assigns it
    therefore gives back that same type-parameter node.
    """
    yield self
