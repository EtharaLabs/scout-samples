# release-evolution: evolve the expression core, the functions, the number theory and the printers

Evolve a pinned `sympy` tree across the 1.13.3 → 1.14.0 boundary, 1170 commits. 52 required nodes
over 31 test files and 31 behavioural groups, against 4946 nodes that must keep passing.

The gate is measured, not asserted: oracle `1.0`, no-op `0.0`, separation `1.0`, with every judged
criterion unanimous across three samples.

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

An unreachable judge makes Reward Kit **raise** rather than degrade, suppressing the entire
`reward.json` including the deterministic channel that carries nine tenths of the score.

**This is the most expensive bundle of the family to grade**, because its reference diff is 322KB:
about `$1.23` for the oracle half at three samples over twelve criteria, against `$0.05` for the
no-op, whose diff is empty.

## This is the best-distributed task in the family

```
            required   groups   max file share   single-node groups
sympy            52       31            9.6%                   16
celery           64       20           20.3%                    4
networkx ×3   95-187    10-42     13.7-29.6%                  0-1
```

No file and no group exceeds 9.6 percent. Sixteen of thirty-one groups hold a single test, so
sixteen individual tests carry about 3.2 percent each. There is no insight that unlocks a large
fraction; there are fourteen mostly independent pieces of work and partial credit accrues in small
increments. The recorded rollout bears this out: **12 of 52 resolved, with failures spread across 28
distinct modules** — the lowest deterministic score of the family and the most diffuse failure shape.

## Three scope decisions, each recorded because it removes genuine release work

1. **`printing/tests/test_mathml.py` is excluded entirely.** The release reworks that printer so
   heavily that its 55 nodes alone would be **47.4 percent** of the required set, making one
   objective worth half the score.
2. **Eight nodes are excluded as unreachable.** They need edits in `codegen`, `physics`, `tensor`
   and `polys`, outside the declared scope. Requiring them would make the deterministic channel
   demand work the judged scope criterion forbids — and an attempt to satisfy them by widening into
   `physics/quantum` **broke 134 must-keep nodes**, because that package's eighteen changed files are
   mutually dependent and a partial surface there is worse than none.
3. **`polys` was tried as a widening and rejected on measurement.** Adding it to dilute the
   single-node groups made concentration *worse*: `test_fflu.py` alone holds 83 of the resulting 190
   nodes at 43.7 percent, and the single-node fraction did not move.

## Why it resists a shortcut

**Five test modules cannot be imported at the pinned revision.** Each imports a name the release
introduces, so none of their nodes collect at the no-op. A solver that creates those five names will
see the suite's pass count jump — and earn **nothing**: the graded sets were derived against a probe
tree that defines all five as non-functional stubs, and every node passing under that probe is
excluded. Measured: **0 of 52 required nodes pass under the stub probe.**

**Runtime is a screen gate here, not a detail.** The full suite did not finish in sixty minutes, so
no scope containing all of it is gradable. Per-package timing chose the seven that run in five and a
half minutes and excluded `simplify`, `solvers` and `polys`.

## Layout

| path | role |
| --- | --- |
| `task.toml` | artifact, provenance, 7 disclosed names, band inputs |
| `instruction.md` | the 14 objectives, restated positionally with no tag or PR number |
| `environment/` | agent image: base-revision bytes only, 6 contamination guards |
| `tests/Dockerfile` | verifier image: base tree, target test overlay, shipped test bytes, pinned Reward Kit |
| `tests/test.sh` | restores all 65 `tests/` dirs, runs the seven packages, writes `final.diff` |
| `tests/test_output.py` | deterministic scoring over the 31 groups |
| `tests/sets.json` | 52 `required_to_pass`, 4946 `must_keep_passing`, 500 `excluded` |
| `tests/judge.toml` | 12 judged criteria; see the runner obligation above |
| `solution/fix.patch` | the reference, 59 files, minimal subject to no dangling references |
| `solution/alternates/` | three alternates, each verified at full reward |
| `solution/gate.json` | measured gate halves, alternates, mutant sweep and rollout |

## Harness contract

The declared artifact is `/app/sympy`. This library keeps its tests **inside** that package, so the
graded tree and the test tree are one tree, and three roots are baked into the verifier:
`/app` (base), `/opt/authoritative/overlay` (target tests), `/opt/shipped` (base test bytes for the
red-line comparison).

**There is no conftest carve-out, and that is a measured property of this span:** `sympy/conftest.py`
is byte-identical between the two revisions, so an edit to it is a plain violation. A sibling needed
a carve-out because its release edits conftest as part of the work, and counting that edit as a
violation zeroed a rollout that had resolved 161 of 187 nodes.

Three guards fail the grade closed rather than reporting a plausible wrong number: overlay nesting,
`--ignore` effectiveness checked by set subtraction, and a collected-node count that must sit inside
the measured `[5325, 5388]` range.

## The judged channel

Twelve criteria at one tenth, reported as a **raw weighted mean with no threshold**, over a **median
of three samples**. Measured: oracle `judged_raw = 1.0` exactly and unanimous, no-op `0.0` exactly.

Every criterion is a **positive** presence or count check, and every one is **compound with the
compound clause in the description**. Both properties were earned by measurement, and four defects
found while measuring this gate are recorded in `solution/gate.json` — all four the author's:

- the **node-count guard refused the oracle**, because the baked floor and ceiling were measured on a
  host run that ignored one module where `test.sh` ignores two, 110 nodes too high;
- the **deterministic channel scored 0.0 on a correct oracle**, because the transferred tree
  descended from the overlaid no-op and carried 138 target-revision *test* files, which the red line
  caught exactly as designed;
- an **`__all__` export criterion was vacuous**, because none of the modules this release touches
  defines `__all__` at all, and the author's own verification hid that behind a guard that skipped
  such modules — replaced by a breadth count;
- a **docstring criterion failed three times** citing class methods its rule excluded, until the
  exclusion was moved into the **description**, which is what the judge answers.
