"""Functions for measuring the quality of a partition of a bipartite graph.

The one-mode modularity of :func:`networkx.community.modularity` assumes that
the nodes of a graph all belong to a single node set, which makes it unsuitable
for bipartite graphs: edges only ever connect nodes of opposite node sets, so
the degree of a node tells nothing about how likely it is to be connected to a
node of its own node set. Barber's bipartite modularity [1]_ compares the
number of edges inside the communities with the number of edges expected from
a null model which respects the bipartite structure of the graph.

References
----------
.. [1] Barber, M. J. "Modularity and community detection in bipartite
   networks". Physical Review E 76, 066102 (2007).
   https://doi.org/10.1103/PhysRevE.76.066102
"""

import networkx as nx
from networkx.algorithms.community.community_utils import is_partition
from networkx.utils import not_implemented_for

__all__ = ["barber_modularity"]


@not_implemented_for("directed")
@nx._dispatchable(edge_attrs="weight")
def barber_modularity(G, communities, nodes, weight="weight", resolution=1):
    r"""Returns Barber's bipartite modularity of a partition of `G`.

    Barber's bipartite modularity [1]_ of a partition of a bipartite graph
    `G = (U, V, E)` is defined as

    .. math::
        Q_B = \sum_{c} \left( \frac{e_c}{m}
              - \gamma \frac{k_c \, d_c}{m^2} \right)

    where the sum iterates over all communities $c$, $m$ is the total weight of
    the edges of `G`, $e_c$ is the total weight of the edges inside community
    $c$, $k_c$ ($d_c$) is the sum of the degrees of the nodes of community $c$
    which belong to `nodes` (which do not belong to `nodes`), and $\gamma$ is
    the resolution parameter.

    Because the two node sets of a bipartite graph play different roles in the
    null model, the node set which forms one side of the bipartition has to be
    given: it cannot be inferred from the partition.

    Parameters
    ----------
    G : NetworkX graph
        An undirected bipartite graph.

    communities : list or iterable of set of nodes
        These node sets must represent a partition of G's nodes. The nodes of
        a community may come from both node sets of `G`.

    nodes : list or container of nodes
        All the nodes of one of the two node sets ("red" nodes) of the
        bipartite graph `G`. The other node set ("blue" nodes) is the set of
        the remaining nodes of `G`.

    weight : string or None, optional (default="weight")
        The edge attribute that holds the numerical value used
        as a weight. If None or an edge does not have that attribute,
        then that edge has weight 1.

    resolution : float (default=1)
        If resolution is less than 1, the modularity favors larger communities.
        Greater than 1 favors smaller communities.

    Returns
    -------
    Q : float
        Barber's bipartite modularity of the partition.

    Raises
    ------
    NetworkXError
        If `communities` is not a partition of the nodes of `G`.

    NetworkXNotImplemented
        If `G` is directed.

    Examples
    --------
    >>> from networkx.algorithms import bipartite
    >>> G = nx.Graph([(1, "a"), (1, "b"), (2, "a"), (2, "b"), (3, "c"), (4, "c")])
    >>> top = [1, 2, 3, 4]
    >>> round(bipartite.barber_modularity(G, [{1, 2, "a", "b"}, {3, 4, "c"}], top), 4)
    0.4444
    >>> round(bipartite.barber_modularity(G, [set(G)], top), 4)
    0.0

    Notes
    -----
    No attempt is made to check that the input graph is bipartite or that
    `nodes` is one of its node sets.

    References
    ----------
    .. [1] Barber, M. J. "Modularity and community detection in bipartite
       networks". Physical Review E 76, 066102 (2007).
       https://doi.org/10.1103/PhysRevE.76.066102

    See Also
    --------
    networkx.algorithms.community.quality.modularity
    """
    if not isinstance(communities, list):
        communities = list(communities)
    if not is_partition(G, communities):
        msg = "`communities` is not a valid partition of the nodes of G"
        raise nx.NetworkXError(msg)

    red_degree, blue_degree = _red_blue_degrees(G, nodes, weight)
    m = sum(red_degree.values())
    if m == 0:
        return 0.0

    def community_contribution(community):
        comm = set(community)
        e_c = sum(wt for u, v, wt in G.edges(comm, data=weight, default=1) if v in comm)
        red_c = sum(red_degree[u] for u in comm)
        blue_c = sum(blue_degree[u] for u in comm)
        return e_c / m - resolution * red_c * blue_c / m**2

    return sum(map(community_contribution, communities))


def _red_blue_degrees(G, nodes, weight="weight"):
    """Returns the red and blue degrees of every node of `G`.

    The red degree of a node of `nodes` is its (weighted) degree and its blue
    degree is zero; for the remaining ("blue") nodes of `G` it is the other way
    around.
    """
    red_nodes = set(nodes)
    degrees = dict(G.degree(weight=weight))
    red_degree = {u: (d if u in red_nodes else 0) for u, d in degrees.items()}
    blue_degree = {u: (0 if u in red_nodes else d) for u, d in degrees.items()}
    return red_degree, blue_degree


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
    r"""Returns the change in Barber's bipartite modularity when the two
    communities `community_a` and `community_b` are merged.

    Merging the two communities makes the edges between them internal edges of
    the new community, so the change in modularity is

    .. math::
        \Delta Q_B = \frac{e_{ab}}{m}
        - \gamma \frac{k_a d_b + k_b d_a}{m^2}

    where $e_{ab}$ is the total weight of the edges between the two
    communities, $k_a$ ($d_a$) is the total red (blue) degree of community $a$
    and $\gamma$ is the resolution parameter.

    Parameters
    ----------
    G : NetworkX graph
        An undirected bipartite graph.
    community_a, community_b : set of nodes
        The two disjoint communities which are merged.
    resolution : float
        The resolution parameter.
    weight : string or None, optional (default="weight")
        The edge attribute that holds the numerical value used as a weight.
        If None, then each edge has weight 1.
    red_degree_attr : string, optional (default="red_degree")
        The node attribute which holds the total degree of the red nodes a
        node stands for. Nodes which have neither this attribute nor
        `blue_degree_attr` are assumed to stand for themselves only, in which
        case their red and blue degree follow from the node set they belong to.
    blue_degree_attr : string, optional (default="blue_degree")
        The node attribute which holds the total degree of the blue nodes a
        node stands for.
    m : number
        The total weight of the edges of `G`. This argument is required: it is
        usually computed once and then reused for every merge.

    Returns
    -------
    float
        The change in Barber's bipartite modularity.

    See Also
    --------
    barber_modularity
    """
    nodes_a = set(community_a)
    nodes_b = set(community_b)
    edge_weight = sum(
        wt for u, v, wt in G.edges(nodes_a, data=weight, default=1) if v in nodes_b
    )

    colors = {}
    red_a, blue_a = _community_degrees(
        G, nodes_a, weight, red_degree_attr, blue_degree_attr, colors
    )
    red_b, blue_b = _community_degrees(
        G, nodes_b, weight, red_degree_attr, blue_degree_attr, colors
    )

    return edge_weight / m - resolution * (red_a * blue_b + red_b * blue_a) / m**2


def _community_degrees(G, community, weight, red_degree_attr, blue_degree_attr, colors):
    """Returns the total red and blue degree of the nodes of `community`.

    Nodes which carry neither of the two degree attributes stand for a single
    node of `G`, so their degree is used, counting as red or blue depending on
    the node set the node belongs to. `colors` caches the node set of every
    node, which is taken from the ``bipartite`` node attribute when `G` has it
    and from a two-coloring of `G` otherwise.
    """
    red = 0
    blue = 0
    for u in community:
        data = G.nodes[u]
        if red_degree_attr in data or blue_degree_attr in data:
            red += data.get(red_degree_attr, 0)
            blue += data.get(blue_degree_attr, 0)
            continue
        if not colors:
            colors.update(_node_sets(G))
        if colors[u]:
            blue += G.degree(u, weight=weight)
        else:
            red += G.degree(u, weight=weight)
    return red, blue


def _node_sets(G):
    """Returns which of the two node sets of `G` every node belongs to.

    The ``bipartite`` node attribute is used when every node of `G` has it,
    following the convention of the bipartite package. Otherwise `G` is
    two-colored, which requires `G` to be bipartite.
    """
    colors = nx.get_node_attributes(G, "bipartite")
    if len(colors) == len(G):
        return {u: int(bool(color)) for u, color in colors.items()}
    return nx.algorithms.bipartite.color(G)
