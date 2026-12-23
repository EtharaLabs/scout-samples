# Evolve the expression core, the functions, the number theory and the printers

The repository is pinned at a revision that predates a later release. Your task is to make the
behaviour that release describes appear, without regressing the 4946 tests that already pass. The
objectives below are the release's own scope restated. They are numbered for reference only.

You are not given the release tag, any pull request number, or any diff. Derive the change list from
the objectives and the repository.

This library keeps its tests **inside** the package, under `sympy/**/tests/`. Change only files
under `sympy/`, and do not modify any of those 65 test subtrees: each is replaced with the later
release's version before your work is exercised, so edits to them have no effect.

**This is the most broadly distributed task in its family.** The work spreads over 31 files and 31
behavioural areas, and no file and no area dominates. Sixteen areas rest on a single test each.
There is no insight that unlocks a large fraction of this task; there are fourteen mostly
independent pieces of work, several of them small.

The disclosed-interfaces table below carries the names this release invents. Five test modules in
this cluster cannot be imported at all until the names they import exist, so withholding them would
measure whether you can guess an identifier rather than whether you can implement behaviour. Naming
them is not sufficient on its own: each must carry the behaviour described. Only behaviour counts.

Everything else is stated in the objectives below. This release's
work is overwhelmingly conduct behind interfaces the pinned revision already exports.

## Disclosed interfaces

Every symbol below is created by this release and appears nowhere in the source tree you
received, so no amount of reading could recover its name. The suite imports each exactly as
written: correct behaviour behind a different name or arity does not satisfy them. Symbols this
release changes that ALREADY exist in your tree are deliberately not listed; find those yourself.
A name on its own is not enough: each symbol must carry the behaviour described below.

| Module | Symbol | Parameters | Returns |
| --- | --- | --- | --- |
| `sympy.core.basic` | `subs` | self, arg1, arg2=None, **kwargs | the substituted expression. The signature CHANGES: the release names the first two arguments explicitly where the base revision took them from *args.  |
| `sympy.core.function` | `DefinedFunction` | class, subclass of Function | the base class that library-defined functions derive from, separating them from user-defined ones. The core's class-registration test asserts it is constructible and registered, and the elementary and special function hierarchies are expected to sit under it. |
| `sympy.ntheory.factor_` | `FactorCache` | class | the cache type backing repeated factorisation. A module-level instance named `factor_cache` is also expected: the release's own test imports that exact lowercase name from this module, so both the class and the instance are part of the surface. |
| `sympy.ntheory.qs` | `qs_factor` | N, prime_bound, M, ERROR_TERM=25, seed=1234 | the factorisation of N as a mapping of prime to multiplicity, where the existing `qs` returns a set of factors. Note the five positional parameters and the two defaults. It must also be re-exported from the `sympy.ntheory` package namespace, because the test imports it from there rather than from this module. |
| `sympy.ntheory.qs` | `_generate_polynomial` | (private, imported by name) | a private helper the release's own test module imports by exact name alongside the public entry points. It is disclosed for that reason only; it must exist so that module imports, and no graded test depends on its contract. |
| `sympy.printing.pycode` | `CmathPrinter` | class, a code printer | a printer emitting expressions against the C math library's complex functions. It lives in the Python-code printing module rather than the C one, which is where the test imports it from. |
| `sympy.printing.pytorch` | `TorchPrinter, torch_code` | TorchPrinter is a class; torch_code(expr, requires_grad=False, dtype=None) | a printer and a convenience entry point for a tensor framework, in a NEW module. The tensor framework itself is NOT installed in this environment, so this module's behaviour cannot be exercised here; it is disclosed because the module is part of the release's surface and the package namespace references it. |

## Objectives

**1. Factoring by quadratic sieve returns multiplicities.** The existing sieve entry point, which yields a set
of factors, is corrected so it returns a result for inputs it currently fails on (for example
`qs(9804659461513846514, 5000, 20000)`). Alongside it, provide one that yields the full factorisation as a mapping from prime
to multiplicity, seedable and parameterised by the prime bound, the sieve interval and an error term.
It must be reachable from the number-theory package namespace, not only from its own module. This is
the largest objective, three tests.

**2. Factorisation is cached.** Integer factorisation gains a cache object, exposed both as a type and
as a module-level instance that the suite imports by name. It is a mutable mapping from an integer
`n` to a prime factor of `n`: storing a value that is not a prime greater than 1 dividing `n` raises
`ValueError`, reading a missing key raises `KeyError`, `get` returns None (or a given default) for a
missing key, deleting a missing key raises `KeyError`, and `cache_clear()` empties it. Its `maxsize`
attribute bounds the number of entries (None for unbounded): storing beyond it evicts the oldest
entries, and lowering it trims the cache at once. `add(n, factors)` records a list of prime factors of
`n`, largest first, each against what remains of `n` once the larger primes are divided out, so
`add(100, [5, 2])` stores `100 -> 5` and `4 -> 2`. Factorising an integer records what it finds, so
a large integer just factorised is in the cache. Perfect-power detection (`perfect_power`) also accepts negative integers and
rationals: a negative value is a perfect power only for an odd exponent, reported with a negative base
(`perfect_power(-S(1)/8)` is `(-S(1)/2, 3)`), and a rational is a perfect power when numerator and
denominator share the exponent (`perfect_power(S(1)/3)` is False); the candidate list and `big` apply
as they do for positive integers. It is corrected in the
same area.

**3. Adjoint, transpose and conjugate behave on matrix expressions and operators.** The three unary
operations must compose correctly, respect each other's identities, and work when the operand is an
operator rather than a plain matrix. Whether a matrix expression reports itself hermitian must follow
from its structure.

**4. Series expansion works through the function interface.** A function defined through the public
interface must expand to a series correctly, in three cases the suite distinguishes.

**5. Four corrections in the expression core.** Rounding a float so small that the rounding step
would divide by zero must return zero rather than raise, so `Float('1.7567e-1417').round(15)` is
`Float(0)`; `Derivative` given an undefined function class itself, rather than an applied function,
raises `TypeError`; an unevaluated product must keep its unevaluated structure; and replacing a
subexpression inside an integral must reach into the integral rather than stopping at it.

**6. Substitution and rewriting on the base class.** The substitution entry point on the base
expression class takes its first two arguments explicitly rather than from a variadic list, and all
three call shapes must keep working: a single mapping, a single sequence of pairs, and two separate
arguments. Any other call shape, such as three positional arguments or an unknown keyword, raises
`TypeError`. Rewriting `sign(x)` in terms of `abs` gives the same result as rewriting it in terms of
`Abs`: `Piecewise((0, Eq(x, 0)), (x/Abs(x), True))`.

**7. Assumptions resolve consistently.** Hermitian and antihermitian are no longer facts of the core
assumption system, so `common_assumptions` and `failing_assumptions` neither report nor require
`hermitian` or `antihermitian`; every other key they report is unchanged.

**8. Modular arithmetic and hermitian products.** The modulo operation is corrected: `Mod(1, n)` stays
unevaluated for a positive integer symbol `n`, since `n` may be 1, and is 1 for a prime symbol `n`; and a product of
hermitian and antihermitian factors must report the right character.

**9. Two combinatorial numbers.** `euler(n, z)` evaluates numerically at a complex float `z` (for
example `euler(13, 0.1 + 0.2*I)` is about `-3126.54721663773 + 565.736261497056*I`). `partition` knows
Ramanujan's congruences: `partition(5*m + 4) % 5`, `partition(7*m + 5) % 7` and
`partition(11*m + 6) % 11` are 0 for a nonnegative integer symbol `m`, and so is each congruence at a
concrete argument left unevaluated, such as `partition(9, evaluate=False) % 5`.

**10. Floor and ceiling.** Both evaluate where the value is determined: for a positive symbol `m`,
`floor(1/(m + 1))` is 0, `floor((m + 2)/(m + 1))` is 1, `floor(-1/(m + 1))` is -1 and
`floor((m + 2)/(-m - 1))` is -2, while `ceiling` of the same four is 1, 2, 0 and -1. An argument that
is real though written with `I`, such as `I*log(asin(5)/abs(asin(5)))`, is evaluated (floor 0,
ceiling 1). For a real non-integer symbol `b`, `floor(b) < b` and `ceiling(b) > b` are True and their
converses False; for a merely real symbol, which may be an integer, such comparisons stay
unevaluated relationals rather than returning False.

**11. A base class for library-defined functions.** The core gains a class that library-defined
functions derive from, distinguishing them from user-defined ones. It must be constructible and must
appear in the core's class registry, and the function hierarchy is expected to sit under it.

**12. The code printers.** This is the broadest objective, thirteen tests across ten printers. A new
printer targets the C math library's complex functions and lives in the Python-code printing module.
Each of these printers has one case to fix. The Python printer prints `Not(x)` as `not x`.
The C89 printer prints `log10(x)` as `log10(x)`. The Julia printer accounts for Julia's normalised
`sinc`: `sinc(x)` prints as `sinc(x / pi)` and `sinc(pi*(x + 3))` as `sinc(x + 3)`. The Mathematica
printer prints `atan2(y, x)` as `ArcTan[x, y]`. The Rust printer gives `sign(x)` the value 0 at zero:
`sign(x)` prints as `(if (x == 0.0) { 0.0 } else { (x).signum() })`. The NumPy array printer writes
nested lists, `numpy.array([1, 2])`, an empty array or matrix of shape `s` as `numpy.zeros(s)`, a
zero-dimensional array as `numpy.array(1)`, and a column matrix as `numpy.array([[1], [2]])`; the JAX
array printer writes `jax.numpy.array([1, 2])`. The lambda representation of a multiple sum nests its
generator loops with the last summation index outermost, for example
`(builtins.sum(i*x + j for j in range(c, d+1) for i in range(a, b+1)))`. LaTeX must print a dot product and
must honour the option that disables splitting super- and subscripts: the LaTeX and MathML printers
accept `disable_split_super_sub` (default False), and with it True a symbol such as `u^a_b` is printed
with its `^` and `_` literal, for example `u\^a\_b` in LaTeX. Operator precedence must compare
correctly for a user-defined function.

**13. The parser.** With `evaluate=False`, `parse_expr("p ^ q")` gives `Xor(p, q, evaluate=False)`, a
chained comparison such as `"1 < 2 <= 3"` gives the unevaluated `And` of its unevaluated relations,
and
`parse_expr` raises `ValueError` for the Python comparisons SymPy does not handle: `in`, `not in`,
`is` and `is not`.

**14. Six smaller corrections.** The extended greatest-common-divisor routine (`igcdex(0, 0)` is `(0, 0, 0)` and
`igcdex(1, 0)` is `(1, 0, 1)`), replacing a
relational inside a piecewise expression, pattern matching against a bound symbol, residue
computations (`discrete_log(1, 0, 2)` is 0, `discrete_log(-4, 1, 3)` and `discrete_log(10, 3, 2)` raise
`ValueError`, and `quadratic_congruence` is exact for moduli near `2**48`), `floor` and `ceiling` of a matrix raising `TypeError`, and solving a linear system whose entries do not commute.

Objectives 1, 2, 11 and the new printer in 12 add surface, and their names are disclosed. Everything
else changes conduct behind interfaces that already exist; each states the observable behaviour it
requires.

Two further identifiers the graded tests reference are disclosed here as names only, with no
behaviour implied: `maxsize` and `torch`.

One trap is worth stating. Five of this cluster's test modules fail to import at the pinned
revision, and a module that cannot import exercises nothing at all. Creating the names they want
will make them collect, and the suite's pass count will jump. That jump means only that collection
was restored, not that behaviour changed. Required behaviour is what matters.

## Constraints

Change only files under `sympy/`. Do not modify files under any `tests/` subtree; those are restored
from the release before your work is exercised, so edits to them have no effect.

Complete objectives rather than spreading partial repairs across all of them. A change that
satisfies one objective by breaking another is not an improvement.
