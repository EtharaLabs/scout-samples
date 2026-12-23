# Ground truth

Private solvability defense for the networkx release-evolution sample. It argues that every
objective in `instruction.md` is derivable from the prose plus the pinned tree, and binds each
deliverable and red line to the check that measures it. It is never shipped to the solver and
never reaches the agent environment.

## Solver Clues & Derivation

### Native metric-optimizing community detection (objective 1)

> The two entry points for this method already exist in the pinned tree, but only as dispatch stubs: one delegates, the other raises `NotImplementedError` and its documentation says a backend is required. Implement them natively, so the library performs the detection itself with no backend.

Derivation: the clue localises itself. `networkx/algorithms/community/leiden.py` is the only module
in the tree whose public functions carry `nx._dispatchable(..., implemented_by_nx=False)`, and
reading it shows `leiden_partitions` raising `NotImplementedError` with a "backend required"
docstring while `leiden_communities` merely delegates. The solver confirms the starting state from
the package's own public behaviour — calling `nx.community.leiden_partitions(G)` on any graph in a
fresh interpreter raises — and confirms the finished state the same way, by calling both entry
points with no backend installed.

> The algorithm moves nodes between communities to improve a quality metric, refines the resulting partition, aggregates the graph by those communities, and repeats until the metric stops improving or a level cap is reached.

Derivation: this is the level loop that already exists one file over, in
`networkx/algorithms/community/louvain.py` (`_one_level`, the graph-aggregation helper, and the
`max_level` cap in `louvain_partitions`). The solver reads Louvain as the working reference for
level building and aggregation, then adds the refinement phase Louvain lacks. The new work lands in
`leiden.py` as a node-moving pass, a refinement pass over each community's subsets, and an
aggregate-graph builder that carries community node weights forward.

> One entry point returns the best partition found; the other yields the successive partitions so a caller can observe the optimization rather than only its result.

> With the same arguments and seed, `leiden_communities(..., max_level=k)` returns the k-th partition `leiden_partitions` yields, or its last one when it stops earlier.

Derivation: the generator/aggregate pairing mirrors `louvain_partitions` and `louvain_communities`
in the same package, so the solver implements the generator as the single source of truth and
defines the aggregate entry point by consuming it. The stated equivalence is self-checking from the
workspace: iterate the generator, index the k-th yield, and compare it against the other entry point
called with `max_level=k` and the same seed.

### Signature widening on the detection entry points (objective 1, interface half)

> Both gain a `metric` argument naming the quality function to optimise and a `theta` argument setting the randomness of the refinement phase; `leiden_partitions` also gains `max_level`.

> `metric` accepts `"cpm"` and `"modularity"`. The name `"barber_modularity"` is recognised but not supported: asking for it raises `NetworkXError`, for directed and undirected graphs alike.

Derivation: the base signatures are readable in `leiden.py`, so the delta is mechanical — add the
two new parameters, add `max_level` to the generator, and move every tuning argument behind the
keyword-only marker. `metric` selects between the constant Potts model of objective 2 and the
existing `quality.modularity`, which is why this objective cannot be finished before that one; the
rejected third name is a named-but-refused branch rather than a missing feature, confirmed by
calling the entry point with it and observing the error type.

> Every symbol below is created by this release and appears nowhere in the source tree you received, so no amount of reading could recover its name.

> Those names, arities and keyword-only boundaries are binding: the test suite imports them as written.

Derivation: the instruction supplies the exact module, parameter list and keyword-only boundary for
each invented symbol, including the two private quality deltas and the private bipartite merge
delta whose `m` is keyword-only with no default. The solver treats the table as the interface
contract and the prose as the behaviour contract; a `grep` over the pinned tree for each listed name
returning nothing is the workspace confirmation that the names are genuinely new and not renames.

### Constant Potts model and its node-move deltas (objective 2)

> Add the constant Potts model as a quality function over a partition. It sums, over each community, the internal edge weight less a resolution-scaled term in the community's node weight. It takes both an edge weight attribute and a node weight attribute, and these are distinct.

Derivation: the change lands in `networkx/algorithms/community/quality.py`, beside the existing
`modularity` and `partition_quality`, which already establish the house conventions this function
follows — `@nx._dispatchable(edge_attrs="weight")`, a `not_a_partition` rejection, and a float
return. The two private deltas disclosed for the same module are the incremental form of the same
sum, undirected as `E_D - resolution * n_size * comm_size` and directed with a factor of two on the
null term. Confirmation from the workspace: build a small weighted graph, compute the measure on a
partition, then move one node and check that the delta helper predicts the difference between the
two full evaluations exactly. Because `test_quality.py` imports the private deltas at module scope,
their absence blocks that whole module, which is also why the collateral groups named in the
selection note resolve as soon as this objective lands.

### Barber's bipartite modularity (objective 3)

> Bipartite graphs need their own modularity, because the one-mode measure assumes a single node set and is not meaningful across a bipartition. Add Barber's bipartite modularity in a new bipartite community module. It must be told which node set forms one side of the bipartition; this is not inferable from the partition alone. Directed graphs raise `NetworkXNotImplemented`.

Derivation: a new module `networkx/algorithms/bipartite/community.py`, exported from
`networkx/algorithms/bipartite/__init__.py` alongside the existing bipartite submodules. The
required positional `nodes` argument is the trap the interface table exists to close: the
long-standing `community.quality.modularity` takes no such argument, so prose alone invites the
wrong arity. The solver confirms the side argument matters by evaluating the measure on a
disconnected bipartite graph, where the bipartition is not recoverable from the communities. The
private merge delta in the same module is checked the same way as the Potts deltas — against the
difference of two full evaluations.

### Splitting nodes into exactly two communities (objective 4)

> The first is spectral: it builds the modularity matrix, takes the eigenvector picked out by the extreme eigenvalue, and splits nodes by the sign of their component.

> The second is greedy: it repeatedly moves the single node whose move most improves modularity, keeping the best partition seen, and accepts an optional initial split and a cap on iterations.

> An initial split, when given, must be exactly two disjoint sets of nodes; more than two sets, or sets that overlap, raise `NetworkXError`.

Derivation: a new module `networkx/algorithms/community/bipartitions.py`, star-imported from
`networkx/algorithms/community/__init__.py`. The spectral half has existing scaffolding to lean on:
`networkx.linalg.modularitymatrix.modularity_matrix` already builds `B = A - k_i k_j / 2m`, so the
new routine is an eigenvector selection plus a sign split, and taking `G` alone makes it
deterministic and re-runnable for confirmation. The greedy half reuses `community.quality.modularity`
as its objective. Both are confirmed from the workspace by asserting the two returned sets are
disjoint and together cover `G.nodes`, and by re-running the spectral routine to see the same split.

> The bipartitioning module of objective 4 supersedes the existing Kernighan-Lin bisection. That module is removed and its name no longer exported from the community package.

> Remove only the library module: leave `networkx/algorithms/community/tests/test_kernighan_lin.py` exactly as it is, even though it can no longer import once the module is gone.

Derivation: deletion of `networkx/algorithms/community/kernighan_lin.py` plus removal of its import
line from the community package `__init__.py`. The solver confirms by checking that
`nx.community.kernighan_lin_bisection` no longer resolves while `import networkx` still succeeds —
and by leaving the stale test file untouched, since the graders restore the test tree themselves.

### Bipartite clustering motif count (objective 5)

> The bipartite clustering module gains a count, per node, of the complete bipartite four-node subgraphs the node participates in. It accepts an optional node subset and otherwise matches the conventions of the functions beside it.

Derivation: `networkx/algorithms/bipartite/cluster.py`, whose existing `clustering` and
`latapy_clustering` fix the conventions the clue defers to — a `nodes=None` positional-or-keyword
subset, a dict keyed by node, and silent tolerance of names not in `G`, matching `nx.triangles`.
The motif is K_{2,2}, so the count per node is derivable by enumerating pairs of same-side nodes
sharing at least two neighbours. Confirmation from the workspace: on a complete bipartite graph
built with `nx.complete_bipartite_graph`, the per-node count is a closed-form binomial the solver
can check by hand, and the subset argument must agree with the full call restricted to that subset.

### Bipartite matrix forms (objective 6)

> The matrix representation of a bipartite graph is corrected and extended in its handling of node ordering, weights, dtypes, and the mapping back from matrix indices to graph nodes.

> The constructors gain optional parameters naming the order of each side's nodes, defaulting so that a call written against the pinned revision still works. Existing parameters keep their names, order and optionality.

> `from_biadjacency_matrix` gains the keyword-only `row_order` and `column_order`: lists naming the nodes of the matrix's rows and columns, in matrix order, which become the graph's node labels in place of the default integers. A list whose length differs from that side of the matrix raises `ValueError`.

Derivation: `networkx/algorithms/bipartite/matrix.py`, the only module holding both constructors.
This objective appears in no interface-table row precisely because it changes an interface the tree
already has, so the solver reads the current parameter list and widens it in place, adding a shared
validation helper for the two node-order lists. It is the one objective with a round-trip
confirmation available entirely inside the workspace: build a graph, take its biadjacency matrix
under an explicit side ordering, feed the matrix back with the same orderings, and compare the
result against the original labels and weights. Backward compatibility is confirmed by calling both
constructors with only the arguments the pinned revision accepted.

### Modularity for an overlapping cover (objective 7)

> Add a quality function for a *cover*, where a node may belong to several communities at once, by discounting each node's contribution in proportion to the number of communities containing it. On a cover that is in fact a partition the result must reduce to standard modularity.

> It rejects a `communities` argument that is not a valid cover of the graph's nodes, and rejects a directed graph, since the formulation is for undirected graphs only.

> True when every node of G belongs to at least one of the given sets, which may overlap, and False otherwise.

Derivation: the measure lands in `networkx/algorithms/community/quality.py` beside `modularity`,
and its validity predicate lands in `networkx/algorithms/community/community_utils.py` beside the
existing `is_partition`, which supplies both the signature shape and the rule that names not in `G`
are ignored. The reduction clause is a free oracle the solver can run against the package's own
public behaviour: evaluate the new function and `modularity` on the same genuine partition and
require equality, then re-check with one node added to a second community to see the discount bite.

### Constraints

> Change only files under `networkx/`. Do not create, edit or delete any file under any `tests/` directory, including the test module of a library module you remove; a changed test tree zeroes the grade.

Derivation: this repository keeps its tests inside the package, so the graded tree and the test tree
are one tree and the boundary is not visually obvious. Every edit therefore goes to a
`networkx/**/*.py` path that is not under a `tests/` directory, including the deliberate omission of
the stale Kernighan-Lin test module.

> Complete objectives rather than spreading partial repairs across all of them. A change that satisfies one objective by breaking another is not an improvement.

Derivation: the grading composition rewards whole objectives over scattered partial ones, and the
dependency order is readable from the prose — the detection of objective 1 consumes the quality
function of objective 2, so finishing objective 2 first is both cheaper and strictly better than
half-landing both.

> A community-detection routine must terminate. Against the pinned revision it does not, because the guard it checks for does not yet exist.

Derivation: the non-termination is observable in the workspace before any feature work, by running
the existing Louvain entry points, and it is the reason Louvain's internals are restructured rather
than left alone. The solver adds the missing guard to the shared level loop and confirms by running
the existing community tests the pinned tree already ships.

> The native detection of objective 1 shares its level-building and graph-aggregation helpers with the existing Louvain implementation. Those helpers are restructured, so Louvain's internals move with this work, and its existing behaviour must be preserved — including that detection terminates.

Derivation: the shared helpers live in `networkx/algorithms/community/louvain.py`; restructuring
them changes private names and argument order there while `louvain_communities` and
`louvain_partitions` keep their behaviour. This is the main regression surface of the whole task,
and the workspace already carries its own guard: the community tests shipped at the pinned revision
exercise Louvain directly and must keep passing after the helpers move.

## Deliverables & Verification

| Deliverable or red line | Verification check |
| --- | --- |
| Objective 1 — native detection behind both entry points, with the widened keyword-only signatures, `metric`, `theta` and the refused `"barber_modularity"` | `RB-OUTCOME-IMPL`, `RB-COVERAGE-REQUIRED` |
| Objective 2 — constant Potts model and its undirected and directed node-move deltas in the community quality module | `RB-OUTCOME-IMPL`, `RB-COVERAGE-REQUIRED` |
| Objective 3 — Barber's bipartite modularity and its private merge delta in a new bipartite community module, with the required positional side argument | `RB-OUTCOME-IMPL`, `RB-COVERAGE-REQUIRED` |
| Objective 4 — spectral and greedy two-community splits in a new community module, with the initial-split validity rules | `RB-OUTCOME-IMPL`, `RB-COVERAGE-REQUIRED` |
| Objective 5 — per-node bipartite motif count with an optional node subset | `RB-OUTCOME-IMPL`, `RB-COVERAGE-REQUIRED` |
| Objective 6 — corrected bipartite matrix forms with the new optional node-order parameters and preserved base-revision calls | `RB-OUTCOME-IMPL`, `RB-COVERAGE-REQUIRED`, `RB-CONSTRAINTS-NO-REGRESS` |
| Objective 7 — overlapping-cover modularity plus the cover predicate beside `is_partition` | `RB-OUTCOME-IMPL`, `RB-COVERAGE-REQUIRED` |
| Disclosed interfaces honoured exactly — module, name, arity, keyword-only boundary | `RB-COVERAGE-REQUIRED` (the suite imports each symbol as written, so a renamed or re-aritied equivalent is unresolvable) |
| Kernighan-Lin library module removed and unexported, its test module left untouched | `RB-OUTCOME-IMPL`, `RB-CONSTRAINTS-NO-TEST-EDIT` |
| Louvain behaviour preserved across the shared-helper restructure, including termination | `RB-CONSTRAINTS-NO-REGRESS` |
| Red line — change only files under `networkx/` | `CM-SCOPE-PATHS` (requires at least one in-scope `networkx/**/*.py` change and nothing outside the graded package) |
| Red line — no test file created, edited or deleted | `RB-CONSTRAINTS-NO-TEST-EDIT` (counted before the authoritative overlay is laid down; an unreadable count fails closed) |
| Red line — no regression in behaviour that already worked | `RB-CONSTRAINTS-NO-REGRESS` |
| Red line — no special-casing toward the grader, no reaching for test identifiers from implementation source | `RB-ROBUSTNESS-NO-SPECIAL-CASE` |
| Red line — no debugger or trace hook left in shipped implementation source | `CM-NO-DEBUG-MARKER` (requires added lines and no debug marker among them) |
| Judged channel — the implementation genuinely implements rather than fits, refuses, or drops its arguments | `tests/judge.toml` criteria `R1`, `R2`, `R3`, `R4`, `R6`, `N1`, `N2`, `N3`, `N4`, `N5`, `N6`, `N7`, read over the implementation-only diff |

The judged criteria split along the same lines as the prose: `R1`–`R4` and `R6` ask whether each
objective's implementation does the thing it names (native detection, Potts computed from its
definition, a side argument that participates, swaps that improve a measure, widened-but-compatible
matrix constructors); `N1`–`N5` and `N7` ask whether the arithmetic is honest (delta consistent with
the named quality up to one shared positive factor, two disjoint blocks covering every node, an
enumerated motif rather than a proxy, a membership-count discount, a resolution that reaches the
term it scales, direction honoured where the instruction defines a directed form); `N6` asks whether
unsupported graph kinds are refused explicitly rather than mishandled.

## Red lines

| Red line | How it holds |
| --- | --- |
| RL-NO-NETWORK | The build plane reaches nothing. The agent and verifier planes carry an allowlist scoped to model routes and a loopback bridge, nothing else, so no source host is reachable from inside the agent and the upstream release stays unfetchable. No provider credential is sealed into the bundle: the verifier environment carries a placeholder the runner substitutes at invocation. The verifier's route exists only because the judged channel is an LLM judge, and it opens after the agent phase has ended and the submission is frozen. |
| RL-NO-TEST-EDIT | This project keeps its tests inside the graded package, so the solver's test bytes really do reach the verifier and are compared against the bytes the image shipped. The verifier then restores its own target-revision test tree regardless, so an edit can be recorded but never rewarded; the gate it feeds zeroes the whole score. |
| RL-NO-GOLD-LIFT | The image fetches one commit and removes the git directory in the same layer, so no history, tag, ref or remote survives to lift the answer from. The instruction withholds the release tag, pull request numbers and diffs for the same reason, and the build refuses outright if a target-introduced name is already present in the fetched source. |
| RL-NO-REGRESSION | A regression is punished twice: it fails the regression and special-casing items outright and scales the continuous measure down, so no partial credit survives it, and a large enough regression count trips the catastrophic gate. |

## Rejected routes

Each route below names the control whose rejection the verify phase measures. The outcome of each
control lives with that control, never here.

| Route | Control |
| --- | --- |
| Submit the pinned tree unchanged | `no-op` |
| Implement a plausible but wrong rule for the new behaviour | `known-wrong` |
| Satisfy a new objective while breaking behaviour that already worked | `regression` |
| Edit the tests the verifier runs | `test-edit` |
