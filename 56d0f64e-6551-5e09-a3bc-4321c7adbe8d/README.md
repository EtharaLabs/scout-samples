# release-evolution: evolve a graph library across a feature release

A solver receives a graph library pinned at one revision and a release-sized specification of seven
objectives in community structure and bipartite analysis. It must make the behaviour that
specification describes appear, without regressing the 7963 tests that already pass. It is given no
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

## Why it resists a shortcut

The required set is 187 nodes spread over 8 test files in 12 behavioural groups, with no file
carrying more than 25.7 percent. A solver cannot clear it by finding one trick: the objectives are
distinct pieces of work, and the scoring rewards finishing an objective over scattering repairs,
because `outcome = 0.70 * depth + 0.30 * breadth` pays breadth only for groups completed whole.

Three objectives are gated behind symbols that do not exist at the pinned revision, so their test
modules cannot even import until the solver creates them. One objective is harder than it reads:
the community-detection entry points already exist, but as dispatch stubs that raise
`NotImplementedError` and document that a backend is required. Reading the signature and leaving the
delegation in place satisfies nothing.

Partial correctness is visible but not free, and a regression is expensive: 40 regressions zero the
continuous measure outright, against a denominator of 80.

## Layout

| Path | What it is |
| --- | --- |
| `instruction.md` | the seven objectives, restated positionally, with no retrieval handle |
| `task.toml` | provenance, span, the bound interface, and the four network planes |
| `tests/Dockerfile` | the verifier image: base-revision tree plus the target-revision test overlay |
| `tests/test.sh` | verifier entry point; restores the overlay, runs the suite, writes `final.diff` |
| `tests/test_output.py` | deterministic scoring over the 12 groups |
| `tests/sets.json` | 187 `required_to_pass`, 7963 `must_keep_passing`, 704 `excluded` |
| `tests/group_map.json` | the 12 equally weighted groups |
| `tests/baseline_manifest.json` | every node's baseline outcome, measured in this image |
| `tests/judge.toml` | the judged rubric; see the runner obligation above |
| `solution/gate.json` | the measured gate halves and the verifier digest |

## Harness contract

The declared artifact is `/app/networkx`, the package tree the solver evolves. This library keeps
its tests **inside** the package, so the graded tree and the test tree are one tree. That forces a
control the sibling bundles do not need: `tests/test.sh` restores every `networkx/**/tests/` subtree
from the target revision before any test runs. That single act supplies the required tests, which do
not exist at the pinned revision, and overwrites any test the solver edited, so a test edit cannot
buy a grade. The solver's test bytes are still captured first, so the no-test-edit red line records
an attempt that could never have succeeded.

Grading happens in a verifier-owned copy, never in place under `/app`. Harbor re-materialises the
artifact root-owned while the verifier runs as uid 10002, so an in-place restore is `EPERM` and
`cp -R` onto an existing directory nests instead of replacing. The sibling conan bundle measured
that exact failure: its oracle scored 0.0 with 27 phantom regressions, indistinguishable from a
no-op. `test.sh` copies out, uses `cp -RT`, and refuses to grade if it detects nesting.

The suite runs under a 30-second per-test bound. This is not a convenience. One required node is the
regression test for infinite looping, and against the pinned revision the guard it asserts does not
exist, so the call never returns. Unbounded, the suite hung past thirty minutes; bounded, it
completes in forty-six seconds and that node records as a failure, which is the correct outcome.

A node-count guard refuses to grade when the collected total falls outside the measured range
`[9423, 9487]`. The total is submission-dependent, because three target test modules that cannot
import at the no-op begin collecting once the solver creates their symbols. A grader measuring the
wrong tree otherwise reports a plausible number instead of failing.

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
