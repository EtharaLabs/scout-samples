"""Functions for partitioning the nodes of a graph into two communities."""

import networkx as nx
from networkx.algorithms.community.community_utils import is_partition
from networkx.algorithms.community.quality import modularity
from networkx.utils import not_implemented_for

__all__ = ["spectral_modularity_bipartition", "greedy_node_swap_bipartition"]


@not_implemented_for("directed")
@not_implemented_for("multigraph")
@nx._dispatchable
def spectral_modularity_bipartition(G):
    r"""Bipartition the nodes of `G` using the leading eigenvector of the
    modularity matrix.

    The modularity matrix of `G` is the matrix

    .. math::
        B_{ij} = A_{ij} - \frac{k_i k_j}{2m}

    where $A$ is the adjacency matrix of `G`, $k_i$ is the degree of node $i$
    and $m$ is the number of edges of `G`. The eigenvector which belongs to the
    most positive (extreme) eigenvalue of $B$ indicates how the graph should be
    split in two: the nodes whose component in that eigenvector is negative form
    one community and the remaining nodes form the other one [1]_.

    Parameters
    ----------
    G : NetworkX graph
        An undirected graph.

    Returns
    -------
    communities : tuple of two sets
        A 2-tuple of sets of nodes, which together are a partition of the nodes
        of `G`. The first set contains the nodes whose component in the leading
        eigenvector of the modularity matrix is negative.

    Raises
    ------
    NetworkXNotImplemented
        If `G` is directed or a multigraph.

    Examples
    --------
    >>> G = nx.barbell_graph(3, 0)
    >>> a, b = nx.community.spectral_modularity_bipartition(G)
    >>> sorted(map(sorted, (a, b)))
    [[0, 1, 2], [3, 4, 5]]

    Notes
    -----
    The result does not depend on any source of randomness, so for a given
    graph this function always returns the same bipartition.

    References
    ----------
    .. [1] M. E. J. Newman, "Modularity and community structure in networks",
       Proc. Natl. Acad. Sci. USA 103, 8577-8582 (2006).
       https://doi.org/10.1073/pnas.0601602103

    See Also
    --------
    greedy_node_swap_bipartition
    :any:`modularity_matrix`
    """
    import numpy as np

    nodes = list(G)
    if len(nodes) < 2:
        return set(nodes), set()

    if G.number_of_edges() == 0:
        # The modularity matrix is not defined for a graph without edges
        return set(nodes), set()

    B = nx.modularity_matrix(G, nodelist=nodes)
    # The modularity matrix is real and symmetric
    eigenvalues, eigenvectors = np.linalg.eigh(np.asarray(B))
    leading = eigenvectors[:, np.argmax(eigenvalues)]

    negative = {u for u, value in zip(nodes, leading) if value < 0}
    return negative, {u for u in nodes if u not in negative}


@not_implemented_for("multigraph")
@nx._dispatchable
def greedy_node_swap_bipartition(G, *, init_split=None, max_iter=10):
    """Bipartition the nodes of `G` by greedily maximizing modularity.

    Starting from an initial bipartition of the nodes of `G`, the node whose
    move to the other community yields the largest gain in modularity is moved,
    even if that gain is negative. This is repeated `max_iter` times and the
    best partition which was encountered along the way is returned.

    Parameters
    ----------
    G : NetworkX graph

    init_split : iterable of two sets of nodes, optional (default=None)
        The bipartition the algorithm starts from. It must be made up of
        exactly two disjoint sets whose union is the set of nodes of `G`.
        If None, the nodes of `G` are split in two halves, following the
        order in which they appear in `G`.

    max_iter : int, optional (default=10)
        The maximum number of nodes which are moved. Every node is moved at
        most once.

    Returns
    -------
    communities : tuple of two sets
        A 2-tuple of sets of nodes, which together are a partition of the nodes
        of `G`.

    Raises
    ------
    NetworkXError
        If `init_split` is not a partition of the nodes of `G` into exactly
        two sets.

    NetworkXNotImplemented
        If `G` is a multigraph.

    Examples
    --------
    >>> G = nx.barbell_graph(3, 0)
    >>> a, b = nx.community.greedy_node_swap_bipartition(G)
    >>> sorted(map(sorted, (a, b)))
    [[0, 1, 2], [3, 4, 5]]

    See Also
    --------
    spectral_modularity_bipartition
    :any:`modularity`
    """
    if init_split is None:
        nodes = list(G)
        half = len(nodes) // 2
        communities = [set(nodes[:half]), set(nodes[half:])]
    else:
        communities = [set(community) for community in init_split]
        if len(communities) != 2:
            raise nx.NetworkXError(
                "`init_split` must be made up of exactly two sets of nodes"
            )
        if not is_partition(G, communities):
            raise nx.NetworkXError(
                "`init_split` is not a valid partition of the nodes of G"
            )

    if len(G) < 2 or G.number_of_edges() == 0:
        return tuple(communities)

    is_directed = G.is_directed()
    if is_directed:
        out_degrees = dict(G.out_degree(weight="weight"))
        in_degrees = dict(G.in_degree(weight="weight"))
        m = sum(out_degrees.values())
        degree_sums = [
            [sum(out_degrees[u] for u in community) for community in communities],
            [sum(in_degrees[u] for u in community) for community in communities],
        ]
    else:
        degrees = dict(G.degree(weight="weight"))
        deg_sum = sum(degrees.values())
        m = deg_sum / 2
        degree_sums = [
            [sum(degrees[u] for u in community) for community in communities]
        ]

    node2com = {}
    for i, community in enumerate(communities):
        for u in community:
            node2com[u] = i

    best_communities = [set(community) for community in communities]
    best_modularity = modularity(G, best_communities)

    # Nodes which have already been moved are not moved again, so that the
    # search does not get stuck swapping a single node back and forth
    moved = set()
    for _ in range(max_iter):
        best_node = None
        best_delta = None
        for u in G:
            if u in moved:
                continue
            source = node2com[u]
            target = 1 - source
            if len(communities[source]) == 1:
                # Both communities must stay non-empty
                continue
            delta = _modularity_move_delta(
                G, u, source, target, degree_sums, node2com, m, is_directed
            )
            if best_delta is None or delta > best_delta:
                best_delta = delta
                best_node = u
        if best_node is None:
            break

        # Move the best node to the other community
        moved.add(best_node)
        source = node2com[best_node]
        target = 1 - source
        communities[source].remove(best_node)
        communities[target].add(best_node)
        node2com[best_node] = target
        if is_directed:
            degree_sums[0][source] -= out_degrees[best_node]
            degree_sums[0][target] += out_degrees[best_node]
            degree_sums[1][source] -= in_degrees[best_node]
            degree_sums[1][target] += in_degrees[best_node]
        else:
            degree_sums[0][source] -= degrees[best_node]
            degree_sums[0][target] += degrees[best_node]

        current_modularity = modularity(G, communities)
        if current_modularity > best_modularity:
            best_modularity = current_modularity
            best_communities = [set(community) for community in communities]

    return tuple(best_communities)


def _modularity_move_delta(G, u, source, target, degree_sums, node2com, m, is_directed):
    """Returns the change in modularity when `u` is moved to community `target`"""
    if is_directed:
        out_weights = [0.0, 0.0]
        in_weights = [0.0, 0.0]
        for _, v, wt in G.out_edges(u, data="weight", default=1):
            if v != u:
                out_weights[node2com[v]] += wt
        for v, _, wt in G.in_edges(u, data="weight", default=1):
            if v != u:
                in_weights[node2com[v]] += wt
        out_sums, in_sums = degree_sums
        k_out = G.out_degree(u, weight="weight")
        k_in = G.in_degree(u, weight="weight")
        edge_delta = (
            out_weights[target]
            + in_weights[target]
            - out_weights[source]
            - in_weights[source]
        ) / m
        # Degree sums of both communities without `u`
        src_out = out_sums[source] - k_out
        src_in = in_sums[source] - k_in
        tgt_out = out_sums[target]
        tgt_in = in_sums[target]
        null_delta = (
            k_out * tgt_in + k_in * tgt_out - k_out * src_in - k_in * src_out
        ) / m**2
        return edge_delta - null_delta

    weights = [0.0, 0.0]
    for v, wt in G.adj[u].items():
        if v != u:
            weights[node2com[v]] += wt.get("weight", 1)
    (degree_sum,) = degree_sums
    k_u = G.degree(u, weight="weight")
    edge_delta = (weights[target] - weights[source]) / m
    null_delta = (k_u * degree_sum[target] - k_u * (degree_sum[source] - k_u)) / (
        2 * m**2
    )
    return edge_delta - null_delta
