# release-evolution: evolve the result backends, the worker pipeline and the messaging surface

Evolve a pinned `celery` tree across the v5.5.3 → v5.6.0 boundary, 109 commits. 64 required nodes
over 17 test files and 20 behavioural groups, against 3144 nodes that must keep passing.

The gate is measured, not asserted: oracle `1.0`, no-op `0.0`, separation `1.0`.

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

An unreachable or unauthenticated judge makes Reward Kit **raise** rather than degrade, which
suppresses the entire `reward.json` including the deterministic channel that carries nine tenths of
the score. Changing the model name does not avoid it. `192.168.65.254` is the container-side alias
for the host gateway and sits inside the `192.168.65.0/24` range `[verifier].allowed_hosts` declares;
from the host itself the same shim is on `127.0.0.1:8781`.

## How this differs from its three networkx siblings

Chosen specifically to leave that family. Three bundles drawn from one repository share an idiom, and
a benchmark built only on that idiom measures familiarity with it rather than the capability named
here.

Structurally it is **simpler, and that is the point**. This project keeps its tests in a separate
top-level `t/` tree, so:

- `task.toml` declares only `/app/celery` as an artifact, so the solver's test bytes never reach the
  verifier. The no-test-edit red line is **structurally unreachable rather than enforced**.
- `tests/test.sh` replaces `t/` with one `cp -RT` instead of walking for in-package `tests/` dirs.
- No conftest policy is needed.

Both sibling mechanisms this replaces had produced grading defects: one nested an overlay and scored
a correct oracle at `0.0`, another counted a conftest edit *the release itself makes* as a red-line
violation and zeroed a rollout that had resolved 161 of 187 nodes.

One thing is **harder** here. Neither image may install celery as a distribution, because every
version on an index is the target revision or later — installing it would place the answer in
`site-packages`. That removes the `pytest11` entry point that registers this project's `celery`
marker, and `pyproject.toml` runs with `--strict-markers`. `tests/test.sh` therefore passes
`-p celery.contrib.pytest` to load the plugin **from the graded tree**. Without that flag
`t/unit/backends/test_base.py` dies at collection and takes 103 required nodes with it, producing a
score indistinguishable from a solver that did nothing.

## Why it resists a shortcut

**Setting names are unguessable, and getting one wrong is loud.** Eight objectives are new
configuration settings. Nothing in the repository implies `control_queue_durable` over
`control_durable_queue`, so they are disclosed in `task.toml`. They are read during queue
declaration, on paths hundreds of unrelated tests traverse: four of them are provably load-bearing,
because removing the file that defines them breaks **373 must-keep nodes** with `has no attribute` on
exactly those four names.

**Two private names gate an entire test module, and stubbing them earns nothing.**
`t/unit/backends/test_base.py` imports `_create_chord_error_with_cause` and
`_create_fake_task_request`, neither of which exists at base, so the module cannot be imported at the
no-op and all 120 of its nodes read as absent. A naive derivation would put **70.2 percent of the
deterministic channel behind two empty function definitions**. The graded sets were instead derived
against a probe tree that restores collection with deliberately non-functional stubs: nodes that pass
under it are excluded, nodes that still fail are required. Measured result: **0 of the 64 required
nodes pass under the stub probe**, and the largest group fell from 70.2 to 20.3 percent.

**Breadth, not depth.** Nineteen mostly independent objectives, no group above 20.3 percent, four
groups holding a single node. The score pays 70 percent on depth within a group and 30 percent only
for groups finished whole.

## Layout

| path | role |
| --- | --- |
| `task.toml` | artifact, provenance, 14 disclosed names, band inputs |
| `instruction.md` | the 19 objectives, restated positionally with no tag or PR number |
| `environment/` | agent image: base-revision bytes only, 7 contamination guards |
| `tests/Dockerfile` | verifier image: base tree + target `t/` + pinned Reward Kit |
| `tests/test.sh` | replaces `t/`, runs the suite, writes `final.diff` |
| `tests/test_output.py` | deterministic scoring over the 20 groups |
| `tests/sets.json` | 64 `required_to_pass`, 3144 `must_keep_passing`, 146 `excluded` |
| `tests/judge.toml` | 12 judged criteria; see the runner obligation above |
| `solution/fix.patch` | the reference, 22 files, minimal subject to no dangling references |
| `solution/alternates/` | three alternates, each verified at full reward |
| `solution/gate.json` | the measured gate halves, alternates and mutant sweep |
| `solution/grounding.yaml` | every figure above, with the method that produced it |

## Harness contract

The declared artifact is `/app/celery`. `tests/test.sh` copies the delivered tree into a
verifier-owned directory before touching anything, because Harbor materialises the artifact as root
while the verifier runs as uid 10002 — in-place restore is `EPERM` and `cp` without `-T` nests.

Three guards fail the grade closed rather than reporting a plausible wrong number:

- **nesting** — refuses if the test tree landed at `t/t`
- **exclusion** — verifies by set subtraction that the two cloud-backend modules contributed no node,
  because `--ignore` fails *silently* on a wrong path
- **node count** — the collected total must sit inside the measured `[3283, 3403]` range; the floor
  and ceiling differ because `test_base.py` does not collect at the no-op

## The judged channel

Twelve criteria at one tenth of the reward, reported as a **raw weighted mean with no threshold**,
over a **median of three samples**. Measured: oracle `judged_raw = 1.0` exactly, no-op `0.0` exactly.

**Why no threshold.** `aggregation = "threshold"` computes the same weighted mean and then rounds it
to 1.0 or 0.0 against a bar. That inflates every partial submission: the recorded rollout earned a
judged mean of `0.8095` and the threshold paid it a full `1.0`, lifting its reward from `0.5471` to
`0.5661` for work it had not done. The raw mean makes the reference's own tidiness the binding
constraint, which is why all twelve criteria now pass on the oracle rather than hiding under a bar.

**Why median-of-three.** A single sample is not a stable instrument. Across seven rounds on identical
reference bytes, individual criteria flipped verdict repeatedly — the scope criterion passed twice
then failed while citing files its own authoritative list names. With twelve criteria even 95 percent
per-criterion reliability compounds to roughly a coin flip on an all-pass result, which is unusable
once the mean is reported raw.

**Why every criterion is a positive check.** This is the finding that made `1.0` reachable. Each of
the twelve asks whether something is PRESENT — a named helper, a declared option, a path prefix, an
area count. Two earlier criteria asked instead for a NEGATIVE property over a 68KB diff: *no* dead
code, *nothing* out of scope. Both failed the reference repeatedly, citing the very items their own
forbiddance lists named, because a judge asked to find problems in a large real diff will find them.
They were replaced by a breadth count and a path-prefix test. Every criterion is also **compound**, so
an empty diff fails all twelve — hence the no-op's exact `0.0`.

Reaching `1.0` also took four **behaviour-neutral cleanups** to the release's own bytes, each
re-verified at `det = 1.0`: a group-chord docstring that claimed per-task error callbacks where the
code reads the group's `link_error` option, an all-caps `MEMORY LEAK FIX` tag on twelve comments, and
two stale shutdown comments promising to cancel "all unacked requests" where the method deliberately
excludes successful ones. A fifth attempt, moving `backends/asynchronous.py` off the root logger, was
**reverted** — it broke 82 module imports — so the reference keeps the release's logging as written.

There is no Q4. The siblings carried a "test tree untouched" criterion and it was **removed rather
than reworded**: `final.diff` cannot establish it, so the criterion asked for a verdict the evidence
cannot support.

**Judge token accounting reads zero, and that is the shim's doing, not a defect.** Reward Kit records
usage faithfully; the local shim returns `prompt_tokens`, `completion_tokens` and `total_tokens` all
zero, verified by calling it directly. The judge is genuinely running: its reasoning cites specific
celery code and varies between samples.
