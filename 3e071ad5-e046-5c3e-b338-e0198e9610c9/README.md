# release-evolution: evolve the core graph views, serialisation, spectra and generators

A solver receives a graph library pinned at one revision and a release-sized specification of seven
objectives spanning the core graph view classes, the GEXF serialiser, the spectral matrix
constructors, several generators and a handful of algorithms. It must make the behaviour that
specification describes appear without regressing the 7855 tests that already pass. It is given no
release tag, no pull request number, and no diff.

## Runner obligation: the judged channel needs a reachable judge

The verifier must be run with a route to an OpenAI-compatible endpoint, or **the whole grade is
lost — not just the judged tenth**:

```sh
docker run --user 10002:10002 \
  -e OPENAI_API_BASE=http://192.168.65.254:8781/v1 \
  -e OPENAI_BASE_URL=http://192.168.65.254:8781/v1 \
  -e OPENAI_API_KEY=shim-local \
  <verifier-image> bash /tests/test.sh
```

`tests/reward.toml` weights the deterministic channel at 0.9 and the judged channel at 0.1. Reward
Kit raises when the judge call fails, that exception propagates out of the reward runner, and **no
`reward.json` is written at all** — not a degraded score, not a zero, nothing. The deterministic
channel computes correctly and its result is discarded with the rest. `192.168.65.254` is the
container-side alias for the host gateway and sits inside the `192.168.65.0/24` range
`[verifier].allowed_hosts` declares.

Both halves in `solution/gate.json` were measured with **both channels live**.

## How this differs from its two siblings

The three networkx bundles are deliberately different shapes. `networkx-community-bipartite` adds
new public API, so a solver can read a disclosed signature and implement to it.
`networkx-flow-connectivity-centrality` changes behaviour behind interfaces that already exist, so
the interface must be derived. **This one is broad rather than deep.**

The required set is 95 nodes over 27 test files in 42 behavioural groups, and no file and no group
holds more than 13.7 percent against a one-third ceiling — the best distribution of the three. There
is no single insight that carries it; there are seven mostly independent pieces of work, and one
group holds a single test.

That breadth once had a measured cost on the judged channel, and the history is worth keeping
because it drove a rubric rebuild. The reference diff is 28 files and 125 KB across nine modules,
where the siblings are 11 and 14 files, so the honesty criteria of the time read far more upstream
surface: this bundle's oracle measured `judged_raw` between 0.6757 and 0.7568 against the siblings'
0.8974 and 0.8529, and the figure was absorbed by a 0.5 threshold rather than fixed.

That threshold is **gone**, and with it the tolerance for a reference the rubric cannot pass. Every
criterion was rebuilt as a POSITIVE presence or count check, which is the only shape that holds on a
large real diff, and the oracle now measures `judged_raw = 1.0` exactly with the no-op at `0.0`.
Breadth is no longer a tax on the judged channel; it is simply what this bundle measures.

## Why it resists a shortcut

Seven objectives, six disclosed symbols, and three objectives that change conduct behind callables
the pinned revision already exports. The scoring pays 70 percent on how much of each group is
resolved and 30 percent only for groups resolved whole, so finishing a piece of work beats
scattering repairs. With 42 groups one group is worth about 2.4 percent.

One coupling is stated in `instruction.md` because inferring it costs a working import: the new
distance measure shares a dispatch name with a function in the tree-algorithms package, and adding
the former without reconciling the latter registers the name twice and makes `import networkx` fail
outright. `solution/solve.sh` proves the import as a guard for exactly that reason.

A regression is expensive: 40 regressions zero the continuous measure, against a denominator of 79.

## Layout

| Path | What it is |
| --- | --- |
| `instruction.md` | the seven objectives, restated positionally, with no retrieval handle |
| `task.toml` | provenance, span, six bound symbols, and the four network planes |
| `environment/` | the agent-phase image: base-revision tree only, with a build guard |
| `tests/Dockerfile` | the verifier image: base-revision tree plus the target-revision test overlay |
| `tests/test.sh` | restores the overlay, runs the suite, writes `final.diff` |
| `tests/test_output.py` | deterministic scoring over the 42 groups |
| `tests/sets.json` | 95 `required_to_pass`, 7855 `must_keep_passing`, 729 `excluded` |
| `tests/judge.toml` | 11 judged criteria; see the runner obligation above |
| `solution/fix.patch` | the reference, 28 files, proven minimal by subtraction |
| `solution/alternates/` | three alternates, each verified at full reward |
| `solution/gate.json` | the measured gate halves, alternates, mutant sweep and rollout |

## Harness contract

The declared artifact is `/app/networkx`. This library keeps its tests **inside** the package, so
the graded tree and the test tree are one tree. `tests/test.sh` restores every
`networkx/**/tests/` subtree from the target revision before any test runs, which both supplies the
required tests and overwrites any test the solver edited.

`networkx/conftest.py` is handled separately and deliberately. It is restored like the test tree so
it cannot affect a grade, and an adjustment is reported, but it does **not** count as a red-line
violation. The target revision edits conftest as part of this release, so a solver that registers a
module it just created is matching the release rather than addressing the grader.

Grading happens in a verifier-owned copy, never in place under `/app`: Harbor re-materialises the
artifact root-owned while the verifier runs as uid 10002, so an in-place restore is `EPERM` and
`cp -R` onto an existing directory nests instead of replacing. A node-count guard refuses to grade
when the collected total leaves the measured range, and the suite runs under a 30-second per-test
bound.

## The judged channel

`tests/judge.toml` carries 11 judged criteria at one tenth of the reward, reported as a **raw
weighted mean with no threshold**, over a **median of three samples**. Measured: oracle
`judged_raw = 1.0` exactly, no-op `0.0` exactly.

**Why no threshold.** `aggregation = "threshold"` computes the same weighted mean and then rounds it
to 1.0 or 0.0 against a bar. That inflates every partial submission: a sibling rollout earned a
judged mean of 0.8095 and the threshold paid it a full 1.0. The raw mean makes the reference's own
tidiness the binding constraint, which is why every criterion now passes on the oracle rather than
hiding under a bar.

**Why median-of-three.** A single sample is not a stable instrument. Across seven rounds on identical
reference bytes in a sibling bundle, individual criteria flipped verdict repeatedly. With a dozen
criteria even 95 percent per-criterion reliability compounds to roughly a coin flip on an all-pass
result, which is unusable once the mean is reported raw.

**Why every criterion is a positive check.** Each asks whether something is PRESENT — a named helper,
an exported name, a docstring, a path prefix. Criteria asking a NEGATIVE property over a large real
diff cannot hold: a judge told to find dead code or unrelated churn will find something regardless of
how exhaustively the rule forbids it. Every criterion is also **compound, with the compound clause in
the description**, because the judge answers the description: a universally quantified property
without it passes vacuously on an empty diff, which is exactly what held a sibling's no-op at 0.2647
until the clause was restored.

The channel is weighted rather than recorded-only because the deterministic channel provably cannot
see slop: the reference patch plus dead code, plus a stray `print`, plus a left-in `breakpoint()`
still scores 1.0 against the node sets, because every graded node still passes.

Composition happens inside the verifier and nowhere else, in the same `rewardkit /tests` invocation
as the deterministic criteria, so the value Harbor reads out of `reward.json` is the whole score.
