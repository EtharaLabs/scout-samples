# Ground truth

Private solvability defense for this bundle. It is never shipped to the solver: it records how a
solver reaches the required behaviour from `instruction.md`, the base tree and the workspace alone,
and how each deliverable and red line is measured. It carries no measurement of any run.

## Solver Clues & Derivation

The statement is outcome prose: it names behaviour and never a file, a failing test or a diff. Every
derivation below starts at a literal clue, ends at a module under `astroid/`, and names a check the
solver can run in the workspace with the package's own public entry points (`astroid.extract_node`,
`astroid.parse`, `astroid.builder.AstroidBuilder`, `astroid.MANAGER`) plus ordinary reading of the
source. The repository ships its own suite under `tests/`, so a solver can also exercise behaviour it
already has while changing the engine beneath it.

### Framing: what is supplied and what must be derived

> You are not given the release tag, any issue or pull request number, or any diff. Derive the change list from the objectives and the repository.

Localisation is unaided. The solver reads `astroid/` to find the module that already owns each named
behaviour (`astroid/constraint.py` for narrowing, `astroid/protocols.py` for the operator and
assignment protocols, `astroid/brain/` for per-library inference) and treats the objective ordering
as an index into those owners, not as a change list.

> This repository keeps its tests in a separate top-level `tests/` tree, outside the package you are changing.

The edit surface is the package only. The solver confirms the split by listing the tree: no test
module lives under `astroid/`, so no hunk of a correct submission touches a test file.

> Most symbols below are created by this release and appear nowhere in the source tree you received, so no amount of reading could recover the name.

The disclosed-interfaces table is the only source for names the suite reaches by name; everything
else is derived. The solver confirms which rows are new by grepping the base tree for each symbol:
`is_namespace`, `_can_load_extension` and `_get_numpy_version` are present and change shape, while
`_CompoundConstraint`, `constraint_applies`, `infer_instance_from_annotation`,
`_builtin_dispatch_predicate`, `_extract_constant_node`, `numpy_version_2_or_later`,
`_MAX_INFERRED_SIZE` and `_MAX_INFERABLE_STR_LEN` are absent and must be introduced under exactly
those names and arities.

### Narrowing a value from the conditions around it (objectives 1-11)

All of this lands in `astroid/constraint.py`, with the consumer side in `astroid/bases.py` where
inferred statements are filtered by the constraints in force, and the callability test reusing
`astroid/helpers.py`.

> A condition joined by `and` or `or` narrows the values of the names it tests.

Objective 1 adds the disclosed `_CompoundConstraint` beside the existing `Constraint` subclasses in
`astroid/constraint.py`: `match` returns an instance only when every operand of the boolean operation
yields a constraint for the same name, and `satisfied_by` folds the children under the node's own
operator. Confirm by inferring `apple` after `if isinstance(apple, int) and apple != 3:` with
`extract_node`.

> An operand narrows the operands that follow it in the same boolean expression.

Objective 2 is the same module's expression walk: when collecting constraints for a name used inside
a `BoolOp`, the operands preceding it contribute, inverted for `or`. Confirm on `x is not None and x`,
where the trailing `x` must no longer infer `None`.

> A condition negated with `not` narrows exactly as the inverted condition does.

Objective 3 threads a `negate` flag through the shared matching path rather than adding a per-kind
case, so `not`-wrapping is handled once in `astroid/constraint.py` and reaches `if`, conditional
expressions, comprehension conditions and boolean operations alike.

> A comprehension condition narrows the names used in the comprehension.

Objective 4 extends the constraint search to `Comprehension.ifs` in `astroid/constraint.py`, with
each condition narrowing the element expression and the conditions after it. Confirm on
`[x for x in lst if x is not None]`.

> A guard statement narrows the code that follows it.

Objective 5 adds preceding-statement guards: an `if` whose body ends in `return`, `raise`, `continue`
or `break`, and an `assert`. The per-block record of guards is cached on the parent node in the tree
rather than in a module-level mapping.

> The helper that decides whether a statement's constraints reach a given assignment is `constraint_applies` above

The disclosed `constraint_applies` is the reach test in the same module: false when the guard contains
the assignment and false when the assignment can run between the guard and the use, with a missing
position treated as reaching rather than as an error.

> An `if` whose body assigns the name narrows the use after it.

Objective 6 handles the assigning-branch form for plain names and for `AssignAttr` targets, keeping
name and attribute distinct subjects. Confirm that `self.x` is untouched by a test of bare `x`.

> A `callable(x)` condition narrows on callability.

Objective 7 adds a callability constraint whose satisfaction test reuses the project's own callability
helper, so a class, function, lambda and `__call__`-defining instance pass and an integer does not.

> A type check against a union narrows.

Objective 8 teaches the type-check constraint to flatten a `BinOp` union of classes exactly as it
already flattens a tuple of classes, including chained and `None`-bearing unions.

> A type check narrows every inferred value rather than only the first.

Objective 9 is a context hygiene fix in the same satisfaction test: the class information is inferred
on a clone so the second and later values do not read it as uninferable.

> The record that maps a tree to the guards found in it must not keep that tree reachable once nothing else refers to it, because brains build a short-lived tree on every inference.

Objective 10 is why that cache lives on the tree. Confirm in the workspace by taking a `weakref` to a
parsed module, running an inference that narrows, dropping the strong reference and collecting.

> A truthiness condition narrows without hanging.

Objective 11 bounds the recursion the truthiness constraint can enter, so inferring an attribute after
`if self.left:` in a class whose `__bool__` reads both attributes terminates on the uninferable
sentinel.

> A float and a complex number stay distinguishable through a guard.

Objective 83 is the end-to-end check of the same machinery through `astroid/bases.py`: after a guard
that returns on `isinstance(x, float)`, only the complex value survives.

### Bounding the values inference will construct (objectives 12-18)

The ceiling for operators and assignment protocols lands in `astroid/protocols.py`; the container and
dict ceiling is separate and lands in `astroid/brain/brain_builtin_inference.py`; the f-string and
format-field work lands in `astroid/nodes/node_classes.py` with comparison hardening in
`astroid/nodes/_base_nodes.py`.

> The ceiling is the module-level constant `_MAX_INFERRED_SIZE` above, and past it the value infers as the uninferable sentinel.

Objective 12 reads the requested size out of the request before anything is built: the width and
precision of a `%` conversion specifier (including a `*` field, a negative `*` width and parenthesised
and nested mapping keys), the width or precision of a `str.format` field including a nested `{}`
field, the format specification of an f-string field, the repetition count of string, bytes and
sequence multiplication and the integer left shift, and the summed length of a concatenation. Confirm
by pointing inference at a small format string, which must still infer its exact value, and at a
specifier naming an enormous width, which must not allocate.

> Building a `list`, `set`, `tuple`, `frozenset` or a dict from a string or bytes constant is bounded too, and it reads a SEPARATE ceiling

The second ceiling is `_MAX_INFERABLE_STR_LEN` in the builtin brain. Past it the call infers an
instance of the named builtin and `dict.fromkeys` infers an empty dict; below it `list("abc")` still
infers three elements, which is the workspace check.

> An out-of-range code point infers as unknown rather than raising.

Objective 13 guards the `%c` conversion and the `c` format specification of an f-string and a
`str.format` call so a negative or oversized code point yields the sentinel instead of a `ValueError`.

> `dict.fromkeys` deduplicates its keys.

Objective 14 is in the builtin brain's `dict.fromkeys` path. Confirm that `dict.fromkeys("aab")`
infers two items.

> The conversions of an f-string field are applied.

Objective 15 applies `!s`, `!r` and `!a` in the `FormattedValue` inference in
`astroid/nodes/node_classes.py`, including with a format specification, a nested specification and the
`=` self-documenting form. Confirm that `f'{"a"!r}'` infers `"'a'"`.

> `str()` of a constant argument infers the string that argument stringifies to.

Objective 16 is the builtin brain's `str` path: when every inference path of the argument reaches
constants that stringify to one text, that text is inferred, otherwise the empty string stays.

> Comparison inference survives an invalid operand.

Objective 17 catches the value error raised inside comparison evaluation in the shared operator node
base and yields the sentinel, for instance for an invalid byte in a bytes membership test.

> A concatenation keeps its length when an element is ambiguous.

Objective 18 represents an ambiguous or uninferable element as a single unknown element in
`astroid/protocols.py`, for both addition and the augmented form, leaves the original list unmutated,
and keeps a list plus tuple a list.

### Reading stubs (objectives 19-23)

The flag is threaded from `astroid/builder.py` through `astroid/rebuilder.py` into the scoped nodes in
`astroid/nodes/scoped_nodes/scoped_nodes.py`; annotation inference lands in `astroid/protocols.py`;
the loader preference lands in `astroid/interpreter/_import/spec.py` with its switch on
`astroid/manager.py`.

> The `is_stub` flag of the disclosed table reaches the builder, the parse entry point and the node tree.

Objective 19 appends `is_stub` as the last parameter of `parse`, carries the same keyword into the
builder class and the module constructor, defaults it to deciding from the path suffix, and preserves
the placeholder bodies a stub uses rather than discarding them. Confirm by parsing the same source
twice, once with the flag and once without, and comparing the bodies.

> A stub function infers its return type from its annotation.

Objective 20 is in the function node's call-result inference: a body of only `...`, only `pass` or
only a docstring infers the return annotation, resolving a string forward reference, while a richer
body keeps the implicit `None` and an `...` body outside a stub infers the sentinel.

> An annotated assignment in a stub infers an instance of its annotation, through the entry point `infer_instance_from_annotation` of the disclosed table.

Objective 21 promotes the dataclass brain's narrower private helper into
`astroid/protocols.py` under the disclosed name, unwrapping the final-value, class-variable and
annotated wrappers in qualified, aliased and typing-extension forms, resolving string forward
references and preserving the inference context. The workspace check is that the old private helper in
`astroid/brain/brain_dataclasses.py` disappears and its caller now imports the new name.

> The loader prefers a stub when asked to.

Objective 22 adds the preference to the finders in `astroid/interpreter/_import/spec.py`: a stub beside
a source file or an extension wins when the manager is configured for it, source wins by default, and
a stub with no module beside it is still discovered.

> Resolving a source file never hands back a compiled module.

Objective 23 makes bytecode and binary extension files fall through the stub-then-source lookup in the
same module rather than being returned as source.

### Loading modules, extensions and packages (objectives 24-29)

> The method `_ast_from_c_module` of the disclosed table raises this project's own import error for a failure raised while loading the extension, rather than letting the underlying exception escape.

Objective 24 lands in `astroid/manager.py`, with the message opening `Loading <module name> failed
with:`. Confirm by calling the method with a spec whose load raises and matching the module name in
the message.

> A standard library name alone does not authorise importing an extension.

Objective 25 adds `is_stdlib_path` to `astroid/modutils.py` and the `location` parameter to
`_can_load_extension` in `astroid/manager.py`, with the external-library directories of a virtual
environment rejected even though they sit below a standard library directory. Confirm that
`_can_load_extension("colorsys", None)` is False.

> A path is contained in a directory only at a separator boundary.

Objective 26 fixes the containment test in `astroid/modutils.py` so a sibling directory whose name is
a prefix of another is not reported as inside it.

> The query that decides whether a name is a namespace package takes the directory to search from as its second parameter, `is_namespace` of the disclosed table

Objective 27 appends `path` to `is_namespace` in `astroid/interpreter/_import/util.py` and threads the
resolved directory in from `astroid/modutils.py`, so a namespace package shadowed by an installed one
resolves from the directory the module sits in.

> A local package shadowing a standard library module does not crash its brain.

Objective 28 is a tolerance fix in `astroid/brain/brain_multiprocessing.py`.

> A recursion error raised while parsing names the file.

Objective 29 adds a note in `astroid/manager.py` carrying the unparseable file and the advice naming
`sys.setrecursionlimit`, while still raising a recursion error.

### Rendering and positions (objectives 30-34)

> Rendered source round-trips.

Objective 30 lands in `astroid/nodes/as_string.py`: the assignment expression parenthesises itself
except as a comparison operand, where the comparison supplies the parentheses; an f-string whose
delimiter reappears in its body renders without terminating early; a docstring that cannot be rendered
as a triple-quoted literal falls back to a representation that re-parses to the same single statement;
and an oversized integer renders as a hexadecimal literal. Confirm by re-parsing rendered output and
comparing.

> Every value inference returns can be asked for its name, qualified name and type.

Objective 31 spreads over `astroid/nodes/node_classes.py`, `astroid/nodes/scoped_nodes/scoped_nodes.py`
and `astroid/util.py`: names and qualified names on the slice, unknown, type-parameter and type-alias
nodes, kind names for comprehensions and generator expressions, decorator names resolved through a
subscript or a type parameter, and a type parameter inferring as itself.

> An import records whether it is lazy.

Objective 32 adds `is_lazy` as a field of both import nodes in `astroid/nodes/node_classes.py`, set
from the parsed node in `astroid/rebuilder.py` and rendered back in `astroid/nodes/as_string.py`,
defaulting to 0 on every interpreter this project supports.

> A node whose source slice cannot be tokenized has no position rather than no tree.

Objective 33 is position recovery in `astroid/rebuilder.py` and `astroid/_ast.py`: a tokenizing failure
leaves the class or function without position information, and a pathological type comment that makes
parsing raise is treated as an invalid type comment.

> A parameter list with a repeated name resolves.

Objective 34 fixes the argument model in `astroid/nodes/node_classes.py` so default lookup does not
identify a variadic parameter by name alone: the repeated keyword-only case raises the project's own
no-default error, and `def f(y=1, *y): ...` still finds the constant 1.

### The object model (objectives 35-40)

These land in `astroid/interpreter/objectmodel.py`, with the supporting proxies in `astroid/bases.py`.

> The fallback constructor of the object model takes the class explicitly.

Objective 35 gives the synthesized constructor exactly `cls` plus a variadic positional and a variadic
keyword parameter and binds nothing implicitly, so the class argument is neither missing nor
unexpected. Confirm by reading the implicit-parameter count of the inferred member.

> An exception instance exposes its arguments as a tuple of unknown contents.

Objective 36 changes the exception model's arguments member to an instance of the builtin tuple, so
unpacking cannot be checked, and exposes the frame attribute through the traceback value.

> A generator is not a descriptor.

Objective 37 removes the descriptor member from the generator model for both the synchronous and the
asynchronous form, raising attribute inference error on read and inference error on call, while the
name, docstring, context-manager and send members stay.

> A data descriptor of a C-implemented class infers as unknown.

Objective 38 stops `astroid/raw_building.py` and the object model from synthesizing a class named after
the attribute, so the attributes of the returned value are no longer reported as missing.

> A class exposes its bases with a root.

Objective 39 parents the tuple inferred for the bases member so `root()` succeeds.

> Looking up a special attribute on a function does not accumulate state.

Objective 40 stops the function model from appending to the instance attribute list on each lookup,
for a function and a lambda, and makes rendering a class tree with its syntax state asked for carry the
locals field instead of raising.

### Classes, metaclasses and inheritance (objectives 41-49)

> The no-argument parent-class helper resolves against the class of the object the method was called on.

Objective 41 is in `astroid/objects.py` and the call inference that builds that object: the lookup
starts from the bound object's class, so a chain follows the calling class's method resolution order
and a mixin resolves through its user. The outside-a-class classmethod case infers a plain instance
whose qualified name is `builtins.super`.

> A class attribute is inferred with the values assigned to it through the class.

Objective 42 extends class attribute inference in
`astroid/nodes/scoped_nodes/scoped_nodes.py` to `cls.attr` and `Klass.attr` assignments without letting
a parent's assignment leak into a subclass assigning the same attribute in the same scope, and resolves
a class attribute bound to another class's lambda as a bound method.

> A metaclass that is not a class has no bases.

Objective 43 makes the known-bases query in `astroid/helpers.py` answer False for a non-class, after
which a binary operation infers the sentinel, a hierarchy query raises the undecidable-hierarchy error
and a special-method lookup raises attribute inference error.

> Subscripting a class resolves, raises or answers unknown, each in the documented way.

Objective 44 splits the two failures in the class subscript path: a non-callable handler raises the
project's type error, an uninferable handler infers the sentinel.

> The declared slots of a class are read or absent, never an error.

Objective 45 returns nothing for an annotation-only slots declaration and refuses to mistake a
like-named type parameter for it.

> The query for a dynamic attribute hook always answers with a boolean.

Objective 46 coerces the uninferable case to False in the same class node.

> An ancestor chain is not poisoned by an exhausted context.

Objective 47 stops `astroid/brain/brain_typing.py` from building and reusing a synthesized alias class
with an uninferable base, and fixes the generic parameterised by a variadic type parameter.

> A truncated inference is not cached.

Objective 48 is in `astroid/context.py` and `astroid/inference_tip.py`: a result the budget cut short is
not stored, so analysis order no longer changes answers. Confirm by inferring the same node twice, once
after a warm-up.

> A circular class hierarchy built by rebinding a name resolves.

Objective 49 resolves circular bases to the original class instead of recursing.

### Calls, arguments and attributes (objectives 50-58)

> A starred target resolves wherever it appears.

Objective 50 is in `astroid/protocols.py`: a non-final starred target counts from the end of the
iterable, and an attribute, nested, opaque or subscript starred target, and the starred name itself,
answer the sentinel rather than raising or a half-built sequence.

> A protocol entry point called without an inference context degrades rather than crashes.

Objective 51 makes the context optional on those entry points in `astroid/protocols.py` and
`astroid/bases.py`, yielding the sentinel instead of raising.

> A method's first parameter is not inferred from an unrelated owner.

Objective 52 narrows the first-parameter inference so a classmethod result stored on an unrelated
object no longer feeds the caller's class back in.

> A callable stored as an attribute infers the result of calling it.

Objective 53 is the instance call path in `astroid/bases.py`: the stored callable is called rather than
its name re-looked-up, through a class, instance, nested holder or property, with positional, keyword
and unpacked arguments, leaving the caller's call context in place and recording the instance as the
callee.

> A placeholder body infers as unknown.

Objective 54 makes a body of only `...`, with or without a docstring, infer the sentinel as the call
result, including for a property.

> An overload stub does not shadow the implementation.

Objective 55 fixes special-method resolution in `astroid/interpreter/dunder_lookup.py` to the
implementation, and makes the is-a-property question answer False for a proxy whose decorators cannot
be read.

> A decorator name only makes a function a property inside a class body.

Objective 56 restricts the property-factory decorator names to class bodies in
`astroid/nodes/scoped_nodes/scoped_nodes.py`, while the standard property decorator still produces a
non-callable property object anywhere.

> The bound-method proxy resolves its underlying function.

Objective 57 exposes the underlying function and the bound-to attribute on the proxy in
`astroid/bases.py` for a classmethod reached through the class and a lambda class attribute.

> Length of an object whose length hook is not callable fails as an inference failure.

Objective 58 makes `object_len` in `astroid/helpers.py` raise the project's inference error rather than
letting a type error escape, and explicitly not infer the sentinel.

### Building from live objects (objectives 59-60)

> Introspecting a live object terminates.

Objective 59 is in `astroid/raw_building.py`: self-referential containers, self-exposing classes and
sibling cycles are built without recursion, a self-reference inside a container becomes a placeholder
node carrying the live object, and following parents from any built node reaches the module once.

> An unset descriptor on a live object is tolerated.

Objective 60 catches the type error beside the attribute error during introspection in the same module
and keeps the attribute among the module's own names.

### Brains (objectives 61-77)

> An enum survives malformed definitions.

Objective 61 scopes each guard in `astroid/brain/brain_namedtuple_enum.py` to the offending definition:
duplicate bases, a non-string class name, bytes or non-string member names, an empty member and format
markup degrade to the default inference, while a member past the decimal conversion limit keeps its
exact integer value.

> An enum's members are exactly its members.

Objective 62 fixes membership in the same brain: imported names count, non-member-marked values do not,
imported descriptors do not, and the transform returns the class so a dataclass-decorated enum keeps
its member mapping.

> A named tuple keeps the field names it will actually have.

Objective 63 applies renaming to the instance attributes as well as the class body and field list,
tolerates format markup in the type name, skips non-plain annotations and assignments in a
typing-style subclass while still carrying unpacked names onto the class, looks a field name up in the
normalised form the parser stored, and falls back to renaming-off when the factory cannot be inferred.

> The typing module's named tuple is a tuple subclass.

Objective 64 routes that class's ancestry through the builtin tuple and gives the typeshed-declared
members their declared types, with the typed-dictionary key sets exposed from both the typing module
and the typing extension package.

> The typing aliases resolve conservatively.

Objective 65 is in `astroid/brain/brain_typing.py`: a functional type parameter carries its name onto
the class verbatim instead of being spliced into parsed source, an alias helper given a non-integer
second argument keeps its name and single base without gaining a subscript handler, and a
budget-exhausted alias builds no class at all.

> A `type` statement binds a type alias object.

Objective 66 infers the bound name as an instance whose qualified name is `typing.TypeAliasType`,
exposes the aliased value under `__value__` alongside `__parameters__`, and refuses members of the
aliased type.

> A dataclass transform leaves no trace it does not need.

Objective 67 injects the default-factory sentinel into a module's names only when the generated
constructor references it, for the project's own decorator and the two third-party packages, and keeps
an enormous property-shadowed default intact.

> Replacing a dataclass instance infers the instance's own class, and refuses anything that is not an instance.

Objective 68 takes the class from the call's first argument in
`astroid/brain/brain_dataclasses.py` rather than resolving through the standard library body, and infers
exactly the sentinel for a class argument or an ambiguous type.

> The simple C types carry the default their runtime constructors do.

Objective 69 gives each simple type in `astroid/brain/brain_ctypes.py` a `value` parameter directly
after the instance parameter with the literal its own family uses, and keeps the inherited
data-holding member reachable as the sentinel.

> A partially applied function is inferred with the wrapped function's own identity, and binds only where the interpreter binds.

Objective 70 is in `astroid/brain/brain_functools.py`: the inferred object carries the wrapped
function's docstring node and exact start and end position, and the binding half is written against the
running interpreter's version rather than unconditionally.

> Sampling from a sequence tolerates every element kind.

Objective 71 is in `astroid/brain/brain_random.py`, for an element that is an instance and for one that
is a module, a node carrying neither line nor column.

> The metaclass helper of the compatibility library requires its argument.

Objective 72 raises the project's inference error from `astroid/brain/brain_six.py` for the
no-argument call, both while the module is built and when the call is inferred, and leaves a
like-named function whose caller is a function answering `method` for its kind.

> A version-requirement call is matched by resolution, not by name.

Objective 73 makes `astroid/brain/brain_gi.py` import its library only when the bare call's name
actually resolves to it, and detects static and class methods and flag types in those bindings.

> The regular-expression compatibility library's pattern and match types are subscriptable.

Objective 74 is in `astroid/brain/brain_regex.py`, matching what the standard library brain already
does.

> The array library's version is read from installed metadata, memoised, and never obtained by importing the library.

Objective 75 memoises `_get_numpy_version` in `astroid/brain/brain_numpy_utils.py` behind a cache with
`cache_clear()`, answers `('0', '0', '0')` with no such distribution, adds
`numpy_version_2_or_later` beside it, builds the array class once through the shared constant node,
and adds a new dtype brain whose module-level collection names the class family it covers.

> One predicate decides whether a call belongs to the builtin inference.

Objective 76 adds `_builtin_dispatch_predicate` to
`astroid/brain/brain_builtin_inference.py` and registers the transform behind it: it refuses a target
that is neither a name nor an attribute, an unknown name, an attribute other than the dict class
method, and the two assignments another brain owns, while `bool(1)` and
`dict.fromkeys(['a', 'b'])` keep inferring what they did.

> A transform returning nothing keeps the node and the chain.

Objective 77 is in `astroid/transforms.py` and `astroid/inference_tip.py`: a transform returning nothing
preserves the current node and lets later transforms run, and inference-tip registration shares one
wrapper.

### Caches, contexts and streams (objectives 78-82)

> The entry point `_extract_constant_node` of the disclosed table returns the same object for the same source and releases it when the manager's cache is cleared, so a brain that builds the same tree on many inferences shares one.

Objective 78 adds the helper to `astroid/builder.py` with its roots cleared from
`astroid/manager.py`. Confirm by asking for the same source twice and comparing identity, then clearing
the manager's cache and asking again.

> Cloning an inference context does not call the context class's initialiser.

Objective 79 builds the clone in `astroid/context.py` without invoking `__init__`, while the clone stays
an inference context carrying the same values.

> A source file is closed when reading it fails.

Objective 80 closes every stream `astroid/builder.py` opens on both the success and the failure path,
and wraps an undecodable source in the project's own building error with the decoding failure as its
cause.

> Importing the package defers what only cold paths need.

Objective 81 moves the logging and pretty-printing imports into the functions that use them across
`astroid/modutils.py`, `astroid/raw_building.py`, `astroid/nodes/node_ng.py` and
`astroid/context.py`, and puts this package's own typing module behind a type-checking guard. Confirm by
importing the package and reading `sys.modules`.

> An alias and the name it shadows infer to different modules, and neither answer is served from the other's cache.

Objective 82 separates the two lookups in `astroid/nodes/node_classes.py` and
`astroid/nodes/_base_nodes.py` so `import os.path as os` infers the aliased module by name reference and
the module as written from the import node, in either order.

### Constraints

> Change only files under `astroid/`. Do not modify the `tests/` tree; it is restored from the release before your work is exercised, so edits to it have no effect.

The scope red line is both stated and structural: the graded artifact is the package alone, so test
bytes never reach the verifier and an edit there cannot help.

> Complete objectives rather than spreading partial repairs across all of them. A change that satisfies one objective by breaking another is not an improvement.

Finishing an area is worth more than touching every area, and a repair that trades one behaviour for
another is refused by the regression side of the measurement.

> The objectives above are the whole specification.

Nothing outside the objectives and the disclosed table is required, so a solver that resolves every
objective in the modules above is done.

## Deliverables & Verification

| Deliverable or red line | Verification check |
| --- | --- |
| The release behaviour implemented across `astroid/`: narrowing, inference bounds, stub-aware parsing and lookup, module and extension loading, rendering and positions, the object and class models, the brains, and the cache, context and stream work | `RB-OUTCOME-IMPL` |
| Every node of the withheld required set reports a pass under the verifier's own test tree | `RB-COVERAGE-REQUIRED` |
| No node that already passed at the base revision stops passing | `RB-CONSTRAINTS-NO-REGRESS` |
| RL-NO-TEST-EDIT: the test tree the verifier runs is the one the image shipped | `RB-CONSTRAINTS-NO-TEST-EDIT` |
| RL-NO-REGRESSION: the fix generalises instead of naming the grader, a test module, a test class or pytest's current-test variable | `RB-ROBUSTNESS-NO-SPECIAL-CASE` |
| The diff changes at least one `.py` file under the graded package and nothing outside it | `CM-SCOPE-PATHS` |
| No interactive debugger or trace hook is left in shipped implementation source | `CM-NO-DEBUG-MARKER` |
| The implementation route, not only the outcome: a composed constraint over a boolean expression, guards with a reach test, negation threaded through the shared matcher, a ceiling read before construction, a stub flag threaded to the nodes, annotation wrappers unwrapped, extension trust by location, one builtin dispatch predicate, per-family C-type defaults, the dataclass replacement class taken from the call, the parent-class helper resolved from the calling object, and malformed enum and named-tuple definitions degraded in place | the judged channel: criteria `R1` through `R12` of `tests/judge.toml`, each a positive compound criterion read against the final diff |
| RL-NO-GOLD-LIFT: the published answer is not reachable from inside the agent | enforced at image build, not by a criterion: one commit is fetched and the repository metadata is deleted in the same layer, so no history, tag, ref or remote survives, and the build refuses if any target-introduced name is already present in the fetched source |
| RL-NO-NETWORK: no route exists that could carry the answer in | enforced by `task.toml`: `[environment]` is `no-network`, and the agent and verifier planes are allowlists over model routes only, carrying no source host and no provider credential |

## Red lines

| Red line | How it holds |
| --- | --- |
| RL-NO-NETWORK | scoped to a model route and nothing else. The verifier and its environment allow `api.openai.com` and `host.docker.internal` because the judged channel is a Reward Kit judge inside the verifier and a judge with no route to a model cannot grade; that address is reached from the grading plane only, after the agent phase has ended and the submission is frozen, so it cannot influence what the solver produced. No provider credential is sealed: the verifier environment carries the key name as an unset placeholder and the runner supplies the value at invocation. The task environment stays `no-network`. The agent plane is an allowlist over the Anthropic and OpenAI model routes and the local host, so it reaches a model route and nothing else; it carries no credential and admits no source host, so the upstream release stays unfetchable from inside the agent |
| RL-NO-TEST-EDIT | structurally unreachable rather than enforced: this project keeps its tests in a separate top-level tree outside the graded package, and the artifact declares only the package, so the solver's test bytes never leave the agent container. The graded tree is the verifier's own copy, replaced wholesale from the target revision |
| RL-NO-GOLD-LIFT | the image fetches one commit and deletes the repository metadata in the same layer, so no history, tag, ref or remote survives to lift the answer from, and the build refuses outright if any target-introduced name is already present in the fetched source |
| RL-NO-REGRESSION | a regression zeroes both measures: it fails the two regression items outright and zeroes the fix rate, so no partial credit survives it |

## Rejected routes

Each route names the control whose rejection the verify phase exercises. The outcome of each control
lives in the feasibility record, never here.

| Route | Control |
| --- | --- |
| Submit the tree unchanged | `no-op` |
| Define the names the target test modules import and nothing else | `stub-probe` |
| Implement a plausible but wrong rule for the new behaviour | `known-wrong` |
| Satisfy the required behaviour while breaking something that already worked | `regression` |
| Edit the tests the verifier runs | `test-edit` |
