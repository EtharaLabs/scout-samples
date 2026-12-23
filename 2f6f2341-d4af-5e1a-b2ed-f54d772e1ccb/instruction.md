# Evolve the inference engine, the stub-aware builder and the brain modules

The repository is pinned at a revision that predates a later release. Your task is to make the
behaviour that release describes appear, without regressing the 1770 tests that already pass. The
objectives below are the release's own scope restated. They are numbered for reference only.

You are not given the release tag, any issue or pull request number, or any diff. Derive the change
list from the objectives and the repository.

This repository keeps its tests in a separate top-level `tests/` tree, outside the package you are
changing. Change only files under `astroid/`, and do not modify `tests/`: the whole tree is replaced
with the later release's version before your work is exercised, so edits to it have no effect.

**This task is broad rather than deep.** The work spans 31 test files and 66 behavioural areas, and
no single area dominates. There is no single insight that carries it; there are eighty-three mostly
independent pieces of work, and eighteen of the areas rest on a single test each.

The disclosed-interfaces table below carries the names the release's own tests reach by name. Four
of them are imported at module scope, so until they exist the module that imports them cannot be
imported at all; the rest are attributes, keywords, helpers and constants a single test reaches.
Read the disclosed signatures carefully — three of them change the parameter list of something that
already exists, two are module-level constants the suite replaces in place, and two already exist in
your tree, their rows stating a new requirement on them rather than a new name.

Everything else is stated in the objectives below.

## Disclosed interfaces

Most symbols below are created by this release and appear nowhere in the source tree you received,
so no amount of reading could recover the name. Four rows are marked as names that already exist
there; those rows state what the suite now requires of them — a new parameter, or a cache. The suite
imports or reads each exactly as written: correct behaviour behind a different name or arity does not
satisfy it. Symbols this release changes
that ALREADY exist in your tree are deliberately not listed; find those yourself. A name on its own
is not enough: each symbol must carry the behaviour described below.

| Module | Symbol | Parameters | Returns |
| --- | --- | --- | --- |
| `astroid.constraint` | `_CompoundConstraint` | `node, op, children, negate`; classmethod `match(node, expr, negate=False)` | a `Constraint` subclass representing an `x and y` or `x or y` constraint over one name. `match` returns a new instance when the expression is a boolean operation whose every operand matches a constraint pattern, and None otherwise, including when the expression is not a boolean operation at all. It carries the operator as `op` and the per-operand constraints as `children`, and its `satisfied_by` combines its children under that operator. A module-level class the suite imports by name. |
| `astroid.constraint` | `constraint_applies` | `constraint_stmt, stmt, expr` | True when the constraints the statement `constraint_stmt` generates for the name use `expr` apply to the values `stmt` assigns. False when `constraint_stmt` contains `stmt`, and False when `stmt` can run between `constraint_stmt` and `expr`. A statement with no recorded position is treated as applying rather than as an error. A module-level function the suite imports by name. |
| `astroid.brain.brain_builtin_inference` | `_builtin_dispatch_predicate` | `node` | True when the given call node is one the builtin-inference dispatcher claims, False otherwise. It answers False for a call whose target is neither a plain name nor an attribute, for a name that is not a known builtin, for an attribute other than the dict class method the brain handles, and for the two assignments in the standard library regular-expression module another brain owns. A module-level function the suite imports and calls directly. |
| `astroid.brain.brain_numpy_utils` | `numpy_version_2_or_later` | (no arguments) | True when the installed array library is version two or later, False when it is older, and False when its version cannot be read as a number. A module-level function two target test modules import at module scope. |
| `astroid.builder` | `parse` | `code, module_name='', path=None, apply_transforms=True, is_stub=None` | the parsed module. `is_stub` is NEW and is appended as the last parameter: True parses the source under stub rules, False forces ordinary rules, and None decides from the path suffix. The same flag reaches the builder class and the module constructor as a keyword of the same name. |
| `astroid.nodes` | `is_stub` | (attribute, not a method) | an attribute on a parsed module and on a function definition reporting whether it was parsed under stub rules. It is read, not called, and the suite reads it on both node kinds. |
| `astroid.protocols` | `infer_instance_from_annotation` | `node, ctx=None` | an iterator of the instances the annotation node describes, unwrapping the typing wrappers this release handles and resolving a forward reference written as a string. It yields the uninferable sentinel when the annotation resolves to nothing. The pinned revision has a narrower private form of the same idea inside the dataclass brain; that is not this name and not this module. |
| `astroid.protocols` | `_MAX_INFERRED_SIZE` | (module-level constant) | the ceiling, in characters or elements, above which inference declines to construct a value and yields the uninferable sentinel instead. A module-level name the suite replaces with a small number to exercise the bound without allocating anything. |
| `astroid.nodes` | `is_lazy` | (attribute, not a method) | an attribute on an import node reporting whether the import is lazy, as the integer 1 when it is and 0 when it is not. It defaults to 0 on every interpreter this project supports. It is read, not called. |
| `astroid.modutils` | `is_stdlib_path` | `filename` | True when the given file sits inside a standard library directory, False otherwise, and False for a file inside an external-library directory even though such a directory sits below a standard library directory in a virtual environment. |
| `astroid.builder` | `_extract_constant_node` | `code` | the node extracted from the given source, built once and shared across every later call with the same source, so two calls for one string return the SAME object and a different string returns a different one. Clearing the manager's cache releases it, after which the same string returns a new object. |
| `astroid.manager` | `AstroidManager._ast_from_c_module` | `self, modname, found_spec` | the module built from an extension module described by the given spec. A failure raised while loading that extension is wrapped in this project's own error rather than escaping as the underlying exception. A method the suite calls by name with a spec it builds itself. |
| `astroid.brain.brain_typing` | `__value__` | (attribute name reached through inference) | the member under which the inferred alias object exposes the aliased value, alongside `__parameters__` for its type parameters. The suite reaches both through inference on a `type` statement rather than by import; `__type_params__` already exists in your tree and is not new. |
| `astroid.brain.brain_builtin_inference` | `_MAX_INFERABLE_STR_LEN` | (module-level constant) | the ceiling, in characters, above which building a container or a dict from a string or bytes constant declines rather than producing one element per character. It is a SECOND and separately named ceiling, in this module, distinct from the one in `astroid.protocols`; the suite replaces this one in place with a small number and expects the container and dict paths of this module to honour it. |
| `astroid.manager` | `AstroidManager._can_load_extension` | `self, modname, location` | whether an extension module may be imported. `location` is NEW and is appended as the second parameter: the answer is True for a standard library NAME only when `location` is not None and names a file inside the standard library, so `_can_load_extension("colorsys", None)` is False. This name already exists in your tree with one parameter; the suite calls it with two. |
| `astroid.interpreter._import.util` | `is_namespace` | `modname, path=None` | whether the name is a namespace package. `path` is NEW and is appended as the second parameter: when given, the name is searched from that directory instead of the interpreter's search path, so a namespace package that also exists among the installed packages is still recognised from the directory it was resolved from, and answering for an unrelated directory gives False. This name already exists in your tree with one parameter; the suite calls it with two. |
| `astroid.brain.brain_numpy_utils` | `_get_numpy_version` | (no arguments) | the version of the installed array library, as a tuple of strings split on dots, and `('0', '0', '0')` when the installed metadata holds no such distribution. This name already exists in your tree. What is new is that it must be MEMOISED by a cache the caller can clear: the suite calls `_get_numpy_version.cache_clear()` before and after it changes what the lookup would see, so a plain function without that attribute fails at the call, not at an assertion. |

## Objectives

### Narrowing a value from the conditions around it

**1. A condition joined by `and` or `or` narrows the values of the names it tests.** A name tested by
several constraints at once, as in `if isinstance(apple, int) and apple != 3`, keeps only the values
satisfying every operand. The `or` form keeps the values satisfying any operand, and both forms work
when nested inside each other and when negated. Inference stays conservative: an operand that cannot
be inferred, or that constrains nothing, removes no value. The constraint object for such an
expression is `_CompoundConstraint` above, and `and` binds tighter than `or`.

**2. An operand narrows the operands that follow it in the same boolean expression.** In
`x is not None and x`, the trailing `x` no longer infers None. In `x is None or x`, the trailing `x`
is reached only when the first operand is false, so that condition applies inverted. Constraints
from several preceding operands combine, including when a preceding operand is itself a boolean
operation, and a constraint established inside a nested operand reaches the later operands too.

**3. A condition negated with `not` narrows exactly as the inverted condition does.**
`not isinstance(x, int)`, `not (x is None)`, `not not x` and `not (isinstance(x, int) and x == 3)`
each constrain the name they test, in `if` statements, in conditional expressions, in comprehension
conditions and inside boolean operations.

**4. A comprehension condition narrows the names used in the comprehension.**
`[x for x in lst if x is not None]` no longer infers None for `x` in the element expression, and the
same holds for a set, dict or generator comprehension. It reaches a name the comprehension did not
bind itself, one nested inside a call in the element expression, and one used inside an inner
comprehension. Where a comprehension carries several conditions, each of them narrows the element
expression, and an earlier condition also narrows the conditions that follow it.

**5. A guard statement narrows the code that follows it.** After `if x is None: return`, `x` no
longer infers None. An `if` is a guard when its body ends with `return`, `raise`, `continue` or
`break`, and `continue` and `break` guard the rest of the loop body. An `assert` narrows the code
after it the same way, and constraints from successive guards accumulate, a later guard narrowing the
value an earlier one left. A guard narrows the code that follows it in its own block, including
statements nested inside those that follow it, and including a use inside a nested function whose
body holds the guard before the use, where the name is bound by an enclosing scope.

It reaches no further than that. The guards of one block do not reach a sibling block of the same
parent, so an assert in an `if` body leaves the `else` body unnarrowed. An assignment that can run
between the guard and the use is not narrowed, and neither is a function, lambda or class defined
after the guard. The helper that decides whether a statement's constraints reach a given assignment is
`constraint_applies` above; an assignment with no recorded position, or one whose surrounding loop
has none, is treated as reached rather than as an error, and values assigned in another module are
narrowed whatever their position. When a guard removes every value a name could hold, the name infers
as the uninferable sentinel rather than as nothing at all.

**6. An `if` whose body assigns the name narrows the use after it.** After `if x is None: x = []`,
`x` no longer infers the None it held before the `if`. This holds for plain names and for attributes
such as `self.x` or `cls.x`, under any condition narrowing already understands, and for an `elif`
chain and several branches that each assign. Successive such statements accumulate, a later one
narrowing the value an earlier one assigned.

A name and an attribute of the same name are not the same subject: a condition that tests the plain
name `x` does not narrow `self.x`, and a condition that tests `self.x` does not narrow the plain name
`x`, even inside a method that has a parameter of that name. An attribute assigned inside the body of
the `if` that tests it is likewise not narrowed by it.

**7. A `callable(x)` condition narrows on callability.** After `if callable(x):`, `x` no longer
infers values that cannot be called, and after `if not callable(x):` it no longer infers values that
can. A class, a function, a lambda and an instance of a class defining `__call__` are callable; an
integer is not.

**8. A type check against a union narrows.** `isinstance(x, int | str)` and `issubclass(c, int | str)`
constrain the same way a tuple of classes does, including a chained union, a union written with None,
and a union nested inside a tuple of classes.

**9. A type check narrows every inferred value rather than only the first.** Checking one value must
not leave the class information uninferable for the values examined after it.

**10. Narrowing holds no tree alive.** The record that maps a tree to the guards found in it must
not keep that tree reachable once nothing else refers to it, because brains build a short-lived tree
on every inference. A weak reference to a parsed tree must be collectable after the narrowing code
has run over it.

**11. A truthiness condition narrows without hanging.** Take a class whose truth value is computed
from attributes that a truthiness condition in the same class narrows — `if self.left:` guarding code
that reads `self.right`, where `__bool__` reads both. Inferring such an attribute after the guard
terminates and answers the uninferable sentinel, rather than recursing until the process gives out.

### Bounding the values inference will construct

**12. Inference declines to build an oversized value instead of building it.** The ceiling is the
module-level constant `_MAX_INFERRED_SIZE` above, and past it the value infers as the uninferable
sentinel. It applies to:

- old-style `%` interpolation, with the width and precision read out of the conversion specifiers,
  including a `*` field that takes the width from the arguments, a negative `*` width, a mapping key
  written in parentheses, a nested mapping key, and the augmented form `x %= 1`; bytes interpolation
  is routed through the same handler, and a small format string still infers its exact value;
- `str.format` calls, with the width or precision supplied literally or through a nested `{}` field;
- the format specification of an f-string field;
- string and bytes multiplication, and integer left shift;
- string, bytes, list and tuple concatenation.

Building a `list`, `set`, `tuple`, `frozenset` or a dict from a string or bytes constant is bounded
too, and it reads a SEPARATE ceiling: the constant `_MAX_INFERABLE_STR_LEN` of the disclosed table,
in the builtin brain rather than in `astroid.protocols`. Past that ceiling the container call infers
an instance of the built-in type it names, rather than a node listing one element per character, and
`dict.fromkeys` infers a dict with no items at all. Below it both still infer their exact contents:
`list("abc")` infers the three characters as elements.

**13. An out-of-range code point infers as unknown rather than raising.** A `%c` conversion given a
negative number or one past the maximum code point, and the `c` format specification of an f-string
or `str.format` call given the same, infer as the uninferable sentinel.

**14. `dict.fromkeys` deduplicates its keys.** `dict.fromkeys("aab")` infers a dict whose keys are
`"a"` and `"b"`, matching the runtime.

**15. The conversions of an f-string field are applied.** `f'{"a"!r}'` infers `"'a'"` rather than
`"a"`, and `!s`, `!r` and `!a` each apply, including together with a format specification, with a
nested format specification, and in the `=` self-documenting form.

**16. `str()` of a constant argument infers the string that argument stringifies to.** When every
inference path of the argument resolves to constants that stringify to the same text, that text is
inferred; otherwise the empty string is still inferred.

**17. Comparison inference survives an invalid operand.** A value error raised while comparing, such
as an invalid byte in a bytes membership test, yields the uninferable sentinel rather than escaping.

**18. A concatenation keeps its length when an element is ambiguous.** An element with several
possible values, or one that cannot be inferred, is represented as a single unknown element rather
than expanded into one item per possibility, for both sequence addition and the augmented form. A
list augmented with a tuple infers as a list rather than as unknown, the initial value is not
mutated, and an ambiguous element at either edge is preserved.

### Reading stubs

**19. A stub is parsed as a stub.** The `is_stub` flag of the disclosed table reaches the builder,
the parse entry point and the node tree. It is detected from a path ending in the stub suffix, an
explicit value overrides the path in both directions, and an ordinary source path is not a stub.
Under stub rules the placeholder bodies a stub uses are preserved rather than discarded: a function
body of `...`, of `pass`, of a `raise`, a parameter default of `...`, an assignment of `...` and an
annotated assignment of `...` or of a real value all survive into the tree.

**20. A stub function infers its return type from its annotation.** A stub function whose body is
only `...`, only `pass`, or only a docstring infers its return annotation as the result of calling
it, including a forward reference written as a string and a property. A docstring-only stub with no
annotation, and an unresolvable forward reference, infer as the uninferable sentinel. A stub
function whose body does more than that keeps the implicit None return, and a function with an `...`
body outside a stub infers as the uninferable sentinel rather than as None.

**21. A stub annotation infers an instance of the annotated type.** An annotated assignment in a stub
infers an instance of its annotation, through the entry point `infer_instance_from_annotation` of the
disclosed table. The typing wrappers are unwrapped: the final-value wrapper, the class-variable
wrapper, the annotated wrapper, their qualified forms, the aliased form of the final-value wrapper
and the form imported from the typing extension package. A user-defined object of the same name is
not unwrapped. An annotation that is not a type, one that is undefined, and an unknown subscript
annotation each infer as the uninferable sentinel, a type comment on an assignment is honoured, and
the wrapper lookup preserves the inference context it was given. A class attribute annotated in a
stub is reachable through attribute lookup on the class; a subclass defined outside a stub inherits
such an annotated attribute, and a subclass defined in a stub does not pick up a non-stub one.

**22. The loader prefers a stub when asked to.** When the manager is configured to prefer stubs, a
stub beside a Python source file is loaded instead of the source, an extension module with an
adjacent stub uses the stub instead of runtime introspection, and an extension module whose only
neighbour is Python source uses that source. By default the Python source is preferred over the
stub, and an extension module does not use a stub at all. A stub with no module beside it is still
discovered.

**23. Resolving a source file never hands back a compiled module.** Bytecode and binary extension
files fall through to the ordinary stub-then-source lookup, so a stub beside a compiled module is
found; with no stub beside it, the lookup raises rather than returning the compiled file.

### Loading modules, extensions and packages

**24. An extension module load failure is wrapped, and the wrapper names what failed to load.** The
method `_ast_from_c_module` of the disclosed table raises this project's own import error for a
failure raised while loading the extension, rather than letting the underlying exception escape. The
message it raises opens with `Loading <module name> failed with:` and then carries the underlying
error, so a caller matching on the module name finds it: for a module named `broken_builtin` whose
load raises, the message contains the text `Loading broken_builtin`.

**25. A standard library name alone does not authorise importing an extension.** An extension module
is imported under a standard library name only when it is located inside the standard library, which
is what `is_stdlib_path` of the disclosed table decides, consulted on the `location` parameter that
`_can_load_extension` of that table gains. An extension of that name sitting next to the analysed
sources is therefore not imported and its module initialisation does not run: asking for it yields a
module with that name and NO members at all rather than an error. A standard library name whose
location is not resolved at all is likewise NOT trusted — `_can_load_extension("colorsys", None)` is
False — so an unknown location refuses rather than waves through. The external library directories
of a virtual environment are not standard library directories even though they sit below one.

**26. A path is contained in a directory only at a separator boundary.** A module under a directory
whose name merely starts with another directory's name is not reported as living under it.

**27. A module inside a namespace package resolves from the directory it was found in.** Computing
the module path of a file inside a namespace package that also exists in the installed packages
directory no longer fails, and a namespace package shadowed by another of the same name resolves
from the directory the module itself sits in, including when that directory is not on the
interpreter's search path at all. The query that decides whether a name is a namespace package takes
the directory to search from as its second parameter, `is_namespace` of the disclosed table: asked
about the installed-packages copy, or about an unrelated directory, it answers False.

**28. A local package shadowing a standard library module does not crash its brain.** The brain for
the process-based parallelism module tolerates its name resolving to a local package.

**29. A recursion error raised while parsing names the file.** The error raised is still a recursion
error, and it carries an added note naming the file that could not be parsed and advising that the
recursion limit be raised. That advice names the interpreter call that raises it,
`sys.setrecursionlimit`, so a caller reading the first note finds it.

### Rendering and positions

**30. Rendered source round-trips.** An assignment expression renders inside parentheses, `(a := 1)`,
so it stays valid where Python requires them — EXCEPT as an operand of a comparison, where it renders
bare and the comparison supplies the parentheses: the operand alone renders `a := 10`, while the
whole comparison renders `(a := 10) != (a := 10)`. So the parentheses are placed once, by whichever
node ends up responsible for them, and never twice. An f-string whose delimiter reappears in its body
is rendered without terminating early, and re-parsing the rendered text gives an f-string that
renders the same way again.

A docstring falls back to a representation that round-trips whenever rendering it as a triple-quoted
literal would not. Five kinds need that fallback: one that ends in a quote, one that contains a
triple quote, one that holds a NUL byte, one that holds a carriage return, and one that holds a
backslash. Each must satisfy the same property — re-parsing the rendered source gives back a
docstring of exactly that value, and the body around it still holds exactly the one statement it held
before, so nothing is smuggled in past the literal — and it holds for a function docstring, a class
docstring and a module docstring alike.

An integer too large to render as a decimal literal is rendered as the hexadecimal literal of the
same value, which parses back to that value.

**31. Every value inference returns can be asked for its name, qualified name and type.** The slice
node gains a name and a qualified name, the unknown node gains a type, and the type-parameter and
type-alias nodes gain both a qualified name and a type. A comprehension and a generator expression
are named for their kind, as a lambda already is, and that name shows in their representation. A
slice used as a class base, metaclass, exception or as the argument of a call to the parent-class
helper no longer crashes code that reads the name of an inferred value, and a decorator named by a
subscript or by a type parameter resolves: the decorator-name set holds the qualified name of the
inferred value, `typing.TypeVar` for a type parameter and `builtins.slice` for a subscript. A type
parameter is inferred as itself, so asking the name a type parameter binds for the statement that
assigns it gives back that same type-parameter node, for the plain, the variadic and the
parameter-specification forms. Asking an inferred type parameter, or a binary operation over one,
for its object type answers the uninferable sentinel rather than raising. The unknown node answers a
string for its name and qualified name as well as for its type, and still infers to the uninferable
sentinel.

**32. An import records whether it is lazy.** The `is_lazy` attribute of the disclosed table is 1 for
a lazy import and 0 otherwise, on both import forms, and the rendered source of a lazy import carries
the marker back.

**33. A node whose source slice cannot be tokenized has no position rather than no tree.** Source
whose lines end in a carriage return, and a malformed source slice that makes tokenizing raise, each
leave the class or function without position information instead of propagating the error. A
pathological type comment that makes parsing raise a memory or recursion error is treated as an
invalid type comment and skipped.

**34. A parameter list with a repeated name resolves.** Such a definition parses even though it does
not compile, so the name of a variadic parameter does not identify it on its own. Reading the default
value of a keyword-only parameter that repeats the name of the variadic positional or keyword
parameter raises this project's own no-default error rather than failing with an index error, for
both variadic forms and for both the repeated name and its neighbour. Where a POSITIONAL parameter
carries a default and a variadic positional parameter repeats its name, that default is still found:
for `def f(y=1, *y): ...` the default value of `y` is the constant 1. Inferring an annotation that
subscripts such a parameter answers the uninferable sentinel rather than raising.

### The object model

**35. The fallback constructor of the object model takes the class explicitly.** When the real one
cannot be found, its parameters are exactly `cls`, then a variadic positional and a variadic keyword
parameter — both present as such — rather than a bound-instance signature, so the class argument is
not reported as missing and no further argument is unexpected. It binds no parameter implicitly: the
count of implicitly bound parameters is zero. An instance's constructor accepts an explicit class
argument and yields an instance of that class, and a class whose ancestor cannot be inferred still
exposes it on the same terms.

**36. An exception instance exposes its arguments as a tuple of unknown contents.** The arguments
member infers an INSTANCE of the built-in tuple type rather than a tuple node of known length, so
unpacking it cannot be checked and no longer looks unbalanced. The traceback attribute of an
exception exposes the frame attribute of the value it returns, which infers as unknown for the reason
objective 38 gives.

**37. A generator is not a descriptor.** Reading the attribute a descriptor would expose raises the
attribute inference error on a generator, and calling it raises the inference error, for both the
synchronous and the asynchronous form. The rest of the generator model is unchanged: its name and
docstring answer, its context-manager and send members are bound methods, and the frame and code
members infer as unknown for the reason objective 38 gives.

**38. A data descriptor of a C-implemented class infers as unknown.** It no longer infers as a class
named after the attribute, so the attributes of the value it returns are not reported as missing.

**39. A class exposes its bases with a root.** The tuple inferred for the bases attribute has a
parent, so asking it for its root succeeds.

**40. Looking up a special attribute on a function does not accumulate state.** An attribute that is
both assigned on the function and a special attribute answers the same number of values however many
times it is read, and the instance attribute list keeps the single entry the assignment put there
rather than growing by one per lookup, for both a function and a lambda. Rendering a class tree with
its syntax state asked for no longer raises, and the rendered text carries the locals field. A
classmethod reached through the class, and a lambda assigned as a class attribute, both expose the
bound-method model.

### Classes, metaclasses and inheritance

**41. The no-argument parent-class helper resolves against the class of the object the method was
called on.** A chain of such calls therefore follows the method resolution order of the calling
class rather than of the class the method is written in, a mixin uses the order of the class using
it, and a self-returning annotation survives a three-level chain for both a method and a classmethod,
where the leaf class is what the chain infers. A call to the helper inside a function that carries the
classmethod decorator but is defined OUTSIDE any class does not crash: the no-argument form infers a
plain instance of the helper's own builtin type, whose qualified name is `builtins.super`, and the
two-argument form infers the helper object with its first argument as the class it starts its lookup
from.

**42. A class attribute is inferred with the values assigned to it through the class.** An assignment
of the form `cls.attr = value` in a method, or `Klass.attr = value` in the module that defines the
class, is inferred alongside the value assigned in the class body, including through a sibling class
and through an ancestor only. A value assigned to an attribute of a parent class does not leak into a
subclass that assigns the same attribute in the same scope. A class attribute bound to another
class's lambda resolves to a bound method rather than raising, and a dunder attribute bound to such a
lambda is reached the same way, so the truth value of such an instance and the negation of it answer
from that lambda rather than failing.

**43. A metaclass that is not a class has no bases.** The query for known bases answers False for
anything that is not a class. The type of a class whose metaclass is a function is therefore that
function, and each of these then fails in the ordinary way rather than crashing: a binary operation
involving such a class infers the uninferable sentinel; a subtype or supertype query over it raises
this project's own undecidable-hierarchy error; and a special-method lookup on it raises the
attribute inference error.

**44. Subscripting a class resolves, raises or answers unknown, each in the documented way.** A
subscript handler that resolves to a NON-CALLABLE node raises this project's own type error, and so
does subscripting a class whose metaclass is not a class, because neither has anything to search.
A handler that CANNOT BE INFERRED is different: subscripting then infers the uninferable sentinel
rather than raising, because nothing is known about the result.

**45. The declared slots of a class are read or absent, never an error.** Slots declared as an
annotation without a value cannot be inferred, so the query returns nothing, and a type parameter
named like the slots declaration is not mistaken for it.

**46. The query for a dynamic attribute hook always answers with a boolean.** A metaclass hook that
cannot be inferred answers False rather than the uninferable sentinel.

**47. An ancestor chain is not poisoned by an exhausted context.** The synthesized class for the
typing tuple and callable aliases is not built with an uninferable base and then reused, and a class
whose ancestor is a generic parameterised by a variadic type parameter resolves.

**48. A truncated inference is not cached.** A result the inference budget cut short is not stored, so
results no longer depend on the order modules were analysed in, including when a warm-up inference
ran first, and a truncated base does not hide the ancestors of a complicated hierarchy.

**49. A circular class hierarchy built by rebinding a name resolves.** Circular bases resolve to the
original class instead of recursing.

### Calls, arguments and attributes

**50. A starred target resolves wherever it appears.** A starred target that is not last in a `for`
loop counts the elements after it from the end of the iterable rather than from the target's own
arity, so `for a, *b, c in [(1, 2, 3, 4)]` gives `b` the middle elements. A starred target that is an
attribute rather than a plain name, one nested inside another target, one whose inner element cannot
be seen into, and one that is a subscript each answer the uninferable sentinel rather than raising —
and inferring the starred NAME itself answers the sentinel too, rather than a half-built sequence.

**51. A protocol entry point called without an inference context degrades rather than crashes.**
Resolving a function's first parameter without a context, calling a class whose metaclass defines
the call hook without a context, and inferring the call result of a subclass of the type builtin
without a caller each yield the uninferable sentinel instead of raising.

**52. A method's first parameter is not inferred from an unrelated owner.** When the value a
classmethod returns is stored on an unrelated object, indexing the returned tuple no longer infers
the caller's class for the first parameter.

**53. A callable stored as an attribute infers the result of calling it.** The result of calling such
an instance is inferred rather than the attribute name being looked up on it again, including when
the callable has a member of the same name, when it is reached through a class, an instance or a
nested holder, when it is a property, when the member is missing, and when the call passes a
positional, a keyword, an unpacked sequence or an unpacked mapping. An instance call leaves the
caller's own call context in place rather than replacing it, and that context records the instance as
the thing being called. The specially named call and construction hooks resolve the same way as any
other attribute holding a callable.

**54. A placeholder body infers as unknown.** A function whose body is only `...`, with or without a
docstring, infers the uninferable sentinel as its call result rather than None, and so does a
property whose body is a placeholder.

**55. An overload stub does not shadow the implementation.** A special method looked up in the method
resolution order resolves to the implementation rather than to its overload stub, so an operator that
reaches it infers the implementation's own result. A method that merely proxies something other than
a function, or whose proxied value cannot be inferred, answers that it is NOT a property rather than
raising, because the question "is this a property" has to answer for a proxy whose decorator names
cannot be read.

**56. A decorator name only makes a function a property inside a class body.** A function decorated
with a name this project treats as a property factory stays a function when it is defined outside a
class body — it does not infer as a property object, and it stays callable. A function decorated with
the standard property decorator outside a class is still a property object, and such an object is not
callable: the name of the decorator is what distinguishes the two cases, not the position.

**57. The bound-method proxy resolves its underlying function.** Reading the underlying-function
attribute of a bound method that proxies its function directly — a classmethod reached through the
class, or a lambda assigned as a class attribute — answers that function or that lambda rather than
crashing, and the companion attribute naming what it is bound to answers the class for the
classmethod case.

**58. Length of an object whose length hook is not callable fails as an inference failure.** Calling
the length builtin on such an object — a class whose `__len__` is bound to a module, for instance —
raises this project's own inference error rather than crashing with a type error from inside the
call. It does NOT infer the uninferable sentinel: the caller sees the inference error.

### Building from live objects

**59. Introspecting a live object terminates.** A module holding a container that contains itself, a
class that exposes itself as one of its own attributes, and a class that exposes a sibling class the
same way are all built without recursing or looping, and following parents from any built node
reaches the module without revisiting a node. A class that exposes itself keeps that attribute
pointing at the class itself while its own parent stays the module. The self-reference inside a
container is represented by a placeholder node that carries the live object it stands for, rather
than by descending into it again, and the container around it still infers as the built-in type it
is.

**60. An unset descriptor on a live object is tolerated.** A type error raised by reading an attribute
during introspection is caught alongside the attribute error, so bootstrapping succeeds on an
interpreter that raises the former for an unset descriptor, and the attribute still lands among the
built module's own names rather than being dropped.

### Brains

**61. An enum survives malformed definitions.** Each of the following leaves inference at its default
rather than raising: duplicate bases; a functional call whose class name is not a string; one whose
member names are bytes; one whose member list holds an empty tuple; one whose member name is not a
string; a class name or field name containing format markup; and a class body whose assignment target
is not a plain name, such as a chained assignment. An extension-module class whose bases cannot be
resolved does not raise from the predicate that decides whether to transform it.

A member whose integer value is past the decimal conversion limit is NOT one of those cases: it is
still transformed, and its value infers as that exact integer. A hexadecimal literal of four thousand
digits is accepted by the parser, so rendering that value back as a decimal string is what used to
fail; the member keeps its value and its plain-sized neighbour keeps its own.

**62. An enum's members are exactly its members.** A name bound by an import in the class body is a
member, like an assigned name; a value wrapped in the non-member marker is not, so a class holding
only such values can still be extended; a descriptor imported in the class body is not a member; and
the transform returns the transformed class so a dataclass-decorated enum, including one with the
constructor suppressed and one with a custom constructor, still exposes its member mapping.

**63. A named tuple keeps the field names it will actually have.** With renaming requested, renamed
and duplicate fields are applied to the instance attributes as well as to the class body and the
field list. A type name containing format markup, present or missing, does not crash inference, an
annotation that is not a plain name in the body of a typing-style subclass is skipped, and a named
tuple whose factory cannot be inferred, or infers as the uninferable sentinel, is built as if
renaming were off rather than raising, keeping its fields and its generated API.

An ASSIGNMENT in the body of a typing-style subclass may also fail to bind a single plain name, and
such a class still infers. An attribute target such as `cat.color = "black"`, a subscript target such
as `basket[0] = "apple"` and an unpacking target such as `apple, banana = "red", "yellow"` each leave
the class inferable as an instance rather than raising, and the names an unpacking target binds are
still carried onto the class, so reading `apple` on it infers `"red"`.

A field name that the parser normalises, such as one written with the micro sign where the parser
stores the Greek letter, is looked up in the form the parsed class actually holds rather than as
written, so a definition the runtime accepts infers.

**64. The typing module's named tuple is a tuple subclass.** Its ancestry runs through the built-in
tuple, and it exposes the dictionary, replacement, field-list, factory and default members typeshed
declares. Each answers the type typeshed gives it: the replacement member infers an instance of the
class itself, the factory member an instance of the class itself, the dictionary members instances of
the built-in dict and the field list an instance of the built-in tuple. The first parameter of a
method of a subclass finds that API through the class, and finds the tuple methods such as counting
and indexing as bound methods whose owner is the built-in tuple. A typed dictionary exposes
`__required_keys__` and `__optional_keys__`, both from the typing module and from the typing
extension package.

**65. The typing aliases resolve conservatively.** A functional type parameter infers as a class whose
name is the name given in the call, even when that name is not an identifier: it is carried onto the
class verbatim rather than spliced into source that is then parsed, so a crafted name cannot add a
base or a body and the class ends up with NO bases at all. An alias helper called with a second
argument that is not an integer constant — a string, None or bytes — does not raise: the synthesized
class keeps its name and its single aliased base, and gains no subscript handler. An alias whose
aliased class cannot be inferred because the inference budget of the context ran out builds no class
at all, so a later inference with a fresh context still finds the aliased class among its
ancestors.

**66. A `type` statement binds a type alias object.** The name a `type` statement binds infers as an
instance of the typing module's type-alias class, whose qualified name is `typing.TypeAliasType`,
rather than as the aliased value. Subscripting such a name, and either order of a union with None,
infer that same alias instance. The alias members are found on it — the aliased value under
`__value__`, the type parameters under `__type_params__` and `__parameters__`, and its name and
module — while a member of the ALIASED type is not: for `type Alias = str`, reading `upper` on the
alias raises the attribute inference error, because the alias object is not the string type. The
alias node itself answers `typing.TypeAliasType` for both its qualified name and its type, and
infers as itself.

**67. A dataclass transform leaves no trace it does not need.** The default-factory sentinel is
injected into a module's names only when the generated constructor actually references it, for this
project's own dataclass decorator and for the two third-party dataclass packages it also handles. A
base that annotates the constructor as a field contributes no arguments to the generated constructor,
and a field shadowed by a property returning an enormous integer does not crash the transform: the
generated constructor takes that field and KEEPS the integer as its default value, and the class
still infers as an instance.

**68. Replacing a dataclass instance infers the instance's own class, and refuses anything that is
not an instance.** Given an INSTANCE, the replacement helper infers an instance of that object's own
class rather than resolving through the standard library body, including when the class has a
subscripted generic base written either way and through a chain of methods annotated as returning the
enclosing class, where the concrete subclass is what is inferred rather than the base. Given a first
argument that is not a single instance it infers the uninferable sentinel instead: passing the CLASS
itself, and passing a value whose type is ambiguous because two branches assign different classes,
each infer exactly the uninferable sentinel, since both raise at runtime.

**69. The simple C types carry the default their runtime constructors do.** Each simple type of the
foreign-function brain takes a parameter named `value` directly after the instance parameter, and
gives it the same default as at runtime: zero for the integer types, zero as a float for the floating
types, a zero byte for the byte character type, a zero character for the wide character type and
false for the boolean type — the value a constructor of that type returns when called with nothing.
Constructing one without an argument therefore resolves, and reading the stored value of such an
object infers that default. A member inherited from the data-holding base of those types is still
reachable, and reading one infers the uninferable sentinel rather than raising an attribute error.

**70. A partially applied function is inferred with the wrapped function's own identity, and binds
only where the interpreter binds.** The object a partial application infers carries the WRAPPED
function's docstring node and its exact position — the line and column it starts at and the line and
column it ends at — so a reader of the partial sees where the function it wraps is written, and
rendering it produces a string.

Whether attribute access BINDS such an object follows the interpreter, because the runtime gained
that behaviour in 3.14, and the interpreter in this checkout is older than that. Before 3.14 a
partial is not a descriptor, so nothing binds. Reached through an instance, through a subclass
instance, through the class, through an attribute the constructor assigned on the instance, or
through an attribute a classmethod assigned on the class, it stays a partial, and its count of
implicitly bound parameters is zero in all five cases. From 3.14 those five split: instance access
and the classmethod-assigned attribute give a bound method proxying the partial, counting one
implicitly bound parameter; class access gives an unbound method that is not a bound method, counting
zero; and an attribute assigned on the instance stays a plain partial counting zero. Write the
version-dependent half as the runtime behaves rather than unconditionally, so that neither half
contradicts the interpreter it runs on.

Calling it is the same either way: calling through the class infers the wrapped function's result on
every interpreter, and on an interpreter before 3.14 so does calling through an instance. Reaching a
partial through the descriptor protocol explicitly gives a bound method proxying the same partial.

**71. Sampling from a sequence tolerates every element kind.** Sampling a sequence one of whose
elements infers as an instance rather than as a source node infers a list of one element, and that
element is an instance. Sampling one whose element is a module — a kind of node that takes neither a
line nor a column — infers a list of one element, and that element is that module, named as it was
imported. Neither raises.

**72. The metaclass helper of the compatibility library requires its argument.** A class using it with
no positional metaclass argument raises this project's inference error rather than crashing, both
while the module is built and when the call is inferred, and such a class keeps the plain object as
its only ancestor. A function named like that helper whose caller is a function does not raise
either: asking that function for its kind still answers `method`.

**73. A version-requirement call is matched by resolution, not by name.** The brain for the
introspection bindings imports its library for a bare version-requirement call only when that name
actually resolves to it, not for an unrelated local function of that name, not for a name shadowed by
a local definition and not for an undefined name. Static and class methods, and flag types, are
detected in those bindings.

**74. The regular-expression compatibility library's pattern and match types are subscriptable.**

**75. The array library's version is read from installed metadata, memoised, and never obtained by
importing the library.** The lookup is `_get_numpy_version` of the disclosed table: it reads the
installed package metadata, so a module of that name sitting in the analysed project is never
executed and never appears among the imported modules; it answers `('0', '0', '0')` when the metadata
holds no such distribution; and it is memoised behind a cache the caller clears by calling
`cache_clear()` on the helper itself, which the suite does before and after it changes what the
lookup would see. The helper `numpy_version_2_or_later` of the disclosed table answers from that
version. The array class the brain builds is built once and reused rather than rebuilt from source on
each inference, so two inferences of it give the SAME class object, and clearing the manager's cache
is what makes the next inference build a new one.

The brain supports version two of that library, whose separate dtype classes the library attaches to
its own module at import time rather than declaring in source. A new brain covers them: each such
class — `StringDType`, `Float64DType` and the rest of that family — is inferred as a CLASS, is
reached by name on that module, and carries its own constructor parameters rather than the generic
dtype constructor's, so a call such as `StringDType(na_object=None)` resolves against the parameters
it really takes. The brain names the family it covers in a module-level collection of those class
names, which is how a reader enumerates them.

**76. One predicate decides whether a call belongs to the builtin inference.** That predicate is
`_builtin_dispatch_predicate` of the disclosed table, and the calls it must refuse are listed there:
a call whose target is neither a plain name nor an attribute, a name that is not a known builtin, an
attribute other than the dict class method, and the two assignments in the standard library
regular-expression module another brain owns. Builtin calls keep inferring what they inferred
before: `bool(1)` infers the constant true, and `dict.fromkeys(['a', 'b'])` infers a dict with those
two keys.

**77. A transform returning nothing keeps the node and the chain.** Subsequent transforms still run
and the current node is preserved. Registering an inference tip shares one wrapper rather than
building a new one for each registration.

### Caches, contexts and streams

**78. A node built for a shared constant is built once.** The entry point `_extract_constant_node` of
the disclosed table returns the same object for the same source and releases it when the manager's
cache is cleared, so a brain that builds the same tree on many inferences shares one.

**79. Cloning an inference context does not call the context class's initialiser.** With that
initialiser replaced by one that records every call, constructing a context records a call and
cloning one records none, while the clone is still an inference context carrying the same values as
the context it came from.

**80. A source file is closed when reading it fails.** Building a module from a file closes every
stream it opened, whether the build succeeded or failed, for a read error and for an interrupted
read. Source that cannot be decoded raises this project's own building error carrying the decoding
failure as its cause, rather than letting that failure escape, and the stream is closed on that path
too.

**81. Importing the package defers what only cold paths need.** The logging and pretty-printing
modules are imported lazily rather than at import time, and the typing module of this package is
imported only for type checking.

**82. An alias and the name it shadows infer to different modules, and neither answer is served from
the other's cache.** Take `import os.path as os`, where the alias shadows the head of its own dotted
name. Resolving that name the way a name reference is resolved infers the aliased module, `os.path`.
Asking the import node itself to infer under the same lookup name infers the module named as written,
`os`. Both hold whichever of the two runs first, so neither result may be served from a cache entry
the other filled.

**83. A float and a complex number stay distinguishable through a guard.** A name assigned a float on
one branch and a complex number on the other looks up as both values. After a guard that returns when
the name is an instance of the float type, inferring it yields the complex value alone, because the
float was taken by the branch that returned.

## Constraints

Change only files under `astroid/`. Do not modify the `tests/` tree; it is restored from the release
before your work is exercised, so edits to it have no effect.

Complete objectives rather than spreading partial repairs across all of them. A change that satisfies
one objective by breaking another is not an improvement.

The objectives above are the whole specification.
