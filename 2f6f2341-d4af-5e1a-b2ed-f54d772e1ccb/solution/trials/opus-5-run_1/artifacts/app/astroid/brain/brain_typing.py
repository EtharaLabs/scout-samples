# Licensed under the LGPL: https://www.gnu.org/licenses/old-licenses/lgpl-2.1.en.html
# For details: https://github.com/pylint-dev/astroid/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/astroid/blob/main/CONTRIBUTORS.txt

"""Astroid hooks for typing.py support."""

from __future__ import annotations

import textwrap
import typing
from collections.abc import Iterator
from functools import partial
from typing import Final

from astroid import bases, context, nodes, util
from astroid.brain.helpers import register_module_extender
from astroid.builder import (
    AstroidBuilder,
    _extract_constant_node,
    _extract_single_node,
    extract_node,
)
from astroid.const import PY312_PLUS, PY313_PLUS, PY314_PLUS, PY315_PLUS
from astroid.exceptions import (
    AstroidError,
    AstroidSyntaxError,
    AttributeInferenceError,
    InferenceError,
    UseInferenceDefault,
)
from astroid.inference_tip import inference_tip
from astroid.manager import AstroidManager

TYPING_TYPEVARS = {"TypeVar", "NewType"}
TYPING_TYPEVARS_QUALIFIED: Final = {
    "typing.TypeVar",
    "typing.NewType",
    "typing_extensions.TypeVar",
}
TYPING_TYPEDDICT_QUALIFIED: Final = {"typing.TypedDict", "typing_extensions.TypedDict"}
TYPING_TYPE_TEMPLATE = """
class Meta(type):
    def __getitem__(self, item):
        return self

    @property
    def __args__(self):
        return ()

class {0}(metaclass=Meta):
    pass
"""
TYPING_MEMBERS = set(getattr(typing, "__all__", []))

TYPING_ALIAS = frozenset(
    (
        "typing.Hashable",
        "typing.Awaitable",
        "typing.Coroutine",
        "typing.AsyncIterable",
        "typing.AsyncIterator",
        "typing.Iterable",
        "typing.Iterator",
        "typing.Reversible",
        "typing.Sized",
        "typing.Container",
        "typing.Collection",
        "typing.Callable",
        "typing.AbstractSet",
        "typing.MutableSet",
        "typing.Mapping",
        "typing.MutableMapping",
        "typing.Sequence",
        "typing.MutableSequence",
        "typing.ByteString",  # scheduled for removal in 3.17
        "typing.Tuple",
        "typing.List",
        "typing.Deque",
        "typing.Set",
        "typing.FrozenSet",
        "typing.MappingView",
        "typing.KeysView",
        "typing.ItemsView",
        "typing.ValuesView",
        "typing.ContextManager",
        "typing.AsyncContextManager",
        "typing.Dict",
        "typing.DefaultDict",
        "typing.OrderedDict",
        "typing.Counter",
        "typing.ChainMap",
        "typing.Generator",
        "typing.AsyncGenerator",
        "typing.Type",
        "typing.Pattern",
        "typing.Match",
    )
)

CLASS_GETITEM_TEMPLATE = """
@classmethod
def __class_getitem__(cls, item):
    return cls
"""

TYPE_ALIAS_TYPE_TEMPLATE = """
class TypeAliasType:
    def __getitem__(self, item):
        return self

    def __or__(self, other):
        return self

    def __ror__(self, other):
        return self
"""


def looks_like_typing_typevar_or_newtype(node) -> bool:
    func = node.func
    if isinstance(func, nodes.Attribute):
        return func.attrname in TYPING_TYPEVARS
    if isinstance(func, nodes.Name):
        return func.name in TYPING_TYPEVARS
    return False


def infer_typing_typevar_or_newtype(
    node: nodes.Call, context_itton: context.InferenceContext | None = None
) -> Iterator[nodes.ClassDef]:
    """Infer a typing.TypeVar(...) or typing.NewType(...) call."""
    try:
        func = next(node.func.infer(context=context_itton))
    except (InferenceError, StopIteration) as exc:
        raise UseInferenceDefault from exc

    if func.qname() not in TYPING_TYPEVARS_QUALIFIED:
        raise UseInferenceDefault
    if not node.args:
        raise UseInferenceDefault
    # Cannot infer from a dynamic class name (f-string)
    if isinstance(node.args[0], nodes.JoinedStr):
        raise UseInferenceDefault

    first_arg = node.args[0]
    if isinstance(first_arg, nodes.Const) and isinstance(first_arg.value, str):
        typename = first_arg.value
    else:
        typename = first_arg.as_string().strip("'")
    try:
        class_def = extract_node(TYPING_TYPE_TEMPLATE.format("_TypeVarTemplate"))
    except AstroidSyntaxError as exc:  # pragma: no cover
        raise InferenceError from exc
    # The name is carried onto the class verbatim rather than spliced into
    # source that is then parsed, so that a crafted name cannot add a base or
    # a body of its own.
    class_def.name = typename
    return iter([class_def])


def _looks_like_typing_subscript(node) -> bool:
    """Try to figure out if a Subscript node *might* be a typing-related subscript."""
    if isinstance(node, nodes.Name):
        return node.name in TYPING_MEMBERS
    if isinstance(node, nodes.Attribute):
        return node.attrname in TYPING_MEMBERS
    if isinstance(node, nodes.Subscript):
        return _looks_like_typing_subscript(node.value)
    return False


def infer_typing_attr(
    node: nodes.Subscript, ctx: context.InferenceContext | None = None
) -> Iterator[nodes.ClassDef]:
    """Infer a typing.X[...] subscript."""
    try:
        value = next(node.value.infer())  # type: ignore[union-attr] # value shouldn't be None for Subscript.
    except (InferenceError, StopIteration) as exc:
        raise UseInferenceDefault from exc

    if not value.qname().startswith("typing.") or value.qname() in TYPING_ALIAS:
        # If typing subscript belongs to an alias handle it separately.
        raise UseInferenceDefault

    if (
        PY313_PLUS
        and isinstance(value, nodes.FunctionDef)
        and value.qname() == "typing.Annotated"
    ):
        # typing.Annotated is a FunctionDef on 3.13+
        node._explicit_inference = lambda node, context: iter([value])
        return iter([value])

    if isinstance(value, nodes.ClassDef) and value.qname() in {
        "typing.Generic",
        "typing.Annotated",
        "typing_extensions.Annotated",
    }:
        # typing.Generic and typing.Annotated (PY39) are subscriptable
        # through __class_getitem__. Since astroid can't easily
        # infer the native methods, replace them for an easy inference tip
        func_to_add = _extract_constant_node(CLASS_GETITEM_TEMPLATE)
        value.locals["__class_getitem__"] = [func_to_add]
        if (
            isinstance(node.parent, nodes.ClassDef)
            and node in node.parent.bases
            and getattr(node.parent, "__cache", None)
        ):
            # node.parent.slots is evaluated and cached before the inference tip
            # is first applied. Remove the last result to allow a recalculation of slots
            cache = node.parent.__cache  # type: ignore[attr-defined] # Unrecognized getattr
            if cache.get(node.parent.slots) is not None:
                del cache[node.parent.slots]
        # Avoid re-instantiating this class every time it's seen
        node._explicit_inference = lambda node, context: iter([value])
        return iter([value])

    node = extract_node(TYPING_TYPE_TEMPLATE.format(value.qname().split(".")[-1]))
    return node.infer(context=ctx)


def _looks_like_generic_class_pep695(node: nodes.ClassDef) -> bool:
    """Check if class is using type parameter. Python 3.12+."""
    return len(node.type_params) > 0


def infer_typing_generic_class_pep695(
    node: nodes.ClassDef, ctx: context.InferenceContext | None = None
) -> Iterator[nodes.ClassDef]:
    """Add __class_getitem__ for generic classes. Python 3.12+."""
    func_to_add = _extract_constant_node(CLASS_GETITEM_TEMPLATE)
    node.locals["__class_getitem__"] = [func_to_add]
    return iter([node])


def _looks_like_typedDict(  # pylint: disable=invalid-name
    node: nodes.FunctionDef | nodes.ClassDef,
) -> bool:
    """Check if node is TypedDict FunctionDef."""
    return node.qname() in TYPING_TYPEDDICT_QUALIFIED


TYPED_DICT_KEYS_TEMPLATE = """
class _TypedDictKeys:
    __required_keys__ = frozenset()
    __optional_keys__ = frozenset()
"""


def infer_typedDict(  # pylint: disable=invalid-name
    node: nodes.FunctionDef, ctx: context.InferenceContext | None = None
) -> Iterator[nodes.ClassDef]:
    """Replace TypedDict FunctionDef with ClassDef."""
    class_def = nodes.ClassDef(
        name="TypedDict",
        lineno=node.lineno,
        col_offset=node.col_offset,
        parent=node.parent,
        end_lineno=node.end_lineno,
        end_col_offset=node.end_col_offset,
    )
    class_def.postinit(bases=[extract_node("dict")], body=[], decorators=None)
    func_to_add = _extract_single_node("dict")
    class_def.locals["__call__"] = [func_to_add]
    keys_holder = _extract_constant_node(TYPED_DICT_KEYS_TEMPLATE)
    for keys_member in ("__required_keys__", "__optional_keys__"):
        class_def.locals[keys_member] = keys_holder.locals[keys_member]
    return iter([class_def])


def _looks_like_typing_alias(node: nodes.Call) -> bool:
    """
    Returns True if the node corresponds to a call to _alias function.

    For example :

    MutableSet = _alias(collections.abc.MutableSet, T)

    :param node: call node
    """
    return (
        isinstance(node.func, nodes.Name)
        # TODO: remove _DeprecatedGenericAlias when Py3.14 min
        and node.func.name in {"_alias", "_DeprecatedGenericAlias"}
        and len(node.args) == 2
        and (
            # _alias function works also for builtins object such as list and dict
            isinstance(node.args[0], (nodes.Attribute, nodes.Name))
        )
    )


def _forbid_class_getitem_access(node: nodes.ClassDef) -> None:
    """Disable the access to __class_getitem__ method for the node in parameters."""

    def full_raiser(origin_func, attr, *args, **kwargs):
        """
        Raises an AttributeInferenceError in case of access to __class_getitem__ method.
        Otherwise, just call origin_func.
        """
        if attr == "__class_getitem__":
            raise AttributeInferenceError("__class_getitem__ access is not allowed")
        return origin_func(attr, *args, **kwargs)

    try:
        node.getattr("__class_getitem__")
        # If we are here, then we are sure to modify an object that does have
        # __class_getitem__ method (which origin is the protocol defined in
        # collections module) whereas the typing module considers it should not.
        # We do not want __class_getitem__ to be found in the classdef
        partial_raiser = partial(full_raiser, node.getattr)
        node.getattr = partial_raiser
    except AttributeInferenceError:
        pass


def infer_typing_alias(
    node: nodes.Call, ctx: context.InferenceContext | None = None
) -> Iterator[nodes.ClassDef]:
    """
    Infers the call to _alias function
    Insert ClassDef, with same name as aliased class,
    in mro to simulate _GenericAlias.

    :param node: call node
    :param context: inference context

    # TODO: evaluate if still necessary when Py3.12 is minimum
    """
    if not (
        isinstance(node.parent, nodes.Assign)
        and len(node.parent.targets) == 1
        and isinstance(node.parent.targets[0], nodes.AssignName)
    ):
        raise UseInferenceDefault
    try:
        res = next(node.args[0].infer(context=ctx))
    except StopIteration as e:
        raise InferenceError(node=node.args[0], context=ctx) from e
    if isinstance(res, util.UninferableBase):
        # The inference budget of the context ran out: build no class at all
        # rather than one with an uninferable base that would then be reused.
        raise UseInferenceDefault

    assign_name = node.parent.targets[0]

    class_def = nodes.ClassDef(
        name=assign_name.name,
        lineno=assign_name.lineno,
        col_offset=assign_name.col_offset,
        parent=node.parent,
        end_lineno=assign_name.end_lineno,
        end_col_offset=assign_name.end_col_offset,
    )
    if isinstance(res, nodes.ClassDef):
        # Only add `res` as base if it's a `ClassDef`
        # This isn't the case for `typing.Pattern` and `typing.Match`
        class_def.postinit(bases=[res], body=[], decorators=None)

    maybe_type_var = node.args[1]
    if (
        isinstance(maybe_type_var, nodes.Const)
        and isinstance(maybe_type_var.value, int)
        and not isinstance(maybe_type_var.value, bool)
        and maybe_type_var.value > 0
    ):
        # If typing alias is subscriptable, add `__class_getitem__` to ClassDef
        func_to_add = _extract_constant_node(CLASS_GETITEM_TEMPLATE)
        class_def.locals["__class_getitem__"] = [func_to_add]
    else:
        # If not, make sure that `__class_getitem__` access is forbidden.
        # This is an issue in cases where the aliased class implements it,
        # but the typing alias isn't subscriptable. E.g., `typing.ByteString` for PY39+
        _forbid_class_getitem_access(class_def)

    # Avoid re-instantiating this class every time it's seen
    node._explicit_inference = lambda node, context: iter([class_def])
    return iter([class_def])


def _looks_like_special_alias(node: nodes.Call) -> bool:
    """Return True if call is for Tuple or Callable alias.

    In PY37 and PY38 the call is to '_VariadicGenericAlias' with 'tuple' as
    first argument. In PY39+ it is replaced by a call to '_TupleType'.

    PY37: Tuple = _VariadicGenericAlias(tuple, (), inst=False, special=True)
    PY39: Tuple = _TupleType(tuple, -1, inst=False, name='Tuple')

    PY37: Callable = _VariadicGenericAlias(collections.abc.Callable, (), special=True)
    PY39: Callable = _CallableType(collections.abc.Callable, 2)
    """
    return (
        isinstance(node.func, nodes.Name)
        and node.args
        and (
            (
                node.func.name == "_TupleType"
                and isinstance(node.args[0], nodes.Name)
                and node.args[0].name == "tuple"
            )
            or (
                node.func.name == "_CallableType"
                and isinstance(node.args[0], nodes.Attribute)
                and node.args[0].as_string() == "collections.abc.Callable"
            )
        )
    )


def infer_special_alias(
    node: nodes.Call, ctx: context.InferenceContext | None = None
) -> Iterator[nodes.ClassDef]:
    """Infer call to tuple alias as new subscriptable class typing.Tuple."""
    if not (
        isinstance(node.parent, nodes.Assign)
        and len(node.parent.targets) == 1
        and isinstance(node.parent.targets[0], nodes.AssignName)
    ):
        raise UseInferenceDefault
    try:
        res = next(node.args[0].infer(context=ctx))
    except StopIteration as e:
        raise InferenceError(node=node.args[0], context=ctx) from e
    if isinstance(res, util.UninferableBase):
        # The inference budget of the context ran out: build no class at all
        # rather than one with an uninferable base that would then be reused.
        raise UseInferenceDefault

    assign_name = node.parent.targets[0]
    class_def = nodes.ClassDef(
        name=assign_name.name,
        parent=node.parent,
        lineno=assign_name.lineno,
        col_offset=assign_name.col_offset,
        end_lineno=assign_name.end_lineno,
        end_col_offset=assign_name.end_col_offset,
    )
    class_def.postinit(bases=[res], body=[], decorators=None)
    func_to_add = _extract_constant_node(CLASS_GETITEM_TEMPLATE)
    class_def.locals["__class_getitem__"] = [func_to_add]
    # Avoid re-instantiating this class every time it's seen
    node._explicit_inference = lambda node, context: iter([class_def])
    return iter([class_def])


def _looks_like_typing_cast(node: nodes.Call) -> bool:
    return (isinstance(node.func, nodes.Name) and node.func.name == "cast") or (
        isinstance(node.func, nodes.Attribute) and node.func.attrname == "cast"
    )


def infer_typing_cast(
    node: nodes.Call, ctx: context.InferenceContext | None = None
) -> Iterator[nodes.NodeNG]:
    """Infer call to cast() returning same type as casted-from var."""
    if not isinstance(node.func, (nodes.Name, nodes.Attribute)):
        raise UseInferenceDefault

    try:
        func = next(node.func.infer(context=ctx))
    except (InferenceError, StopIteration) as exc:
        raise UseInferenceDefault from exc
    if not (
        isinstance(func, nodes.FunctionDef)
        and func.qname() == "typing.cast"
        and len(node.args) == 2
    ):
        raise UseInferenceDefault

    return node.args[1].infer(context=ctx)


def _typing_transform():
    code = textwrap.dedent("""
    class Generic:
        @classmethod
        def __class_getitem__(cls, item):  return cls
    class ParamSpec:
        @property
        def args(self):
            return ParamSpecArgs(self)
        @property
        def kwargs(self):
            return ParamSpecKwargs(self)
    class ParamSpecArgs: ...
    class ParamSpecKwargs: ...
    class TypeAlias: ...
    class Type:
        @classmethod
        def __class_getitem__(cls, item):  return cls
    class TypeVar:
        @classmethod
        def __class_getitem__(cls, item):  return cls
    class TypeVarTuple: ...
    class ContextManager:
        @classmethod
        def __class_getitem__(cls, item):  return cls
    class AsyncContextManager:
        @classmethod
        def __class_getitem__(cls, item):  return cls
    class Pattern:
        @classmethod
        def __class_getitem__(cls, item):  return cls
    class Match:
        @classmethod
        def __class_getitem__(cls, item):  return cls
    """)
    if PY314_PLUS:
        code += textwrap.dedent("""
    from annotationlib import ForwardRef
    class Union:
        @classmethod
        def __class_getitem__(cls, item): return cls
    """)
    if PY315_PLUS:
        # typing.ByteString was removed from the typing module in Python 3.15
        # (it was deprecated since 3.12 and present at module level until 3.14).
        # Inject a stub so code using `typing.ByteString` can still be inferred.
        code += textwrap.dedent("""
    class ByteString: ...
    """)
    return AstroidBuilder(AstroidManager()).string_build(code)


def register(manager: AstroidManager) -> None:
    manager.register_transform(
        nodes.Call,
        inference_tip(infer_typing_typevar_or_newtype),
        looks_like_typing_typevar_or_newtype,
    )
    manager.register_transform(
        nodes.Subscript, inference_tip(infer_typing_attr), _looks_like_typing_subscript
    )
    manager.register_transform(
        nodes.Call, inference_tip(infer_typing_cast), _looks_like_typing_cast
    )

    manager.register_transform(
        nodes.FunctionDef, inference_tip(infer_typedDict), _looks_like_typedDict
    )

    manager.register_transform(
        nodes.Call, inference_tip(infer_typing_alias), _looks_like_typing_alias
    )
    manager.register_transform(
        nodes.Call, inference_tip(infer_special_alias), _looks_like_special_alias
    )

    if PY312_PLUS:
        register_module_extender(manager, "typing", _typing_transform)
        manager.register_transform(
            nodes.ClassDef,
            inference_tip(infer_typing_generic_class_pep695),
            _looks_like_generic_class_pep695,
        )


def build_type_alias_object(node: nodes.TypeAlias) -> bases.Instance:
    """Build the ``typing.TypeAliasType`` object a ``type`` statement binds.

    The object exposes the aliased value under ``__value__``, its type
    parameters under ``__type_params__`` and ``__parameters__``, and its name
    and module. Members of the aliased type are deliberately not reachable
    through it, because the alias object is not the aliased type.
    """
    cached = getattr(node, "_alias_object", None)
    if cached is not None:
        return cached

    class_def = _extract_single_node(TYPE_ALIAS_TYPE_TEMPLATE)
    manager = AstroidManager()
    typing_module = manager.astroid_cache.get("typing")
    if typing_module is None:
        try:
            typing_module = manager.ast_from_module_name("typing")
        except AstroidError:  # pragma: no cover
            typing_module = None
    if typing_module is not None:
        # So that the qualified name of the alias object is
        # ``typing.TypeAliasType``.
        class_def.parent = typing_module

    parameters = nodes.Tuple(parent=class_def)
    parameters.postinit(elts=list(node.type_params))

    name = node.name.name if isinstance(node.name, nodes.AssignName) else ""
    class_def.instance_attrs["__value__"] = [node.value]
    class_def.instance_attrs["__type_params__"] = [parameters]
    class_def.instance_attrs["__parameters__"] = [parameters]
    class_def.instance_attrs["__name__"] = [nodes.Const(name, parent=class_def)]
    class_def.instance_attrs["__module__"] = [
        nodes.Const(node.root().qname(), parent=class_def)
    ]

    instance = class_def.instantiate_class()
    node._alias_object = instance  # type: ignore[attr-defined]
    return instance
