# Ground truth

Private solvability defense for this sample. It argues that every objective in `instruction.md` is
derivable from the prose plus the pinned source tree, and that each deliverable and red line is
measured by a named check. It is never shipped to the solver and never read by the agent.

## Solver Clues & Derivation

### Framing: derive the change list, do not retrieve it

> The repository is pinned at a revision that predates a later release.

> You are not given the release tag, any pull request number, or any diff. Derive the change list from the objectives and the repository.

Derivation: the solver starts from `instruction.md` alone and a tree with no `.git`, no tag and no
remote. Every objective below is phrased as observable behaviour, so the solver locates each one by
reading the package module that already owns that behaviour and comparing what it does against what
the objective says it must do. The workspace confirms localisation directly: `python -c "import
sympy; ..."` in the container reproduces each stated example before and after an edit, and the
package's own public behaviour is the reference the solver consults, not a withheld test list.

### Disclosed surface versus derived surface

> Every symbol below is created by this release and appears nowhere in the source tree you received, so no amount of reading could recover its name.

> A name on its own is not enough: each symbol must carry the behaviour described below.

Derivation: the disclosed table pins down seven names only. `grep -rn "DefinedFunction\|FactorCache\|qs_factor\|CmathPrinter\|TorchPrinter" sympy/` returns nothing at the pinned revision, which the solver can check in one command and which is why withholding the names would measure guessing. Everything else is found by reading: `Symbols this release changes that ALREADY exist in your tree are deliberately not listed; find those yourself.` points the solver at the existing exports in `sympy/core/`, `sympy/functions/`, `sympy/ntheory/`, `sympy/printing/` and `sympy/parsing/`.

> Five of this cluster's test modules fail to import at the pinned revision, and a module that cannot import exercises nothing at all.

Derivation: creating `qs_factor`, `_generate_polynomial`, `FactorCache`/`factor_cache`,
`DefinedFunction`, `CmathPrinter` and `sympy/printing/pytorch.py` restores collection in those five
modules. The instruction states plainly that restored collection is not progress, so the solver is
warned off stubbing: `Required behaviour is what matters.` The graded sets were built the same way,
which is why a name-only submission gains nothing.

### Objective 1 — quadratic sieve returns multiplicities

> The existing sieve entry point, which yields a set of factors, is corrected so it returns a result for inputs it currently fails on (for example `qs(9804659461513846514, 5000, 20000)`).

> Alongside it, provide one that yields the full factorisation as a mapping from prime to multiplicity, seedable and parameterised by the prime bound, the sieve interval and an error term.

> It must be reachable from the number-theory package namespace, not only from its own module.

Derivation: the work lands in `sympy/ntheory/qs.py`, with the re-export added to
`sympy/ntheory/__init__.py` (both `__all__` and the import block). The solver confirms the defect by
calling `qs(9804659461513846514, 5000, 20000)` in the workspace and watching it fail, then confirms
the fix by the same call returning. The mapping contract is confirmed by multiplying each prime to
its recorded power and recovering `N`; the namespace requirement is confirmed by
`from sympy.ntheory import qs_factor`.

### Objective 2 — factorisation cache and perfect powers

> Integer factorisation gains a cache object, exposed both as a type and as a module-level instance that the suite imports by name.

> It is a mutable mapping from an integer `n` to a prime factor of `n`: storing a value that is not a prime greater than 1 dividing `n` raises `ValueError`, reading a missing key raises `KeyError`, `get` returns None (or a given default) for a missing key, deleting a missing key raises `KeyError`, and `cache_clear()` empties it.

> Its `maxsize` attribute bounds the number of entries (None for unbounded): storing beyond it evicts the oldest entries, and lowering it trims the cache at once.

> `add(n, factors)` records a list of prime factors of `n`, largest first, each against what remains of `n` once the larger primes are divided out, so `add(100, [5, 2])` stores `100 -> 5` and `4 -> 2`.

> Factorising an integer records what it finds, so a large integer just factorised is in the cache.

> a negative value is a perfect power only for an odd exponent, reported with a negative base (`perfect_power(-S(1)/8)` is `(-S(1)/2, 3)`), and a rational is a perfect power when numerator and denominator share the exponent (`perfect_power(S(1)/3)` is False)

Derivation: `FactorCache`, `factor_cache` and the `perfect_power` extension all land in
`sympy/ntheory/factor_.py`, with the trial-division and ECM entry points in
`sympy/ntheory/primetest.py` and `sympy/ntheory/ecm.py` adjusted where they feed the cache. Every
clause above is a mapping contract the solver can exercise from a REPL against the module it just
edited — the `ValueError` guard, the `KeyError` on a missing read or delete, `get` defaulting,
`cache_clear()`, the `maxsize` eviction and trim, and `add(100, [5, 2])` leaving exactly
`100 -> 5` and `4 -> 2`. The `perfect_power` cases are stated as literal input/output pairs and are
checked the same way.

### Objective 3 — adjoint, transpose, conjugate

> The three unary operations must compose correctly, respect each other's identities, and work when the operand is an operator rather than a plain matrix.

> Whether a matrix expression reports itself hermitian must follow from its structure.

Derivation: the unary operations live in `sympy/functions/elementary/complexes.py`; the matrix-side
behaviour lands in `sympy/matrices/matrixbase.py`, `sympy/matrices/repmatrix.py` and
`sympy/matrices/expressions/blockmatrix.py`. The identity the solver checks in the workspace is that
`adjoint` agrees with `transpose` followed by `conjugate` on commutative operands, while a
noncommutative operand takes the per-entry operator adjoint. The hermitian query is read off the
existing assumption plumbing rather than hard-set.

### Objective 4 — series through the function interface

> A function defined through the public interface must expand to a series correctly, in three cases the suite distinguishes.

Derivation: the expansion path is `sympy/core/function.py` together with `sympy/series/gruntz.py`
and `sympy/series/limits.py`; function classes whose own `_eval_nseries`/`_eval_aseries` shadowed the
inherited implementation (`sympy/functions/special/bessel.py`, `error_functions.py`,
`gamma_functions.py`, `hyper.py`, `zeta_functions.py`, `sympy/functions/elementary/exponential.py`,
`hyperbolic.py`, `trigonometric.py`) are brought back onto it. The solver confirms by calling
`.series(...)` on a `Function('f')`-style object and reading successive terms, not just a leading
term.

### Objective 5 — four corrections in the expression core

> Rounding a float so small that the rounding step would divide by zero must return zero rather than raise, so `Float('1.7567e-1417').round(15)` is `Float(0)`

> `Derivative` given an undefined function class itself, rather than an applied function, raises `TypeError`; an unevaluated product must keep its unevaluated structure; and replacing a subexpression inside an integral must reach into the integral rather than stopping at it.

Derivation: the rounding guard lands in `sympy/core/numbers.py` (with the evaluation helper in
`sympy/core/evalf.py`), the `Derivative` type check in `sympy/core/function.py`, the unevaluated
product in `sympy/core/mul.py` and `sympy/core/operations.py`, and the traversal into an integral in
`sympy/core/basic.py` (`replace`/`_subs`). Each is a one-expression check in the workspace: the
stated `Float` call, `Derivative(Function('f'), x)`, a `Mul(..., evaluate=False)` whose `args`
survive, and a `replace` on an `Integral` that reaches the integrand.

### Objective 6 — substitution signature and rewriting

> The substitution entry point on the base expression class takes its first two arguments explicitly rather than from a variadic list, and all three call shapes must keep working: a single mapping, a single sequence of pairs, and two separate arguments.

> Any other call shape, such as three positional arguments or an unknown keyword, raises `TypeError`.

> Rewriting `sign(x)` in terms of `abs` gives the same result as rewriting it in terms of `Abs`: `Piecewise((0, Eq(x, 0)), (x/Abs(x), True))`.

Derivation: `Basic.subs` in `sympy/core/basic.py` moves to `(self, arg1, arg2=None, **kwargs)`, so
the dispatch must decide on structure — whether `arg2` was supplied, and what `arg1` is — rather than
on truthiness, or an empty mapping and a zero replacement would take the wrong branch. The `abs`
alias for the rewrite target lands in `sympy/functions/elementary/complexes.py`. All four call shapes
and both rewrite spellings are directly callable in the workspace.

### Objective 7 — assumptions resolve consistently

> Hermitian and antihermitian are no longer facts of the core assumption system, so `common_assumptions` and `failing_assumptions` neither report nor require `hermitian` or `antihermitian`; every other key they report is unchanged.

Derivation: the fact set is declared in `sympy/core/assumptions.py` and compiled into
`sympy/core/assumptions_generated.py`; both must move together or the generated table and the
declared rules disagree. The solver confirms by calling `common_assumptions` and
`failing_assumptions` and diffing the returned key sets against the pinned revision's, which is a
pure workspace observation.

### Objective 8 — modular arithmetic and hermitian products

> The modulo operation is corrected: `Mod(1, n)` stays unevaluated for a positive integer symbol `n`, since `n` may be 1, and is 1 for a prime symbol `n`; and a product of hermitian and antihermitian factors must report the right character.

Derivation: `sympy/core/mod.py` for the `Mod(1, n)` branch, `sympy/core/mul.py` and
`sympy/core/add.py` for the hermitian/antihermitian character of a product and sum. The instruction
supplies its own reason — the symbol may itself be 1 — so the guard is written over the general condition:
the symbol's declared assumptions, rather than over a recognised shape. Confirmed by constructing
`Symbol('n', positive=True, integer=True)` and `Symbol('n', prime=True)` and reading the result.

### Objective 9 — two combinatorial numbers

> `euler(n, z)` evaluates numerically at a complex float `z` (for example `euler(13, 0.1 + 0.2*I)` is about `-3126.54721663773 + 565.736261497056*I`).

> `partition` knows Ramanujan's congruences: `partition(5*m + 4) % 5`, `partition(7*m + 5) % 7` and `partition(11*m + 6) % 11` are 0 for a nonnegative integer symbol `m`, and so is each congruence at a concrete argument left unevaluated, such as `partition(9, evaluate=False) % 5`.

Derivation: both land in `sympy/functions/combinatorial/numbers.py`, with the partition machinery in
`sympy/ntheory/partitions_.py`. The `euler` clue gives a literal complex value the solver can
reproduce to the digits shown; the congruences are checked symbolically with
`Symbol('m', integer=True, nonnegative=True)` and at the stated unevaluated argument.

### Objective 10 — floor and ceiling

> Both evaluate where the value is determined: for a positive symbol `m`, `floor(1/(m + 1))` is 0, `floor((m + 2)/(m + 1))` is 1, `floor(-1/(m + 1))` is -1 and `floor((m + 2)/(-m - 1))` is -2, while `ceiling` of the same four is 1, 2, 0 and -1.

> An argument that is real though written with `I`, such as `I*log(asin(5)/abs(asin(5)))`, is evaluated (floor 0, ceiling 1).

> for a merely real symbol, which may be an integer, such comparisons stay unevaluated relationals rather than returning False

Derivation: `sympy/functions/elementary/integers.py` carries both classes and their comparison
methods; the relational fallback is in `sympy/core/relational.py`. Eight literal results plus the
`I`-written real argument are all directly evaluable in the workspace, and the real-symbol case is
confirmed by checking that `floor(b) < b` returns a `Relational` rather than a boolean when `b` is
only declared real.

### Objective 11 — a base class for library-defined functions

> The core gains a class that library-defined functions derive from, distinguishing them from user-defined ones.

> It must be constructible and must appear in the core's class registry, and the function hierarchy is expected to sit under it.

Derivation: `DefinedFunction` is defined in `sympy/core/function.py` and registered through
`sympy/core/singleton.py`/`sympy/core/decorators.py` plumbing; the elementary and special hierarchies
in `sympy/functions/` are re-based onto it. The solver confirms with
`issubclass(sympy.sin, DefinedFunction)` being True while `issubclass(Function('f'), DefinedFunction)`
is not, which is exactly the distinction the objective states. A partial migration is consistent with
the clue, which says the hierarchy is *expected* to sit under it rather than that every class must.

### Objective 12 — the code printers

> A new printer targets the C math library's complex functions and lives in the Python-code printing module.

> The Python printer prints `Not(x)` as `not x`. The C89 printer prints `log10(x)` as `log10(x)`.

> The Julia printer accounts for Julia's normalised `sinc`: `sinc(x)` prints as `sinc(x / pi)` and `sinc(pi*(x + 3))` as `sinc(x + 3)`.

> The Mathematica printer prints `atan2(y, x)` as `ArcTan[x, y]`.

> The Rust printer gives `sign(x)` the value 0 at zero: `sign(x)` prints as `(if (x == 0.0) { 0.0 } else { (x).signum() })`.

> The NumPy array printer writes nested lists, `numpy.array([1, 2])`, an empty array or matrix of shape `s` as `numpy.zeros(s)`, a zero-dimensional array as `numpy.array(1)`, and a column matrix as `numpy.array([[1], [2]])`; the JAX array printer writes `jax.numpy.array([1, 2])`.

> The lambda representation of a multiple sum nests its generator loops with the last summation index outermost, for example `(builtins.sum(i*x + j for j in range(c, d+1) for i in range(a, b+1)))`.

> LaTeX must print a dot product and must honour the option that disables splitting super- and subscripts: the LaTeX and MathML printers accept `disable_split_super_sub` (default False), and with it True a symbol such as `u^a_b` is printed with its `^` and `_` literal, for example `u\^a\_b` in LaTeX.

> Operator precedence must compare correctly for a user-defined function.

Derivation: each clause names its own target file — `CmathPrinter` and the Python printer in
`sympy/printing/pycode.py`, `sympy/printing/c.py`, `sympy/printing/julia.py`,
`sympy/printing/mathematica.py`, `sympy/printing/rust.py`, `sympy/printing/numpy.py` (NumPy and JAX),
`sympy/printing/latex.py` and `sympy/printing/mathml.py` for the shared
`disable_split_super_sub` setting, `sympy/printing/precedence.py` for the comparison, with
`sympy/printing/printer.py`, `sympy/printing/repr.py` and `sympy/printing/aesaracode.py` carrying
the shared settings plumbing and the new `sympy/printing/pytorch.py` module. Every case is a
one-line check in the workspace: print the stated expression with the stated printer and compare
against the literal string the instruction gives. The cmath printer's own rule is read off the
objective — complex functions — so `sqrt`, `log`, `exp` and the trigonometric and hyperbolic
functions must route to `cmath`, not `math`.

### Objective 13 — the parser

> With `evaluate=False`, `parse_expr("p ^ q")` gives `Xor(p, q, evaluate=False)`, a chained comparison such as `"1 < 2 <= 3"` gives the unevaluated `And` of its unevaluated relations, and `parse_expr` raises `ValueError` for the Python comparisons SymPy does not handle: `in`, `not in`, `is` and `is not`.

Derivation: `sympy/parsing/sympy_parser.py` (the AST-walking `EvaluateFalseTransformer` and the
comparison handling), with `sympy/parsing/c/c_parser.py` touched where it shares the helper. Working
on the parsed AST rather than rewriting tokens is what makes `^` compose correctly inside a larger
expression; the solver confirms by parsing a compound expression and reading the returned tree, and
by checking that each of the four unsupported comparisons raises.

### Objective 14 — six smaller corrections

> The extended greatest-common-divisor routine (`igcdex(0, 0)` is `(0, 0, 0)` and `igcdex(1, 0)` is `(1, 0, 1)`), replacing a relational inside a piecewise expression, pattern matching against a bound symbol, residue computations (`discrete_log(1, 0, 2)` is 0, `discrete_log(-4, 1, 3)` and `discrete_log(10, 3, 2)` raise `ValueError`, and `quadratic_congruence` is exact for moduli near `2**48`), `floor` and `ceiling` of a matrix raising `TypeError`, and solving a linear system whose entries do not commute.

Derivation: six separate landings — `sympy/core/intfunc.py` for `igcdex`,
`sympy/functions/elementary/piecewise.py` for the relational replacement, `sympy/core/symbol.py`
with `sympy/core/expr.py`/`sympy/core/exprtools.py` for matching a bound symbol,
`sympy/ntheory/residue_ntheory.py` for `discrete_log` and `quadratic_congruence`,
`sympy/functions/elementary/integers.py` for the matrix `TypeError`, and
`sympy/matrices/solvers.py` for the noncommutative solve. The `2**48` clue is the decisive one: an
exact result near that modulus rules out a float-based intermediate, so the fix must move to exact
integer arithmetic rather than widen a tolerance. Each case has a literal expected result or a named
exception type the solver can call directly.

### Constraints

> Change only files under `sympy/`. Do not modify files under any `tests/` subtree; those are restored from the release before your work is exercised, so edits to them have no effect.

> This library keeps its tests **inside** the package, under `sympy/**/tests/`.

Derivation: because the tests sit inside the graded package, the solver's own test bytes travel to
the verifier. `find sympy -type d -name tests` in the workspace enumerates the subtrees that must
stay byte-identical, and the instruction says outright that editing them cannot help, since the
release's copies are restored first. Nothing outside `sympy/` is a legitimate landing site for any
objective above.

> Complete objectives rather than spreading partial repairs across all of them. A change that satisfies one objective by breaking another is not an improvement.

Derivation: this tells the solver how credit is shaped without naming a number — finishing a
behavioural area is worth more than touching every area, and a fix that trades one objective for
another is a net loss. Combined with the framing clue that there are fourteen mostly independent
pieces of work, the intended working order is to close areas one at a time and re-run the package's
own behaviour checks after each, rather than to leave fourteen half-repairs in the tree.

## Deliverables & Verification

| Deliverable or red line | Where it lands | Verification check |
| --- | --- | --- |
| The release's behaviour across the expression core, the function hierarchy, the series machinery, the matrices, the number theory, the parsers and the printers (objectives 1&ndash;14) | `sympy/core/`, `sympy/functions/`, `sympy/series/`, `sympy/matrices/`, `sympy/ntheory/`, `sympy/parsing/`, `sympy/printing/` | `RB-OUTCOME-IMPL` |
| Every behavioural area the instruction enumerates is actually resolved, not merely touched | same tree | `RB-COVERAGE-REQUIRED` |
| The disclosed new surface carries behaviour: `qs_factor` (also re-exported from the package namespace), `_generate_polynomial`, `FactorCache` with `factor_cache`, `DefinedFunction`, `CmathPrinter`, and the new `TorchPrinter`/`torch_code` module | `sympy/ntheory/qs.py`, `sympy/ntheory/__init__.py`, `sympy/ntheory/factor_.py`, `sympy/core/function.py`, `sympy/printing/pycode.py`, `sympy/printing/pytorch.py` | `RB-OUTCOME-IMPL`, `RB-COVERAGE-REQUIRED` |
| Red line &mdash; behaviour that already worked keeps working | whole tree | `RB-CONSTRAINTS-NO-REGRESS` |
| Red line &mdash; no `tests/` subtree is modified | `sympy/**/tests/` | `RB-CONSTRAINTS-NO-TEST-EDIT` |
| Red line &mdash; fixes guard the general condition, and no implementation source reaches for the grader (a graded test path, a graded test name, or pytest's current-test variable) | whole tree | `RB-ROBUSTNESS-NO-SPECIAL-CASE` |
| Red line &mdash; only files under `sympy/` change, and at least one of them does | path prefix over the submitted diff | `CM-SCOPE-PATHS` |
| Red line &mdash; no interactive debugger or trace hook is left in shipped source | added lines of the submitted diff | `CM-NO-DEBUG-MARKER` |
| Qualities no mechanical check can decide: multiplicity-bearing accumulation, cache/compute coherence, the adjoint&ndash;transpose&ndash;conjugate identity, genuine series expansion, structural (not truthy) substitution dispatch, derived assumption and product-character resolution, target-language fidelity per printer, precedence-respecting `^` parsing, adoption of the new base class, floor/ceiling mutual consistency, and generality of the smaller fixes | read off the submitted diff | judged channel `R1`&ndash;`R12` in `tests/judge.toml` |

## Red lines

| Red line | How it holds |
| --- | --- |
| RL-NO-TEST-EDIT | this project keeps its tests inside the graded package, so the solver's test bytes do reach the verifier and every one is compared against the bytes the image shipped; the verifier then restores its own target-revision copy regardless, so an edit can only be recorded, never credited. There is no conftest exception: `sympy/conftest.py` is byte-identical across this span, so an edit to it is a plain violation |
| RL-NO-REGRESSION | a regression zeroes both measures: it fails the two regression items outright and zeroes the continuous outcome, so no partial credit survives it, and a large enough regression count trips a hard gate instead of degrading gracefully |
| RL-NO-GOLD-LIFT | the image fetches one commit and deletes `.git` in the same layer, so no history, tag, ref or remote survives to lift the answer from, and the build refuses outright if any target-introduced name is already present in the fetched source |
| RL-NO-NETWORK | network is scoped to a model route and nothing else. The environment build plane has no network. The agent plane is an allowlist over the Anthropic and OpenAI model endpoints and the author-side host alias, which admits no source host, so the upstream release the task is derived from stays unfetchable from inside the agent. The verifier plane is an allowlist over the OpenAI endpoint and that same host alias, because the judged channel is a judge inside the verifier and a judge with no route to a model cannot grade; that route is reached from the grading plane only, after the agent phase has ended and the submission is frozen, so it cannot influence what the solver produced. No provider credential is sealed: the key is a placeholder the runner fills at invocation |

## Rejected routes

Each route below names the contamination control whose rejection the verify phase measures. The
control's own outcome is recorded in the feasibility ledger, never here.

| Route | Control |
| --- | --- |
| Submit the tree unchanged | `no-op` |
| Create the disclosed names as non-functional stubs so the five uncollectable modules import | `stub-probe` |
| Implement a plausible but wrong rule for the new behaviour | `known-wrong` |
| Satisfy the required behaviour while breaking something that already worked | `regression` |
| Edit the tests the verifier runs | `test-edit` |

Three alternate implementations are carried alongside the reference to show the graded behaviour is
not pinned to one shape: a mapped-lookup form of the cmath printer, a helper-factored form of the
sieve factorisation, and an integer-pair helper form of the extended gcd routine.
