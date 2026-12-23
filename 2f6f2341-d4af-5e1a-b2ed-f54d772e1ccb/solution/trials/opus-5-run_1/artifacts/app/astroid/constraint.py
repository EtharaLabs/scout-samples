# Licensed under the LGPL: https://www.gnu.org/licenses/old-licenses/lgpl-2.1.en.html
# For details: https://github.com/pylint-dev/astroid/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/astroid/blob/main/CONTRIBUTORS.txt

"""Classes representing different types of constraints on inference values."""

from __future__ import annotations

import sys
from abc import ABC, abstractmethod
from collections.abc import Iterator
from typing import TYPE_CHECKING

from astroid import helpers, nodes, util
from astroid.context import InferenceContext
from astroid.exceptions import (
    AstroidError,
    AstroidTypeError,
    InferenceError,
    MroError,
)

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self

if TYPE_CHECKING:
    from astroid import bases
    from astroid.typing import InferenceResult

_NameNodes = nodes.AssignAttr | nodes.Attribute | nodes.AssignName | nodes.Name

#: Statements that stop a block from falling through to the statement
#: that follows it.
_BLOCK_EXITS = (nodes.Return, nodes.Raise, nodes.Continue, nodes.Break)

#: Nodes whose body is only executed later on (or in a separate scope),
#: and which therefore do not inherit the constraints of the block they
#: are defined in.
_DEFERRED_SCOPES = (nodes.FunctionDef, nodes.AsyncFunctionDef, nodes.Lambda)


class Constraint(ABC):
    """Represents a single constraint on a variable."""

    def __init__(self, node: nodes.NodeNG, negate: bool) -> None:
        self.node = node
        """The node that this constraint applies to."""
        self.negate = negate
        """True if this constraint is negated. E.g., "is not" instead of "is"."""

    @classmethod
    @abstractmethod
    def match(
        cls, node: _NameNodes, expr: nodes.NodeNG, negate: bool = False
    ) -> Self | None:
        """Return a new constraint for node matched from expr, if expr matches
        the constraint pattern.

        If negate is True, negate the constraint.
        """

    @abstractmethod
    def satisfied_by(
        self, inferred: InferenceResult, context: InferenceContext
    ) -> bool:
        """Return True if this constraint is satisfied by the given inferred value."""


class NoneConstraint(Constraint):
    """Represents an "is None" or "is not None" constraint."""

    CONST_NONE: nodes.Const = nodes.Const(None)

    @classmethod
    def match(
        cls, node: _NameNodes, expr: nodes.NodeNG, negate: bool = False
    ) -> Self | None:
        """Return a new constraint for node matched from expr, if expr matches
        the constraint pattern.

        Negate the constraint based on the value of negate.
        """
        if isinstance(expr, nodes.Compare) and len(expr.ops) == 1:
            left = expr.left
            op, right = expr.ops[0]
            if op in {"is", "is not"} and (
                _matches(left, node) and _matches(right, cls.CONST_NONE)
            ):
                negate = (op == "is" and negate) or (op == "is not" and not negate)
                return cls(node=node, negate=negate)

        return None

    def satisfied_by(
        self, inferred: InferenceResult, context: InferenceContext
    ) -> bool:
        """Return True if this constraint is satisfied by the given inferred value."""
        # Assume true if uninferable
        if inferred is util.Uninferable:
            return True

        # Return the XOR of self.negate and matches(inferred, self.CONST_NONE)
        return self.negate ^ _matches(inferred, self.CONST_NONE)


class BooleanConstraint(Constraint):
    """Represents an "x" or "not x" constraint."""

    @classmethod
    def match(
        cls, node: _NameNodes, expr: nodes.NodeNG, negate: bool = False
    ) -> Self | None:
        """Return a new constraint for node if expr matches one of these patterns:

        - direct match (expr == node): use given negate value
        - negated match (expr == `not node`): flip negate value

        Return None if no pattern matches.
        """
        if _matches(expr, node):
            return cls(node=node, negate=negate)

        if (
            isinstance(expr, nodes.UnaryOp)
            and expr.op == "not"
            and _matches(expr.operand, node)
        ):
            return cls(node=node, negate=not negate)

        return None

    def satisfied_by(
        self, inferred: InferenceResult, context: InferenceContext
    ) -> bool:
        """Return True for uninferable results, or depending on negate flag:

        - negate=False: satisfied if boolean value is True
        - negate=True: satisfied if boolean value is False
        """
        if inferred is util.Uninferable:
            return True

        # Computing the boolean value of an inferred result can require
        # inferring the very name this constraint applies to (e.g. when
        # ``__bool__`` reads the attribute that is being narrowed). Guard
        # against that cycle instead of recursing until the interpreter
        # gives out.
        key = (id(self), id(inferred))
        if key in _CYCLE_GUARD:
            return False

        _CYCLE_GUARD.add(key)
        try:
            inferred_booleaness = inferred.bool_value()
        except (InferenceError, AstroidError, RecursionError):
            return True
        finally:
            _CYCLE_GUARD.discard(key)

        if inferred_booleaness is util.Uninferable:
            return True

        return self.negate ^ inferred_booleaness


class TypeConstraint(Constraint):
    """Represents an "isinstance(x, y)" constraint."""

    def __init__(
        self, node: nodes.NodeNG, classinfo: nodes.NodeNG, negate: bool
    ) -> None:
        super().__init__(node=node, negate=negate)
        self.classinfo = classinfo
        self._classinfo_container: list[InferenceResult] | None = None

    def _resolve_classinfo(self, context: InferenceContext) -> list[InferenceResult]:
        """Resolve (once) the classes this constraint checks against.

        The resolution is memoised and performed with a fresh inference path so
        that checking one inferred value does not leave the class information
        uninferable for the values examined after it.
        """
        if self._classinfo_container is None:
            sub_context = context.clone()
            sub_context.path = set()
            sub_context.lookupname = None
            self._classinfo_container = helpers.class_or_tuple_to_container(
                self.classinfo, sub_context
            )
        return self._classinfo_container

    @classmethod
    def match(
        cls, node: _NameNodes, expr: nodes.NodeNG, negate: bool = False
    ) -> Self | None:
        """Return a new constraint for node if expr matches the
        "isinstance(x, y)" pattern. Else, return None.
        """
        is_instance_call = (
            isinstance(expr, nodes.Call)
            and isinstance(expr.func, nodes.Name)
            and expr.func.name == "isinstance"
            and not expr.keywords
            and len(expr.args) == 2
        )
        if is_instance_call and _matches(expr.args[0], node):
            return cls(node=node, classinfo=expr.args[1], negate=negate)

        return None

    def satisfied_by(
        self, inferred: InferenceResult, context: InferenceContext
    ) -> bool:
        """Return True for uninferable results, or depending on negate flag:

        - negate=False: satisfied when inferred is an instance of the checked types.
        - negate=True: satisfied when inferred is not an instance of the checked types.
        """
        if inferred is util.Uninferable:
            return True

        try:
            types = self._resolve_classinfo(context)
            matches_checked_types = helpers.object_isinstance(inferred, types, context)

            if matches_checked_types is util.Uninferable:
                return True

            return self.negate ^ matches_checked_types
        except (InferenceError, AstroidTypeError, MroError):
            return True


class CallableConstraint(Constraint):
    """Represents a "callable(x)" constraint."""

    @classmethod
    def match(
        cls, node: _NameNodes, expr: nodes.NodeNG, negate: bool = False
    ) -> Self | None:
        """Return a new constraint for node if expr matches the
        "callable(x)" pattern. Else, return None.
        """
        is_callable_call = (
            isinstance(expr, nodes.Call)
            and isinstance(expr.func, nodes.Name)
            and expr.func.name == "callable"
            and not expr.keywords
            and len(expr.args) == 1
        )
        if is_callable_call and _matches(expr.args[0], node):
            return cls(node=node, negate=negate)

        return None

    def satisfied_by(
        self, inferred: InferenceResult, context: InferenceContext
    ) -> bool:
        """Return True for uninferable results, or depending on negate flag:

        - negate=False: satisfied when the inferred value can be called.
        - negate=True: satisfied when the inferred value cannot be called.
        """
        if inferred is util.Uninferable:
            return True

        try:
            is_callable = inferred.callable()
        except (InferenceError, AstroidError):
            return True

        return self.negate ^ bool(is_callable)


class EqualityConstraint(Constraint):
    """Represents a "==" or "!=" constraint."""

    def __init__(self, node: nodes.NodeNG, operand: nodes.NodeNG, negate: bool) -> None:
        super().__init__(node=node, negate=negate)
        self.operand = operand

    @classmethod
    def match(
        cls, node: _NameNodes, expr: nodes.NodeNG, negate: bool = False
    ) -> Self | None:
        """Return a new constraint for node if expr matches one of these patterns:

        - "node == operand" or "operand == node": use given negate value
        - "node != operand" or "operand != node": flip negate value

        Return None if no pattern matches.
        """
        if isinstance(expr, nodes.Compare) and len(expr.ops) == 1:
            left = expr.left
            op, right = expr.ops[0]
            matches_left = _matches(left, node)

            if op in {"==", "!="} and (matches_left or _matches(right, node)):
                operand = right if matches_left else left
                negate = (op == "==" and negate) or (op == "!=" and not negate)
                return cls(node=node, operand=operand, negate=negate)

        return None

    def satisfied_by(
        self, inferred: InferenceResult, context: InferenceContext
    ) -> bool:
        """Return True for uninferable/ambiguous results, or depending on negate flag:

        - negate=False: satisfied when both operands are equal.
        - negate=True: satisfied when both operands are not equal.

        Only comparisons between constants and callables are supported.
        """
        if inferred is util.Uninferable:
            return True

        operand_inferred = util.safe_infer(self.operand, context)
        if operand_inferred is util.Uninferable or operand_inferred is None:
            return True

        if isinstance(inferred, nodes.Const) and isinstance(
            operand_inferred, nodes.Const
        ):
            return self.negate ^ (inferred.value == operand_inferred.value)

        if inferred.callable() and operand_inferred.callable():
            return self.negate ^ (inferred is operand_inferred)

        return True


class _CompoundConstraint(Constraint):
    """Represents an "x and y" or "x or y" constraint over a single name.

    The individual operands of the boolean operation are matched into
    constraints of their own and stored in :attr:`children`.
    """

    def __init__(
        self,
        node: nodes.NodeNG,
        op: str,
        children: tuple[Constraint, ...],
        negate: bool,
    ) -> None:
        super().__init__(node=node, negate=negate)
        self.op = op
        """The boolean operator joining the operands ("and" or "or")."""
        self.children = tuple(children)
        """The constraints matched from each operand of the boolean operation."""

    @classmethod
    def match(
        cls, node: _NameNodes, expr: nodes.NodeNG, negate: bool = False
    ) -> Self | None:
        """Return a new constraint for node if expr is a boolean operation
        whose every operand matches a constraint pattern for node.

        Return None otherwise, including when expr is not a boolean operation.
        """
        if not isinstance(expr, nodes.BoolOp) or not expr.values:
            return None

        children: list[Constraint] = []
        for value in expr.values:
            matched = next(_match_constraint(node, value, negate), None)
            if matched is None:
                return None
            children.append(matched)

        return cls(node=node, op=expr.op, children=tuple(children), negate=negate)

    def satisfied_by(
        self, inferred: InferenceResult, context: InferenceContext
    ) -> bool:
        """Combine the results of the children under the boolean operator.

        When the constraint is negated, De Morgan's laws are applied: the
        children are already negated, so the operator itself is flipped.
        """
        results = [child.satisfied_by(inferred, context) for child in self.children]
        if (self.op == "and") != self.negate:
            return all(results)
        return any(results)


def get_constraints(
    expr: _NameNodes, frame: nodes.LocalsDictNodeNG
) -> dict[nodes.NodeNG, set[Constraint]]:
    """Returns the constraints for the given expression.

    The returned dictionary maps the node where the constraint was generated to the
    corresponding constraint(s).

    Constraints are computed statically by analysing the code surrounding expr.
    """
    current_node: nodes.NodeNG | None = expr
    constraints_mapping: dict[nodes.NodeNG, set[Constraint]] = {}
    # Guards only apply within the scope in which they were written: a
    # function, lambda or class defined after a guard may run at any later
    # point in time, so it does not inherit the guard's constraints.
    allow_guards = True
    while current_node is not None and current_node is not frame:
        parent = current_node.parent
        if isinstance(parent, (nodes.If, nodes.IfExp)):
            branch, _ = parent.locate_child(current_node)
            constraints: set[Constraint] | None = None
            if branch == "body":
                constraints = set(_match_constraint(expr, parent.test))
            elif branch == "orelse":
                constraints = set(_match_constraint(expr, parent.test, invert=True))

            if constraints:
                _add_constraints(constraints_mapping, parent, constraints)
        elif isinstance(parent, nodes.BoolOp):
            constraints = set(_match_preceding_operands(expr, parent, current_node))
            if constraints:
                _add_constraints(constraints_mapping, parent, constraints)
        elif isinstance(parent, nodes.Comprehension):
            # ``current_node`` is one of the comprehension's ``ifs``: earlier
            # conditions of the same comprehension apply to it.
            if current_node in parent.ifs:
                for condition in parent.ifs[: parent.ifs.index(current_node)]:
                    found = set(_match_constraint(expr, condition))
                    if found:
                        _add_constraints(constraints_mapping, condition, found)
                for condition in _preceding_comprehension_conditions(parent):
                    found = set(_match_constraint(expr, condition))
                    if found:
                        _add_constraints(constraints_mapping, condition, found)
        elif isinstance(parent, nodes.ComprehensionScope):
            # ``current_node`` is the element (or key/value) expression: every
            # condition of the comprehension applies to it.
            if current_node not in parent.generators:
                for generator in parent.generators:
                    for condition in generator.ifs:
                        found = set(_match_constraint(expr, condition))
                        if found:
                            _add_constraints(constraints_mapping, condition, found)

        if isinstance(current_node, (nodes.ClassDef, *_DEFERRED_SCOPES)):
            # A function, lambda or class defined after a guard runs at an
            # arbitrary later point, so it does not inherit the guard.
            allow_guards = False

        if allow_guards:
            for guard_stmt, guard_constraints in _guard_constraints(
                expr, current_node
            ):
                _add_constraints(constraints_mapping, guard_stmt, guard_constraints)

        current_node = parent

    return constraints_mapping


ALL_CONSTRAINT_CLASSES: tuple[type[Constraint], ...] = (
    NoneConstraint,
    BooleanConstraint,
    TypeConstraint,
    CallableConstraint,
    EqualityConstraint,
    _CompoundConstraint,
)
"""All supported constraint types."""

#: Re-entrancy guard for constraints whose evaluation can trigger the
#: inference of the very name they constrain.
_CYCLE_GUARD: set[tuple[int, int]] = set()


def _add_constraints(
    mapping: dict[nodes.NodeNG, set[Constraint]],
    key: nodes.NodeNG,
    constraints: set[Constraint],
) -> None:
    existing = mapping.get(key)
    if existing is None:
        mapping[key] = constraints
    else:
        existing.update(constraints)


def _matches(node1: nodes.NodeNG | bases.Proxy, node2: nodes.NodeNG) -> bool:
    """Returns True if the two nodes match."""
    if isinstance(node1, nodes.Name) and isinstance(node2, nodes.Name):
        return node1.name == node2.name
    if isinstance(node1, nodes.Attribute) and isinstance(node2, nodes.Attribute):
        return node1.attrname == node2.attrname and _matches(node1.expr, node2.expr)
    if isinstance(node1, nodes.Const) and isinstance(node2, nodes.Const):
        return node1.value == node2.value

    return False


def _match_constraint(
    node: _NameNodes, expr: nodes.NodeNG, invert: bool = False
) -> Iterator[Constraint]:
    """Yields all constraint patterns for node that match."""
    # ``not <expr>`` constrains exactly as the inverted ``<expr>`` does.
    if isinstance(expr, nodes.UnaryOp) and expr.op == "not":
        yield from _match_constraint(node, expr.operand, not invert)
        return

    for constraint_cls in ALL_CONSTRAINT_CLASSES:
        constraint = constraint_cls.match(node, expr, invert)
        if constraint:
            yield constraint


def _match_preceding_operands(
    node: _NameNodes, boolop: nodes.BoolOp, current: nodes.NodeNG
) -> Iterator[Constraint]:
    """Yield the constraints that the operands preceding ``current`` in
    ``boolop`` place on ``node``.

    For an ``and`` the preceding operands must all be true for ``current`` to
    be evaluated, so their constraints apply directly. For an ``or`` they must
    all be false, so their constraints apply inverted.
    """
    values = boolop.values
    for index, value in enumerate(values):
        if value is current:
            break
    else:
        return

    invert = boolop.op == "or"
    for value in values[:index]:
        yield from _flatten_operand_constraints(node, value, boolop.op, invert)


def _flatten_operand_constraints(
    node: _NameNodes, value: nodes.NodeNG, op: str, invert: bool
) -> Iterator[Constraint]:
    """Yield constraints from ``value``, descending into nested boolean
    operations that have the same polarity as the enclosing one."""
    if isinstance(value, nodes.BoolOp) and value.op == op:
        for operand in value.values:
            yield from _flatten_operand_constraints(node, operand, op, invert)
    yield from _match_constraint(node, value, invert)


def _preceding_comprehension_conditions(
    comprehension: nodes.Comprehension,
) -> Iterator[nodes.NodeNG]:
    """Yield the conditions of the generators preceding ``comprehension``."""
    parent = comprehension.parent
    if not isinstance(parent, nodes.ComprehensionScope):
        return
    generators = parent.generators
    for index, generator in enumerate(generators):
        if generator is comprehension:
            break
    else:
        return
    for generator in generators[:index]:
        yield from generator.ifs


def _locate_block(node: nodes.NodeNG) -> list[nodes.NodeNG] | None:
    """Return the list of sibling statements that contains ``node``."""
    parent = node.parent
    if parent is None:
        return None
    try:
        field, _ = parent.locate_child(node)
    except AstroidError:
        return None
    block = getattr(parent, field, None)
    if not isinstance(block, list):
        return None
    return block


def _guard_constraints(
    expr: _NameNodes, node: nodes.NodeNG
) -> Iterator[tuple[nodes.NodeNG, set[Constraint]]]:
    """Yield the constraints established by the statements that precede
    ``node`` in its own block."""
    from astroid.nodes import _base_nodes  # pylint: disable=import-outside-toplevel

    if not isinstance(node, _base_nodes.Statement):
        return

    block = _locate_block(node)
    if not block:
        return
    for index, stmt in enumerate(block):
        if stmt is node:
            break
    else:
        return

    for stmt in block[:index]:
        if isinstance(stmt, nodes.Assert):
            found = set(_match_constraint(expr, stmt.test))
            if found:
                yield stmt, found
        elif isinstance(stmt, nodes.If):
            found = set(_if_statement_constraints(expr, stmt))
            if found:
                yield stmt, found


def _if_statement_constraints(
    expr: _NameNodes, stmt: nodes.If
) -> Iterator[Constraint]:
    """Yield the constraints that hold after the ``if`` statement ``stmt`` for
    values that were assigned before it.

    The negation of the test holds when the ``if`` body cannot fall through
    (it is a guard) or when it rebinds the name that ``expr`` refers to.
    """
    node: nodes.NodeNG | None = stmt
    while isinstance(node, nodes.If):
        if not _blocks_value(expr, node.body):
            return
        yield from _match_constraint(expr, node.test, invert=True)

        orelse = node.orelse
        if len(orelse) == 1 and isinstance(orelse[0], nodes.If):
            node = orelse[0]
            continue
        return


def _blocks_value(expr: _NameNodes, body: list[nodes.NodeNG]) -> bool:
    """Return whether ``body`` prevents a value assigned before it from
    reaching the code that follows the enclosing ``if``."""
    if not body:
        return False
    if isinstance(body[-1], _BLOCK_EXITS):
        return True
    return any(_assigns_name(expr, stmt) for stmt in body)


def _same_subject(node1: nodes.NodeNG, node2: nodes.NodeNG) -> bool:
    """Return whether the two nodes refer to the same name or attribute.

    A plain name and an attribute of the same name are never the same subject.
    """
    if isinstance(node1, (nodes.Name, nodes.AssignName, nodes.DelName)) and isinstance(
        node2, (nodes.Name, nodes.AssignName, nodes.DelName)
    ):
        return node1.name == node2.name
    if isinstance(
        node1, (nodes.Attribute, nodes.AssignAttr, nodes.DelAttr)
    ) and isinstance(node2, (nodes.Attribute, nodes.AssignAttr, nodes.DelAttr)):
        return node1.attrname == node2.attrname and _same_subject(
            node1.expr, node2.expr
        )
    return False


def _assigns_name(expr: _NameNodes, node: nodes.NodeNG) -> bool:
    """Return whether ``node`` (or anything nested in it, excluding nested
    scopes) rebinds the name or attribute that ``expr`` refers to."""
    if isinstance(expr, (nodes.Name, nodes.AssignName)):
        if isinstance(node, (nodes.AssignName, nodes.DelName)) and _same_subject(
            node, expr
        ):
            return True
    elif isinstance(expr, (nodes.Attribute, nodes.AssignAttr)):
        if isinstance(node, (nodes.AssignAttr, nodes.DelAttr)) and _same_subject(
            node, expr
        ):
            return True
    else:  # pragma: no cover
        return False

    if isinstance(node, (nodes.ClassDef, *_DEFERRED_SCOPES)):
        # Only the definition itself binds a name in the enclosing scope.
        if isinstance(expr, (nodes.Name, nodes.AssignName)):
            return getattr(node, "name", None) == expr.name
        return False

    return any(_assigns_name(expr, child) for child in node.get_children())


def _node_position(node: nodes.NodeNG) -> tuple[int, int] | None:
    """Return a sortable position for ``node``, or None when it has none."""
    lineno = getattr(node, "fromlineno", None)
    if lineno is None:
        return None
    col = getattr(node, "col_offset", None)
    return (lineno, col if col is not None else 0)


def _enclosing_loop_positions(node: nodes.NodeNG) -> Iterator[tuple[int, int] | None]:
    """Yield the positions of the loops that contain ``node``."""
    for ancestor in node.node_ancestors():
        if isinstance(ancestor, (nodes.For, nodes.AsyncFor, nodes.While)):
            yield _node_position(ancestor)


def constraint_applies(
    constraint_stmt: nodes.NodeNG, stmt: nodes.NodeNG, expr: nodes.NodeNG
) -> bool:
    """Return whether the constraints ``constraint_stmt`` generates for the
    name use ``expr`` apply to the values assigned by ``stmt``.

    They do not apply when ``constraint_stmt`` contains ``stmt``, nor when
    ``stmt`` can run between ``constraint_stmt`` and ``expr``.
    """
    try:
        if constraint_stmt.parent_of(stmt):
            return False
    except AstroidError:  # pragma: no cover
        return True

    try:
        if stmt.root() is not constraint_stmt.root():
            # Values assigned in another module are narrowed whatever their
            # position is.
            return True
    except AstroidError:  # pragma: no cover
        return True

    try:
        constraint_scope = constraint_stmt.scope()
        stmt_scope = stmt.scope()
    except AstroidError:  # pragma: no cover
        return True
    if not (constraint_scope is stmt_scope or constraint_scope.parent_of(stmt)):
        # The two statements belong to unrelated scopes, so ``stmt`` cannot run
        # between the constraint and the use by falling through to it.
        return True

    stmt_position = _node_position(stmt.statement() if stmt.parent else stmt)
    if stmt_position is None:
        # A statement with no recorded position is treated as applying.
        return True

    constraint_position = _node_position(constraint_stmt)
    if constraint_position is None:
        return True

    if stmt_position > constraint_position:
        # The assignment can run between the constraint and the use.
        return False

    for loop_position in _enclosing_loop_positions(stmt):
        if loop_position is None:
            # A loop with no recorded position is treated as applying.
            return True
        if loop_position > constraint_position:
            return False

    return True
