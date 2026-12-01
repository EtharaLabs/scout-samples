"""Functions for detecting communities based on the Leiden Community Detection
algorithm.

The Leiden algorithm [1]_ optimizes a quality function (by default the
constant Potts model, optionally modularity) in three phases: local moving of
nodes, refinement of the partition, and aggregation of the network based on
the refined partition.

References
----------
.. [1] Traag, V.A., Waltman, L. & van Eck, N.J. From Louvain to Leiden: guaranteeing
   well-connected communities. Sci Rep 9, 5233 (2019). https://doi.org/10.1038/s41598-019-41695-z
"""

import math
from collections import defaultdict, deque

import networkx as nx
from networkx.algorithms.community.louvain import _build_working_graph, _gen_graph
from networkx.utils import not_implemented_for, py_random_state

__all__ = ["leiden_communities", "leiden_partitions"]

_METRICS = ("cpm", "modularity")
_NODE_WEIGHT = "node_weight"


@not_implemented_for("directed")
@py_random_state("seed")
@nx._dispatchable(edge_attrs="weight")
def leiden_communities(
    G,
    *,
    weight="weight",
    resolution=1.0,
    max_level=None,
    seed=None,
    metric="cpm",
    theta=0.01,
):
    r"""Find a best partition of `G` using Leiden Community Detection.

    Leiden Community Detection is an algorithm to extract the community
    structure of a network by optimizing a quality metric. It is an
    improvement upon the Louvain Community Detection algorithm. See
    :any:`louvain_communities`.

    Unlike the Louvain algorithm, it guarantees that communities are well
    connected in addition to being faster and uncovering better partitions. [1]_

    The algorithm works in 3 phases. On the first phase, it adds the nodes to a
    queue randomly and assigns every node to be in its own community. For each
    node it tries to find the maximum positive gain of the quality metric by
    moving the node to one of its neighbor communities (or to a new, empty
    community). If a node is moved from its community, it adds to the rear of
    the queue all neighbors of the node that do not belong to the node's new
    community and that are not in the queue.

    The first phase continues until the queue is empty.

    The second phase consists in refining the partition $P$ obtained from the
    first phase. It starts with a singleton partition $P_{refined}$. Then it
    merges nodes locally in $P_{refined}$ within each community of the
    partition $P$. Nodes are merged with a community in $P_{refined}$ only if
    both are sufficiently well connected to their community in $P$. The
    community a node joins is chosen at random, with probability proportional
    to $\exp(\Delta H / \theta)$ where $\Delta H \ge 0$ is the quality gain.
    After the refinement phase, communities in $P$ may have been split into
    multiple communities.

    The third phase consists of aggregating the network by building a new
    network whose nodes are the communities found in the second phase. The
    non-refined partition is used to create an initial partition for the
    aggregate network.

    The three phases are repeated until the metric stops improving or
    `max_level` levels have been computed.

    Parameters
    ----------
    G : NetworkX graph
        An undirected graph.
    weight : string or None, optional (default="weight")
        The name of an edge attribute that holds the numerical value
        used as a weight. If None then each edge has weight 1.
    resolution : float, optional (default=1.0)
        The resolution parameter $\gamma$ of the metric. Lower values favor
        larger communities, higher values smaller ones. For the constant
        Potts model it is a density threshold.
    max_level : int or None, optional (default=None)
        The maximum number of levels (steps of the algorithm) to compute.
        Must be a positive integer or None. If None, then there is no max
        level and the algorithm will run until converged.
    seed : integer, random_state, or None (default)
        Indicator of random number generation state.
        See :ref:`Randomness<randomness>`.
    metric : {"cpm", "modularity"}, optional (default="cpm")
        The quality function to optimize: the constant Potts model
        (:func:`~networkx.algorithms.community.quality.constant_potts_model`)
        or modularity (:func:`~networkx.algorithms.community.quality.modularity`).
    theta : float, optional (default=0.01)
        The randomness of the refinement phase. Must be positive. Smaller
        values make the refinement more greedy.

    Returns
    -------
    list
        A list of disjoint sets (partition of `G`). Each set represents one community.
        All communities together contain all the nodes in `G`.

    Raises
    ------
    ValueError
        If `max_level` is not a positive integer or None, if `metric` is
        unknown, or if `theta` is not positive.
    NetworkXNotImplemented
        If `G` is directed.

    Examples
    --------
    >>> G = nx.barbell_graph(5, 0)
    >>> communities = nx.community.leiden_communities(G, metric="modularity", seed=1)
    >>> sorted(map(sorted, communities))
    [[0, 1, 2, 3, 4], [5, 6, 7, 8, 9]]
    >>> communities = nx.community.leiden_communities(G, resolution=0.5, seed=1)
    >>> sorted(map(sorted, communities))
    [[0, 1, 2, 3, 4], [5, 6, 7, 8, 9]]

    Notes
    -----
    The order in which the nodes are considered can affect the final output. In the algorithm
    the ordering happens using a random shuffle.

    With the default constant Potts model and ``resolution=1``, no unweighted
    community is denser than the threshold, so every node stays in its own
    community. Use a smaller resolution, or ``metric="modularity"``.

    References
    ----------
    .. [1] Traag, V.A., Waltman, L. & van Eck, N.J. From Louvain to Leiden: guaranteeing
       well-connected communities. Sci Rep 9, 5233 (2019). https://doi.org/10.1038/s41598-019-41695-z

    See Also
    --------
    leiden_partitions
    :any:`louvain_communities`
    :any:`constant_potts_model`
    """
    final_partition = None
    for partition in leiden_partitions(
        G,
        weight=weight,
        resolution=resolution,
        max_level=max_level,
        seed=seed,
        metric=metric,
        theta=theta,
    ):
        final_partition = partition
    return final_partition


@not_implemented_for("directed")
@py_random_state("seed")
@nx._dispatchable(edge_attrs="weight")
def leiden_partitions(
    G,
    *,
    weight="weight",
    resolution=1.0,
    max_level=None,
    seed=None,
    metric="cpm",
    theta=0.01,
):
    """Yield partitions for each level of Leiden Community Detection.

    Leiden Community Detection is an algorithm to extract the community
    structure of a network by optimizing a quality metric.

    The partitions across levels (steps of the algorithm) form a dendrogram
    of communities. Each yielded partition improves the metric over the
    previous one.

    Each level is generated by executing the three phases of the Leiden Community
    Detection algorithm. See :any:`leiden_communities`.

    Parameters
    ----------
    G : NetworkX graph
        An undirected graph.
    weight : string or None, optional (default="weight")
        The name of an edge attribute that holds the numerical value
        used as a weight. If None then each edge has weight 1.
    resolution : float, optional (default=1.0)
        The resolution parameter of the metric.
    max_level : int or None, optional (default=None)
        The maximum number of levels (partitions) to yield.
        Must be a positive integer or None. If None, the algorithm runs
        until converged.
    seed : integer, random_state, or None (default)
        Indicator of random number generation state.
        See :ref:`Randomness<randomness>`.
    metric : {"cpm", "modularity"}, optional (default="cpm")
        The quality function to optimize.
    theta : float, optional (default=0.01)
        The randomness of the refinement phase. Must be positive.

    Yields
    ------
    list
        A list of disjoint sets (partition of `G`). Each set represents one community.
        All communities together contain all the nodes in `G`. The yielded partitions
        increase the metric with each iteration.

    Raises
    ------
    ValueError
        If `max_level` is not a positive integer or None, if `metric` is
        unknown, or if `theta` is not positive.
    NetworkXNotImplemented
        If `G` is directed.

    Examples
    --------
    >>> G = nx.barbell_graph(5, 0)
    >>> for partition in nx.community.leiden_partitions(G, metric="modularity", seed=1):
    ...     print(sorted(map(sorted, partition)))
    [[0, 1, 2, 3, 4], [5, 6, 7, 8, 9]]

    References
    ----------
    .. [1] Traag, V.A., Waltman, L. & van Eck, N.J. From Louvain to Leiden: guaranteeing
       well-connected communities. Sci Rep 9, 5233 (2019). https://doi.org/10.1038/s41598-019-41695-z

    See Also
    --------
    leiden_communities
    :any:`louvain_partitions`
    """
    # Validate eagerly-ish: generator body runs on first next().
    if max_level is not None and max_level <= 0:
        raise ValueError("max_level argument must be a positive integer or None")
    if metric not in _METRICS:
        raise ValueError(f"metric must be one of {_METRICS}, got {metric!r}")
    if theta <= 0:
        raise ValueError("theta must be positive")
    return _leiden_generator(G, weight, resolution, max_level, seed, metric, theta)


def _leiden_generator(G, weight, resolution, max_level, seed, metric, theta):
    graph = _build_working_graph(G, weight)
    nx.set_node_attributes(graph, 1, _NODE_WEIGHT)

    if graph.number_of_edges() == 0:
        yield [{u} for u in G]
        return

    # total edge weight of the original graph (modularity normalization)
    m = graph.size(weight="weight")
    if metric == "modularity" and m == 0:
        # e.g. all weights zero: nothing can be improved
        yield [{u} for u in G]
        return
    # gains at or below this are considered floating point noise
    eps = 1e-12 * max(1.0, abs(m))

    partition = [[u] for u in graph]
    level = 0
    while True:
        data = _LevelData(graph, metric, resolution, m)
        partition, moved = _move_nodes_fast(data, partition, seed, eps)
        if level == 0 or moved:
            # only yield when the metric improved (or for the first level)
            level += 1
            yield [
                set().union(*(graph.nodes[v].get("nodes", {v}) for v in comm))
                for comm in partition
            ]
            if max_level is not None and level >= max_level:
                return
        if len(partition) == graph.number_of_nodes():
            # every community is a single node of the current graph: converged
            return
        refined = _refine_partition(data, partition, seed, theta, eps)
        if len(refined) == graph.number_of_nodes():
            # aggregation would not shrink the graph; no further progress possible
            return
        ref_index = {}
        for i, comm in enumerate(refined):
            for v in comm:
                ref_index[v] = i
        graph = _gen_graph(graph, refined, node_weight=_NODE_WEIGHT)
        partition = [list(dict.fromkeys(ref_index[v] for v in comm)) for comm in partition]


class _LevelData:
    """Adjacency and size information for one level of the Leiden algorithm.

    The gain of adding a node `v` to a community `D` (not containing `v`) is
    ``w(v, D) - factor * size[v] * size(D)`` where for the constant Potts
    model ``size`` is the node weight and ``factor`` the resolution, and for
    modularity ``size`` is the weighted degree and ``factor`` is
    ``resolution / (2m)`` (gains are then in units of edge weight, i.e.
    modularity gain times `m`). The refinement randomness `theta` applies to
    gains in these units.
    """

    def __init__(self, graph, metric, resolution, m):
        self.nodes = list(graph)
        self.nbrs = {
            u: {v: d["weight"] for v, d in graph._adj[u].items() if v != u}
            for u in graph
        }
        if metric == "cpm":
            self.size = {u: graph.nodes[u].get(_NODE_WEIGHT, 1) for u in graph}
            self.factor = resolution
        else:
            self.size = dict(graph.degree(weight="weight"))
            self.factor = resolution / (2 * m)


def _move_nodes_fast(data, partition, seed, eps):
    """Fast local moving phase. Returns the new partition and whether any
    node was moved."""
    nbrs, size, factor = data.nbrs, data.size, data.factor
    node2com = {}
    com_size = {}
    com_count = {}
    for i, comm in enumerate(partition):
        for v in comm:
            node2com[v] = i
        com_size[i] = sum(size[v] for v in comm)
        com_count[i] = len(comm)
    next_com = len(partition)

    order = list(data.nodes)
    seed.shuffle(order)
    queue = deque(order)
    in_queue = set(order)
    moved = False
    while queue:
        v = queue.popleft()
        in_queue.discard(v)
        c = node2com[v]
        s_v = size[v]
        w2c = defaultdict(float)
        for u, wt in nbrs[v].items():
            w2c[node2com[u]] += wt
        com_size[c] -= s_v
        com_count[c] -= 1
        remove = w2c.get(c, 0) - factor * s_v * com_size[c]
        best_com = c
        best_gain = 0
        for d, wt in w2c.items():
            if d == c:
                continue
            gain = wt - factor * s_v * com_size[d] - remove
            if gain > best_gain + eps:
                best_gain = gain
                best_com = d
        # moving to a new, empty community
        if com_count[c] > 0 and -remove > best_gain + eps:
            best_gain = -remove
            best_com = next_com
            next_com += 1
            com_size[best_com] = 0
            com_count[best_com] = 0
        com_size[best_com] += s_v
        com_count[best_com] += 1
        if best_com != c:
            moved = True
            node2com[v] = best_com
            for u in nbrs[v]:
                if node2com[u] != best_com and u not in in_queue:
                    queue.append(u)
                    in_queue.add(u)

    groups = {}
    for v in data.nodes:
        groups.setdefault(node2com[v], []).append(v)
    return list(groups.values()), moved


def _refine_partition(data, partition, seed, theta, eps):
    """Refinement phase: merge nodes within each community of `partition`
    starting from singletons. Returns the refined partition (list of lists)."""
    nbrs, size, factor = data.nbrs, data.size, data.factor
    refined = []
    for comm in partition:
        S = set(comm)
        S_size = sum(size[v] for v in comm)
        ref_of = {v: v for v in comm}
        ref_size = {v: size[v] for v in comm}
        ref_count = {v: 1 for v in comm}
        ext = {}  # edge weight from each node to the rest of S
        for v in comm:
            ext[v] = sum(wt for u, wt in nbrs[v].items() if u in S)
        ref_ext = dict(ext)

        well_connected = [
            v for v in comm if ext[v] >= factor * size[v] * (S_size - size[v]) - eps
        ]
        seed.shuffle(well_connected)
        for v in well_connected:
            r_v = ref_of[v]
            if ref_count[r_v] != 1:
                continue
            s_v = size[v]
            w2c = defaultdict(float)
            for u, wt in nbrs[v].items():
                if u in S:
                    w2c[ref_of[u]] += wt
            candidates = [r_v]
            gains = [0.0]
            for d, wt in w2c.items():
                if d == r_v:
                    continue
                # only well connected refined communities are eligible
                if ref_ext[d] < factor * ref_size[d] * (S_size - ref_size[d]) - eps:
                    continue
                gain = wt - factor * s_v * ref_size[d]
                if gain >= -eps:
                    candidates.append(d)
                    gains.append(max(gain, 0.0))
            if len(candidates) == 1:
                continue
            top = max(gains)
            probs = [math.exp((g - top) / theta) for g in gains]
            x = seed.random() * sum(probs)
            chosen = candidates[-1]
            for d, p in zip(candidates, probs):
                x -= p
                if x < 0:
                    chosen = d
                    break
            if chosen == r_v:
                continue
            # move v into community `chosen`
            w_vd = w2c[chosen]
            ref_ext[chosen] = ref_ext[chosen] + ext[v] - 2 * w_vd
            ref_size[chosen] += s_v
            ref_count[chosen] += 1
            ref_count[r_v] = 0
            ref_size[r_v] = 0
            ref_of[v] = chosen

        groups = {}
        for v in comm:
            groups.setdefault(ref_of[v], []).append(v)
        refined.extend(groups.values())
    return refined
