"""Community quality functions for bipartite graphs."""

import networkx as nx
from networkx.algorithms.community.community_utils import is_partition
from networkx.utils import not_implemented_for

__all__ = ["modularity", "bipartite_modularity"]


def _edge_weight_between(G, community_a, community_b, weight):
    """Total weight of the edges joining `community_a` to `community_b`."""
    if len(community_a) > len(community_b):
        community_a, community_b = community_b, community_a
    multigraph = G.is_multigraph()
    total = 0
    for u in community_a:
        for v, data in G._adj[u].items():
            if v in community_b:
                if multigraph:
                    total += sum(d.get(weight, 1) for d in data.values())
                else:
                    total += data.get(weight, 1)
    return total


def _side_degree(G, n, attr, side, weight):
    """Return the stored degree of `n` for one side, with a fallback.

    If the node attribute `attr` is missing, the degree of `n` is used when
    its ``"bipartite"`` attribute equals `side`, and 0 otherwise.
    """
    data = G.nodes[n]
    value = data.get(attr)
    if value is not None:
        return value
    if data.get("bipartite") == side:
        return G.degree(n, weight=weight)
    return 0


def _bipartite_modularity_merge_delta(
    G,
    community_a,
    community_b,
    resolution,
    weight="weight",
    *,
    red_degree_attr="red_degree",
    blue_degree_attr="blue_degree",
    m,
):
    r"""Change in bipartite (Barber) modularity from merging two communities.

    .. math::
        \Delta Q = \frac{L_{ab}}{m}
        - \gamma \frac{R_a B_b + R_b B_a}{m^2}

    where $L_{ab}$ is the weight of the edges between the two communities,
    $R_x$ ($B_x$) is the sum of the red (blue) degrees of the nodes in
    community $x$ and $m$ is the total edge weight of the graph.

    The red and blue degrees of each node are read from the node attributes
    `red_degree_attr` and `blue_degree_attr`.  A node lacking the attribute
    uses its degree if its ``"bipartite"`` attribute is 0 (red) or 1 (blue)
    respectively, and 0 otherwise.
    """
    L_ab = _edge_weight_between(G, community_a, community_b, weight)
    R_a = sum(_side_degree(G, n, red_degree_attr, 0, weight) for n in community_a)
    B_a = sum(_side_degree(G, n, blue_degree_attr, 1, weight) for n in community_a)
    R_b = sum(_side_degree(G, n, red_degree_attr, 0, weight) for n in community_b)
    B_b = sum(_side_degree(G, n, blue_degree_attr, 1, weight) for n in community_b)
    return L_ab / m - resolution * (R_a * B_b + R_b * B_a) / m**2


@not_implemented_for("directed")
@nx._dispatchable(name="bipartite_modularity", edge_attrs="weight")
def modularity(G, communities, nodes, weight="weight", resolution=1):
    r"""Returns Barber's bipartite modularity of a partition of `G`.

    Barber's bipartite modularity [1]_ of a bipartite graph with node sets
    $R$ (red) and $B$ (blue) is

    .. math::
        Q_B = \frac{1}{m} \sum_{i \in R} \sum_{j \in B}
        \left( A_{ij} - \gamma \frac{k_i d_j}{m} \right) \delta(c_i, c_j)

    where $m$ is the (weighted) number of edges, $k_i$ and $d_j$ are the
    (weighted) degrees of red node $i$ and blue node $j$, $\gamma$ is the
    resolution and $\delta(c_i, c_j)$ is 1 when $i$ and $j$ are in the same
    community.  Equivalently

    .. math::
        Q_B = \sum_c \left[ \frac{L_c}{m} - \gamma\frac{R_c B_c}{m^2} \right]

    where $L_c$ is the weight of the edges inside community $c$ and $R_c$,
    $B_c$ are the sums of the degrees of its red and blue nodes.

    Parameters
    ----------
    G : NetworkX graph
        An undirected bipartite graph.

    communities : list or iterable of set of nodes
        These node sets must represent a partition of G's nodes.

    nodes : container of nodes
        The nodes of one side (the "red" side) of the bipartition.
        The remaining nodes of `G` form the other side.

    weight : string or None, optional (default="weight")
        The edge attribute holding the edge weight. If None or an edge
        lacks the attribute, the edge has weight 1.

    resolution : float (default=1)
        The resolution parameter $\gamma$.

    Returns
    -------
    float
        The bipartite modularity of the partition.

    Raises
    ------
    NetworkXError
        If `communities` is not a partition of the nodes of `G`.

    Examples
    --------
    >>> from networkx.algorithms import bipartite
    >>> G = nx.Graph([(0, "a"), (1, "a"), (2, "b"), (3, "b")])
    >>> bipartite.modularity(G, [{0, 1, "a"}, {2, 3, "b"}], {0, 1, 2, 3})
    0.5

    References
    ----------
    .. [1] M. J. Barber, "Modularity and community detection in bipartite
       networks", Phys. Rev. E 76, 066102 (2007).
       https://doi.org/10.1103/PhysRevE.76.066102
    """
    if not isinstance(communities, list):
        communities = list(communities)
    if not is_partition(G, communities):
        raise nx.NetworkXError(
            "`communities` is not a valid partition of the nodes of G"
        )
    red = set(nodes)
    degree = dict(G.degree(weight=weight))
    m = G.size(weight=weight)
    if m == 0:
        raise ZeroDivisionError("bipartite modularity is undefined without edges")

    Q = 0
    for community in communities:
        comm = set(community)
        L_c = sum(wt for u, v, wt in G.edges(comm, data=weight, default=1) if v in comm)
        R_c = sum(degree[n] for n in comm if n in red)
        B_c = sum(degree[n] for n in comm if n not in red)
        Q += L_c / m - resolution * R_c * B_c / m**2
    return Q


bipartite_modularity = modularity
