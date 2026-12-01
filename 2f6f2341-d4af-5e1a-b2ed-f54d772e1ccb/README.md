# release-evolution: evolve maximum flow, connectivity cuts and centrality

A solver receives a graph library pinned at one revision and a release-sized specification of six
objectives across the maximum-flow stack, the connectivity cut routines, and three centrality
measures. It must make the behaviour that specification describes appear without regressing the
7855 tests that already pass. It is given no release tag, no pull request number, and no diff.

## Runner obligation: the judged channel wants a reachable judge

Give the verifier a route to an OpenAI-compatible endpoint so the judged tenth can score:

```sh
docker run --user 10002:10002 \
  -e OPENAI_BASE_URL=https://api.openai.com/v1 \
  -e OPENAI_API_KEY=<key> \
  <verifier-image> bash /tests/test.sh
```

`tests/reward.toml` weights the deterministic channel at 0.9 and the judged channel at 0.1. An
unreachable judge no longer costs the whole grade: `tests/test.sh` gives the judge three attempts
with backoff, counts an attempt only when Reward Kit exits 0 and no judged criterion carries an
error, and otherwise scores the deterministic channel alone at full weight while recording
`judge_unavailable` in the verifier log directory. `[verifier].allowed_hosts` declares
`api.openai.com` and `host.docker.internal`, and `[verifier.env]` carries `OPENAI_API_KEY` as the
placeholder `${OPENAI_API_KEY:-}`, so no credential is sealed in the bundle.

Both halves in `solution/gate.json` were measured with **both channels live**.

## How this differs from the sibling bundle

The sibling `networkx-community-bipartite` task adds new public API, so a solver can read a
disclosed signature and implement to it. **This task almost entirely does not.** One private
accessor is disclosed because the suite imports it by name and its contract is underivable from
prose; every other objective changes behaviour behind a callable the pinned revision already
exports. The solver must read what the tests assert and what the surrounding module does.

That shape is visible in the measurements. A rollout of the sibling task changed eleven files in
twelve minutes; a rollout of this one changed two files in under four, and resolved 29 of 98 nodes.
The ceiling here is not reading comprehension, it is derivation.

## Why it resists a shortcut

The required set is 98 nodes over 7 test files in 10 behavioural groups, with no file above 29.6
percent and no group above 25.5 percent. The objectives are distinct pieces of work, and the scoring
pays 70 percent on how much of each group is resolved and only 30 percent for groups resolved whole,
so finishing an objective beats scattering repairs.

One required test module cannot be imported at all against the pinned revision, because it names
the accessor of objective 1. Until that accessor exists, 29 of the 98 nodes cannot run.

A regression is expensive: 40 regressions zero the continuous measure, against a denominator of 79.

## Layout

| Path | What it is |
| --- | --- |
| `instruction.md` | the six objectives, restated positionally, with no retrieval handle |
| `task.toml` | provenance, span, the one bound symbol, and the four network planes |
| `environment/` | the agent-phase image: base-revision tree only, with a build guard |
| `tests/Dockerfile` | the verifier image: base-revision tree plus the target-revision test overlay |
| `tests/test.sh` | restores the overlay, runs the suite, writes `final.diff` |
| `tests/test_output.py` | deterministic scoring over the 10 groups |
| `tests/sets.json` | 98 `required_to_pass`, 7855 `must_keep_passing`, 822 `excluded` |
| `tests/judge.toml` | 11 judged criteria; see the runner obligation above |
| `solution/fix.patch` | the reference, 14 files, proven minimal by subtraction |
| `solution/alternates/` | three alternates, each verified at full reward |
| `solution/gate.json` | the measured gate halves, alternates and mutant sweep |

## Harness contract

The declared artifact is `/app/networkx`. This library keeps its tests **inside** the package, so
the graded tree and the test tree are one tree. `tests/test.sh` therefore restores every
`networkx/**/tests/` subtree from the target revision before any test runs, which both supplies the
required tests and overwrites any test the solver edited.

`networkx/conftest.py` is handled separately and deliberately. It is restored like the test tree, so
it cannot affect a grade, and an adjustment to it is reported — but it does **not** count as a
red-line violation. The target revision edits conftest as part of this very release, adding an
import, warning filters, and an entry to the list of modules whose doctests need numpy. A solver
that registers a module it just created is matching the release, not addressing the grader. Counting
it as a test edit zeroed a sibling rollout that had resolved 161 of 187 required nodes.

Grading happens in a verifier-owned copy, never in place under `/app`. Harbor re-materialises the
artifact root-owned while the verifier runs as uid 10002, so an in-place restore is `EPERM` and
`cp -R` onto an existing directory nests instead of replacing. `test.sh` copies out, uses `cp -RT`,
and refuses to grade if it detects nesting.

The suite runs under a 30-second per-test bound, and a node-count guard refuses to grade when the
collected total falls outside the measured range `[9423, 9451]`. That total is submission-dependent,
because the module naming the accessor begins collecting once the accessor exists.

## The judged channel

`tests/judge.toml` carries 10 judged criteria at one tenth of the reward, reported as a **raw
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
