"""Functions for splitting the nodes of a graph into two communities.

A *bipartition* (or bisection) splits the nodes of a graph into exactly two
blocks.  This module provides the Kernighan–Lin bisection, which minimizes
the edge cut, a spectral bipartition based on the modularity matrix, and a
greedy modularity-maximizing node swap heuristic.
"""

from itertools import count

import networkx as nx
from networkx.algorithms.community.community_utils import is_partition
from networkx.utils import BinaryHeap, not_implemented_for, py_random_state

__all__ = [
    "kernighan_lin_bisection",
    "spectral_modularity_bipartition",
    "greedy_node_swap_bipartition",
]


def _kernighan_lin_sweep(edges, side):
    """
    This is a modified form of Kernighan-Lin, which moves single nodes at a
    time, alternating between sides to keep the bisection balanced.  We keep
    two min-heaps of swap costs to make optimal-next-move selection fast.
    """
    costs0, costs1 = costs = BinaryHeap(), BinaryHeap()
    for u, side_u, edges_u in zip(count(), side, edges):
        cost_u = sum(w if side[v] else -w for v, w in edges_u)
        costs[side_u].insert(u, cost_u if side_u else -cost_u)

    def _update_costs(costs_x, x):
        for y, w in edges[x]:
            costs_y = costs[side[y]]
            cost_y = costs_y.get(y)
            if cost_y is not None:
                cost_y += 2 * (-w if costs_x is costs_y else w)
                costs_y.insert(y, cost_y, True)

    i = 0
    totcost = 0
    while costs0 and costs1:
        u, cost_u = costs0.pop()
        _update_costs(costs0, u)
        v, cost_v = costs1.pop()
        _update_costs(costs1, v)
        totcost += cost_u + cost_v
        i += 1
        yield totcost, i, (u, v)


@not_implemented_for("directed")
@py_random_state(4)
@nx._dispatchable(edge_attrs="weight")
def kernighan_lin_bisection(G, partition=None, max_iter=10, weight="weight", seed=None):
    """Partition a graph into two blocks using the Kernighan–Lin
    algorithm.

    This algorithm partitions a network into two sets by iteratively
    swapping pairs of nodes to reduce the edge cut between the two sets.  The
    pairs are chosen according to a modified form of Kernighan-Lin [1]_, which
    moves node individually, alternating between sides to keep the bisection
    balanced.

    Parameters
    ----------
    G : NetworkX graph
        Graph must be undirected.

    partition : tuple
        Pair of iterables containing an initial partition. If not
        specified, a random balanced partition is used.

    max_iter : int
        Maximum number of times to attempt swaps to find an
        improvement before giving up.

    weight : key
        Edge data key to use as weight. If None, the weights are all
        set to one.

    seed : integer, random_state, or None (default)
        Indicator of random number generation state.
        See :ref:`Randomness<randomness>`.
        Only used if partition is None

    Returns
    -------
    partition : tuple
        A pair of sets of nodes representing the bipartition.

    Raises
    ------
    NetworkXError
        If partition is not a valid partition of the nodes of the graph.

    References
    ----------
    .. [1] Kernighan, B. W.; Lin, Shen (1970).
       "An efficient heuristic procedure for partitioning graphs."
       *Bell Systems Technical Journal* 49: 291--307.
       Oxford University Press 2011.

    """
    n = len(G)
    labels = list(G)
    seed.shuffle(labels)
    index = {v: i for i, v in enumerate(labels)}

    if partition is None:
        side = [0] * (n // 2) + [1] * ((n + 1) // 2)
    else:
        try:
            A, B = partition
        except (TypeError, ValueError) as err:
            raise nx.NetworkXError("partition must be two sets") from err
        if not is_partition(G, (A, B)):
            raise nx.NetworkXError("partition invalid")
        side = [0] * n
        for a in A:
            side[index[a]] = 1

    if G.is_multigraph():
        edges = [
            [
                (index[u], sum(e.get(weight, 1) for e in d.values()))
                for u, d in G[v].items()
            ]
            for v in labels
        ]
    else:
        edges = [
            [(index[u], e.get(weight, 1)) for u, e in G[v].items()] for v in labels
        ]

    for i in range(max_iter):
        costs = list(_kernighan_lin_sweep(edges, side))
        min_cost, min_i, _ = min(costs)
        if min_cost >= 0:
            break

        for _, _, (u, v) in costs[:min_i]:
            side[u] = 1
            side[v] = 0

    A = {u for u, s in zip(labels, side) if s == 0}
    B = {u for u, s in zip(labels, side) if s == 1}
    return A, B


@not_implemented_for("directed")
@not_implemented_for("multigraph")
@nx._dispatchable
def spectral_modularity_bipartition(G):
    r"""Return a bipartition of the nodes based on the spectrum of the
    modularity matrix of the graph.

    This method computes the eigenvector associated with the largest
    eigenvalue of the modularity matrix [1]_

    .. math::
        B_{ij} = A_{ij} - \frac{k_i k_j}{2m}

    where $A$ is the adjacency matrix, $k_i$ is the degree of node $i$ and
    $m$ is the number of edges.  Nodes whose component in that eigenvector
    is negative are placed in one block, the remaining nodes in the other.
    Edge weights are not used.

    Parameters
    ----------
    G : NetworkX graph
        An undirected graph.

    Returns
    -------
    (set, set)
        A pair of sets of nodes. The first holds the nodes with a negative
        eigenvector component, the second the rest.

    Examples
    --------
    >>> G = nx.barbell_graph(3, 0)
    >>> A, B = nx.community.spectral_modularity_bipartition(G)
    >>> sorted(map(sorted, (A, B)))
    [[0, 1, 2], [3, 4, 5]]

    Notes
    -----
    The result is deterministic for a given graph (and node order). The
    overall sign of an eigenvector is arbitrary, so which block comes first
    in the returned tuple should not be relied upon.

    References
    ----------
    .. [1] M. E. J. Newman, "Modularity and community structure in networks",
       PNAS 103 (23) 8577-8582 (2006). https://doi.org/10.1073/pnas.0601602103

    See Also
    --------
    greedy_node_swap_bipartition
    kernighan_lin_bisection
    """
    import numpy as np

    nodes = list(G)
    if len(nodes) == 0:
        return set(), set()
    if G.number_of_edges() == 0:
        return set(), set(nodes)
    B = np.asarray(nx.modularity_matrix(G, nodelist=nodes), dtype=float)
    _, eigenvectors = np.linalg.eigh(B)
    leading = eigenvectors[:, -1]
    left, right = set(), set()
    for n, x in zip(nodes, leading):
        if x < 0:
            left.add(n)
        else:
            right.add(n)
    return left, right


@nx._dispatchable(edge_attrs={"weight": 1})
def greedy_node_swap_bipartition(G, *, init_split=None, max_iter=10):
    """Split the nodes into two communities by greedy modularity maximization.

    Starting from an initial split, each iteration performs a sweep in which
    every node is moved to the other community exactly once.  At each step
    of the sweep the not-yet-moved node whose move increases the modularity
    the most (or decreases it the least) is moved.  The best partition seen
    during the sweep becomes the starting point of the next iteration.  The
    process stops when a sweep yields no improvement or after `max_iter`
    iterations.  The edge attribute ``"weight"`` is used as edge weight
    (default 1), matching :func:`~networkx.algorithms.community.modularity`.

    Parameters
    ----------
    G : NetworkX graph

    init_split : pair of iterables of nodes, optional (default=None)
        The initial split of the nodes. It must be a partition of the nodes
        of `G` into two blocks. If None, the nodes are split in half
        following the node order of `G`.

    max_iter : int, optional (default=10)
        The maximum number of sweeps.

    Returns
    -------
    (set, set)
        The two communities.

    Raises
    ------
    NetworkXError
        If `init_split` is not a partition of the nodes of `G` into two sets.

    Examples
    --------
    >>> G = nx.barbell_graph(3, 0)
    >>> A, B = nx.community.greedy_node_swap_bipartition(G)
    >>> sorted(map(sorted, (A, B)))
    [[0, 1, 2], [3, 4, 5]]

    See Also
    --------
    spectral_modularity_bipartition
    kernighan_lin_bisection
    """
    nodes = list(G)
    if init_split is None:
        half = len(nodes) // 2
        A, B = set(nodes[:half]), set(nodes[half:])
    else:
        try:
            A, B = init_split
        except (TypeError, ValueError) as err:
            raise nx.NetworkXError("init_split must be two sets") from err
        A, B = set(A), set(B)
        if not is_partition(G, [A, B]):
            raise nx.NetworkXError("init_split is not a partition of the nodes of G")

    directed = G.is_directed()

    # aggregated neighbor weights excluding self-loops (both directions if directed)
    nbrs = {u: {} for u in G}
    for u, v, wt in G.edges(data="weight", default=1):
        if u == v:
            continue
        nbrs[u][v] = nbrs[u].get(v, 0) + wt
        nbrs[v][u] = nbrs[v].get(u, 0) + wt
    if directed:
        out_deg = dict(G.out_degree(weight="weight"))
        in_deg = dict(G.in_degree(weight="weight"))
        m = sum(out_deg.values())
        norm = 1 / m**2 if m else 0
    else:
        out_deg = in_deg = dict(G.degree(weight="weight"))
        m = sum(out_deg.values()) / 2
        norm = 1 / (4 * m**2) if m else 0
    if m == 0:
        return A, B

    side = {u: 0 for u in A}
    side.update((u, 1) for u in B)

    def move_gain(u, side, Kout, Kin, w_to):
        s, t = side[u], 1 - side[u]
        ko, ki = out_deg[u], in_deg[u]
        edge_term = (w_to[u][t] - w_to[u][s]) / m
        null_s = (Kout[s] - ko) * (Kin[s] - ki) - Kout[s] * Kin[s]
        null_t = (Kout[t] + ko) * (Kin[t] + ki) - Kout[t] * Kin[t]
        return edge_term - norm * (null_s + null_t)

    for _ in range(max_iter):
        cur = dict(side)
        Kout = [0, 0]
        Kin = [0, 0]
        for u, s in cur.items():
            Kout[s] += out_deg[u]
            Kin[s] += in_deg[u]
        w_to = {u: [0, 0] for u in G}
        for u in G:
            for v, wt in nbrs[u].items():
                w_to[u][cur[v]] += wt

        unmoved = set(nodes)
        total = 0
        best_total = 0
        best_moves = 0
        moves = []
        while unmoved:
            best_u = None
            best_gain = None
            for u in nodes:
                if u not in unmoved:
                    continue
                g = move_gain(u, cur, Kout, Kin, w_to)
                if best_gain is None or g > best_gain:
                    best_gain, best_u = g, u
            u = best_u
            unmoved.discard(u)
            s, t = cur[u], 1 - cur[u]
            cur[u] = t
            Kout[s] -= out_deg[u]
            Kin[s] -= in_deg[u]
            Kout[t] += out_deg[u]
            Kin[t] += in_deg[u]
            for v, wt in nbrs[u].items():
                w_to[v][s] -= wt
                w_to[v][t] += wt
            total += best_gain
            moves.append(u)
            if total > best_total + 1e-12:
                best_total = total
                best_moves = len(moves)
        if best_moves == 0:
            break
        for u in moves[:best_moves]:
            side[u] = 1 - side[u]

    A = {u for u, s in side.items() if s == 0}
    B = {u for u, s in side.items() if s == 1}
    return A, B
