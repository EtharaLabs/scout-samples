"""Functions for detecting communities based on the Leiden Community Detection
algorithm."""

import itertools
import math
from collections import defaultdict, deque

import networkx as nx
from networkx.algorithms.community.louvain import _convert_multigraph, _gen_graph
from networkx.utils import py_random_state

__all__ = ["leiden_communities", "leiden_partitions"]

# Quality metrics which can be optimized by the Leiden algorithm
_SUPPORTED_METRICS = ("cpm", "modularity")
# Quality metrics which are known but cannot be optimized by this implementation
_UNSUPPORTED_METRICS = ("barber_modularity",)

# Tolerance used when comparing quality gains. It guards against moving nodes
# back and forth forever due to floating point round-off.
_TOL = 1e-9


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
    r"""Find a best partition of `G` using Leiden Community Detection

    Leiden Community Detection is an algorithm to extract the community structure
    of a network based on the optimization of a quality metric. It is an improvement
    upon the Louvain Community Detection algorithm. See :any:`louvain_communities`.

    Unlike the Louvain algorithm, it guarantees that communities are well connected in
    addition to being faster and uncovering better partitions. [1]_

    The algorithm works in 3 phases. On the first phase, it adds the nodes to a queue
    randomly and assigns every node to be in its own community. For each node it tries
    to find the maximum positive quality gain by moving each node to all of its neighbor
    communities. If a node is moved from its community, it adds to the rear of the queue
    all neighbors of the node that do not belong to the node's new community and that
    are not in the queue.

    The first phase continues until the queue is empty.

    The second phase consists in refining the partition $P$ obtained from the first phase.
    It starts with a singleton partition $P_{refined}$. Then it merges nodes locally in
    $P_{refined}$ within each community of the partition $P$. Nodes are merged with a
    community in $P_{refined}$ only if both are sufficiently well connected to their
    community in $P$. The community a node is merged with is selected randomly, with
    probability proportional to $\exp(\Delta H / \theta)$, where $\Delta H$ is the gain
    in quality and $\theta$ is the `theta` parameter. This means that after the
    refinement phase is concluded, communities in $P$ sometimes will have been split
    into multiple communities.

    The third phase consists of aggregating the network by building a new network whose
    nodes are now the communities found in the second phase. However, the non-refined
    partition is used to create an initial partition for the aggregate network.

    Once this phase is complete it is possible to reapply the first and second phases
    creating bigger communities with increased quality.

    The above three phases are executed until no quality gain is achieved or `max_level`
    number of iterations have been performed.

    Parameters
    ----------
    G : NetworkX graph
    weight : string or None, optional (default="weight")
        The name of an edge attribute that holds the numerical value
        used as a weight. If None then each edge has weight 1.
    resolution : float, optional (default=1.0)
        If resolution is less than 1, the algorithm favors larger communities.
        Greater than 1 favors smaller communities.
    max_level : int or None, optional (default=None)
        The maximum number of levels (steps of the algorithm) to compute.
        Must be a positive integer or None. If None, then there is no max
        level and the algorithm will run until converged.
    seed : integer, random_state, or None (default)
        Indicator of random number generation state.
        See :ref:`Randomness<randomness>`.
    metric : string, optional (default="cpm")
        The quality metric which is optimized by the algorithm. One of
        ``"cpm"`` (the constant Potts model, see
        :any:`constant_potts_model`) or ``"modularity"`` (see
        :any:`modularity`).
    theta : float, optional (default=0.01)
        Controls the randomness in the refinement phase. The closer to zero,
        the more greedy the refinement phase is.

    Returns
    -------
    list
        A list of disjoint sets (partition of `G`). Each set represents one community.
        All communities together contain all the nodes in `G`.

    Raises
    ------
    NetworkXError
        If `metric` is not a supported quality metric.

    NetworkXNotImplemented
        If `G` is directed.

    ValueError
        If `max_level` is not a positive integer or None.

    Examples
    --------
    >>> G = nx.petersen_graph()
    >>> nx.community.is_partition(G, nx.community.leiden_communities(G, seed=123))
    True

    Notes
    -----
    The order in which the nodes are considered can affect the final output. In the
    algorithm the ordering happens using a random shuffle.

    References
    ----------
    .. [1] Traag, V.A., Waltman, L. & van Eck, N.J. From Louvain to Leiden: guaranteeing
       well-connected communities. Sci Rep 9, 5233 (2019). https://doi.org/10.1038/s41598-019-41695-z

    See Also
    --------
    leiden_partitions
    :any:`louvain_communities`
    """
    partitions = leiden_partitions(
        G,
        weight=weight,
        resolution=resolution,
        max_level=max_level,
        seed=seed,
        metric=metric,
        theta=theta,
    )
    final_partition = deque(partitions, maxlen=1)
    return final_partition.pop()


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
    r"""Yield partitions for each level of the Leiden Community Detection algorithm

    Leiden Community Detection is an algorithm to extract the community
    structure of a network based on the optimization of a quality metric.

    The partitions across levels (steps of the algorithm) form a dendrogram
    of communities. A dendrogram is a diagram representing a tree and each
    level represents a partition of the G graph. The top level contains the
    smallest communities and as you traverse to the bottom of the tree the
    communities get bigger and the overall quality increases making
    the partition better.

    Each level is generated by executing the three phases of the Leiden Community
    Detection algorithm. See :any:`leiden_communities`.

    Parameters
    ----------
    G : NetworkX graph
    weight : string or None, optional (default="weight")
        The name of an edge attribute that holds the numerical value
        used as a weight. If None then each edge has weight 1.
    resolution : float, optional (default=1.0)
        If resolution is less than 1, the algorithm favors larger communities.
        Greater than 1 favors smaller communities.
    max_level : int or None, optional (default=None)
        The maximum number of levels (steps of the algorithm) to compute.
        Must be a positive integer or None. If None, then there is no max
        level and the algorithm will run until converged.
    seed : integer, random_state, or None (default)
        Indicator of random number generation state.
        See :ref:`Randomness<randomness>`.
    metric : string, optional (default="cpm")
        The quality metric which is optimized by the algorithm. One of
        ``"cpm"`` (the constant Potts model, see
        :any:`constant_potts_model`) or ``"modularity"`` (see
        :any:`modularity`).
    theta : float, optional (default=0.01)
        Controls the randomness in the refinement phase. The closer to zero,
        the more greedy the refinement phase is.

    Yields
    ------
    list
        A list of disjoint sets (partition of `G`). Each set represents one community.
        All communities together contain all the nodes in `G`. The yielded partitions
        increase the quality metric with each iteration.

    Raises
    ------
    NetworkXError
        If `metric` is not a supported quality metric.

    NetworkXNotImplemented
        If `G` is directed.

    ValueError
        If `max_level` is not a positive integer or None.

    Examples
    --------
    >>> G = nx.petersen_graph()
    >>> all(
    ...     nx.community.is_partition(G, p)
    ...     for p in nx.community.leiden_partitions(G, seed=123)
    ... )
    True

    References
    ----------
    .. [1] Traag, V.A., Waltman, L. & van Eck, N.J. From Louvain to Leiden: guaranteeing
       well-connected communities. Sci Rep 9, 5233 (2019). https://doi.org/10.1038/s41598-019-41695-z

    See Also
    --------
    leiden_communities
    :any:`louvain_partitions`
    """
    # Validate the arguments eagerly, i.e. before the first partition is requested
    if metric in _UNSUPPORTED_METRICS:
        raise nx.NetworkXError(
            f"{metric!r} is not supported by 'leiden_partitions'. "
            f"Supported metrics are {_SUPPORTED_METRICS}."
        )
    if metric not in _SUPPORTED_METRICS:
        raise nx.NetworkXError(
            f"{metric!r} is not a valid quality metric. "
            f"Supported metrics are {_SUPPORTED_METRICS}."
        )
    if max_level is not None and max_level <= 0:
        raise ValueError("max_level argument must be a positive integer or None")
    if G.is_directed():
        raise nx.NetworkXNotImplemented("not implemented for directed type")

    return _leiden_partitions(G, weight, resolution, max_level, seed, metric, theta)


def _leiden_partitions(G, weight, resolution, max_level, seed, metric, theta):
    """Generator of the partitions of each level of the Leiden algorithm."""
    partition = [{u} for u in G.nodes()]
    if nx.is_empty(G):
        yield partition
        return

    is_directed = G.is_directed()
    if G.is_multigraph():
        graph = _convert_multigraph(G, weight, is_directed)
    else:
        graph = G.__class__()
        graph.add_nodes_from(G)
        graph.add_weighted_edges_from(G.edges(data=weight, default=1))
    nx.set_node_attributes(graph, {u: {u} for u in graph}, "nodes")

    m = graph.size(weight="weight")
    if metric == "modularity" and m == 0:
        yield partition
        return

    # Each level starts from the communities found at the previous level
    communities = [{u} for u in graph]
    level = 0
    while True:
        sizes_out, sizes_in, res = _level_sizes(graph, metric, is_directed, m, resolution)
        nbrs_out, nbrs_in = _level_neighbors(graph, is_directed)
        communities, nb_moves = _move_nodes_fast(
            graph,
            communities,
            sizes_out,
            sizes_in,
            res,
            is_directed,
            nbrs_out,
            nbrs_in,
            seed,
        )
        # gh-5901 protect the sets in the yielded list from further manipulation here
        yield _flatten_communities(graph, communities)
        level += 1
        if nb_moves == 0 or (max_level is not None and level >= max_level):
            # No node could be moved to a better community: we are done
            return
        refined, parents = _refine_partition(
            graph,
            communities,
            sizes_out,
            sizes_in,
            res,
            is_directed,
            nbrs_out,
            nbrs_in,
            theta,
            seed,
        )
        graph = _gen_graph(graph, refined)
        grouped = defaultdict(set)
        for node, parent in enumerate(parents):
            grouped[parent].add(node)
        communities = list(grouped.values())


def _level_sizes(graph, metric, is_directed, m, resolution):
    """Return the node sizes and the scaled resolution used at this level.

    The quality gain obtained by adding a node ``u`` to a community ``C`` is

    - ``E(u, C) - res * size_out[u] * size_out[C]`` for undirected graphs and
    - ``E(u, C) - res * (size_out[u] * size_in[C] + size_in[u] * size_out[C])``
      for directed graphs,

    where ``E(u, C)`` is the total weight of the edges between ``u`` and ``C``.
    Both the constant Potts model and modularity (multiplied by the constant
    total edge weight ``m``) have this shape: for the constant Potts model the
    sizes are the node weights, while for modularity they are the (weighted)
    node degrees.
    """
    if metric == "cpm":
        sizes = {u: len(graph.nodes[u].get("nodes", (u,))) for u in graph}
        return sizes, sizes, resolution
    if is_directed:
        out_degrees = dict(graph.out_degree(weight="weight"))
        in_degrees = dict(graph.in_degree(weight="weight"))
        return out_degrees, in_degrees, resolution / m
    degrees = dict(graph.degree(weight="weight"))
    return degrees, degrees, resolution / (2 * m)


def _level_neighbors(graph, is_directed):
    """Return the weights of the (in and out) neighbors of every node.

    Self-loops are not included.
    """
    if is_directed:
        nbrs_out = {}
        nbrs_in = {}
        for u in graph:
            nbrs_out[u] = {v: d["weight"] for v, d in graph._succ[u].items() if v != u}
            nbrs_in[u] = {v: d["weight"] for v, d in graph._pred[u].items() if v != u}
        return nbrs_out, nbrs_in
    nbrs = {u: {v: d["weight"] for v, d in graph[u].items() if v != u} for u in graph}
    return nbrs, nbrs


def _move_nodes_fast(
    graph, communities, sizes_out, sizes_in, res, is_directed, nbrs_out, nbrs_in, seed
):
    """Local moving phase of the Leiden algorithm.

    Visit the nodes of `graph` in a random order, moving each of them to the
    community which yields the largest gain in quality. Whenever a node is
    moved, its neighbors which are not in its new community are visited again.

    Returns the resulting communities and the number of nodes that were moved.
    """
    node2com = {}
    com_nodes = {}
    com_out = defaultdict(float)
    com_in = defaultdict(float)
    for i, community in enumerate(communities):
        com_nodes[i] = set(community)
        for u in community:
            node2com[u] = i
            com_out[i] += sizes_out[u]
            com_in[i] += sizes_in[u]
    new_com_ids = itertools.count(len(communities))

    rand_nodes = list(graph.nodes)
    seed.shuffle(rand_nodes)
    queue = deque(rand_nodes)
    in_queue = set(rand_nodes)

    nb_moves = 0
    while queue:
        u = queue.popleft()
        in_queue.discard(u)
        cur_com = node2com[u]
        # Remove `u` from its community
        com_nodes[cur_com].discard(u)
        com_out[cur_com] -= sizes_out[u]
        com_in[cur_com] -= sizes_in[u]

        weights2com = defaultdict(float)
        for v, wt in nbrs_out[u].items():
            weights2com[node2com[v]] += wt
        if is_directed:
            for v, wt in nbrs_in[u].items():
                weights2com[node2com[v]] += wt

        def gain(com):
            if is_directed:
                null = res * (sizes_out[u] * com_in[com] + sizes_in[u] * com_out[com])
            else:
                null = res * sizes_out[u] * com_out[com]
            return weights2com.get(com, 0.0) - null

        # `u` is on its own whenever its community is empty after removing it
        is_alone = not com_nodes[cur_com]
        stay_gain = gain(cur_com)
        other_com = None
        other_gain = -math.inf
        for com in list(weights2com):
            if com == cur_com:
                continue
            com_gain = gain(com)
            if com_gain > other_gain:
                other_gain = com_gain
                other_com = com

        best_com = cur_com
        best_gain = stay_gain
        if other_com is not None and other_gain > best_gain + _TOL:
            best_com = other_com
            best_gain = other_gain
        if not is_alone and best_gain < -_TOL:
            # `u` is better off on its own, in a new (empty) community
            best_com = next(new_com_ids)
            com_nodes[best_com] = set()
        elif (
            # Nodes which are on their own join a community of equal quality. This
            # breaks ties towards fewer communities, which also guarantees that
            # the loop terminates: such a move always merges two communities.
            best_com == cur_com
            and is_alone
            and other_com is not None
            and com_nodes[other_com]
            and other_gain > stay_gain - _TOL
        ):
            best_com = other_com

        com_nodes[best_com].add(u)
        com_out[best_com] += sizes_out[u]
        com_in[best_com] += sizes_in[u]
        node2com[u] = best_com

        if best_com != cur_com:
            nb_moves += 1
            neighbors = set(nbrs_out[u])
            if is_directed:
                neighbors |= set(nbrs_in[u])
            for v in neighbors:
                if node2com[v] != best_com and v not in in_queue:
                    queue.append(v)
                    in_queue.add(v)

    return [nodes for nodes in com_nodes.values() if nodes], nb_moves


def _refine_partition(
    graph,
    communities,
    sizes_out,
    sizes_in,
    res,
    is_directed,
    nbrs_out,
    nbrs_in,
    theta,
    seed,
):
    """Refinement phase of the Leiden algorithm.

    Every community of `communities` is split into one or more well connected
    communities. Returns the list of the refined communities together with the
    index of the community of `communities` each of them came from.
    """
    refined = []
    parents = []
    for index, community in enumerate(communities):
        for sub_community in _merge_nodes_subset(
            graph,
            community,
            sizes_out,
            sizes_in,
            res,
            is_directed,
            nbrs_out,
            nbrs_in,
            theta,
            seed,
        ):
            refined.append(sub_community)
            parents.append(index)
    return refined, parents


def _merge_nodes_subset(
    graph,
    community,
    sizes_out,
    sizes_in,
    res,
    is_directed,
    nbrs_out,
    nbrs_in,
    theta,
    seed,
):
    """Merge the nodes of `community` into well connected sub-communities."""
    if len(community) == 1:
        return [set(community)]

    subset = community if isinstance(community, set) else set(community)
    subset_out = sum(sizes_out[v] for v in subset)
    subset_in = sum(sizes_in[v] for v in subset)

    def threshold(out_size, in_size):
        """Connectivity a sub-community needs to be well connected to `subset`"""
        if is_directed:
            return res * (
                out_size * (subset_in - in_size) + in_size * (subset_out - out_size)
            )
        return res * out_size * (subset_out - out_size)

    def weights_to_coms(v, node2com):
        """Weight between `v` and each sub-community of `subset`"""
        weights = defaultdict(float)
        for x, wt in nbrs_out[v].items():
            if x in subset:
                weights[node2com[x]] += wt
        if is_directed:
            for x, wt in nbrs_in[v].items():
                if x in subset:
                    weights[node2com[x]] += wt
        return weights

    # Start from a singleton partition of `subset`
    node2com = {v: v for v in subset}
    com_nodes = {v: {v} for v in subset}
    com_out = {v: sizes_out[v] for v in subset}
    com_in = {v: sizes_in[v] for v in subset}
    # Weight between each sub-community and the rest of `subset`
    external = {v: sum(weights_to_coms(v, node2com).values()) for v in subset}

    # Only nodes which are well connected to `subset` are merged
    candidates = [
        v for v in subset if external[v] >= threshold(sizes_out[v], sizes_in[v])
    ]
    seed.shuffle(candidates)

    for v in candidates:
        if len(com_nodes[node2com[v]]) > 1:
            # `v` is not in a singleton sub-community anymore
            continue
        weights = weights_to_coms(v, node2com)
        coms = []
        gains = []
        for com, wt in weights.items():
            if com == node2com[v]:
                continue
            if external[com] < threshold(com_out[com], com_in[com]):
                # `com` is not well connected to `subset`
                continue
            if is_directed:
                null = res * (sizes_out[v] * com_in[com] + sizes_in[v] * com_out[com])
            else:
                null = res * sizes_out[v] * com_out[com]
            com_gain = wt - null
            if com_gain >= 0:
                coms.append(com)
                gains.append(com_gain)
        if not coms:
            continue
        best_com = _random_community(coms, gains, theta, seed)

        cur_com = node2com[v]
        external[best_com] += external[cur_com] - 2 * weights[best_com]
        com_nodes[best_com].add(v)
        com_out[best_com] += sizes_out[v]
        com_in[best_com] += sizes_in[v]
        node2com[v] = best_com
        del com_nodes[cur_com]

    return list(com_nodes.values())


def _random_community(communities, gains, theta, seed):
    """Select a community with probability proportional to ``exp(gain / theta)``"""
    if len(communities) == 1:
        return communities[0]
    best_gain = max(gains)
    if theta <= 0:
        return communities[gains.index(best_gain)]
    # Subtract the largest gain to avoid overflowing in `math.exp`
    probabilities = [math.exp((gain - best_gain) / theta) for gain in gains]
    total = sum(probabilities)
    if total <= 0:
        return communities[gains.index(best_gain)]
    threshold = seed.random() * total
    cumulative = 0.0
    for community, probability in zip(communities, probabilities):
        cumulative += probability
        if cumulative >= threshold:
            return community
    return communities[-1]


def _flatten_communities(graph, communities):
    """Return the communities in terms of the nodes of the original graph"""
    return [
        set().union(*(graph.nodes[v].get("nodes", {v}) for v in community))
        for community in communities
    ]
