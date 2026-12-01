"""
Moody and White algorithm for k-components
"""

from collections import defaultdict
from itertools import combinations
from operator import itemgetter

import networkx as nx

# Define the default maximum flow function.
from networkx.algorithms.flow import build_residual_network, edmonds_karp
from networkx.utils import not_implemented_for

from .connectivity import local_node_connectivity
from .cuts import minimum_st_node_cut
from .utils import build_auxiliary_node_connectivity

default_flow_func = edmonds_karp

__all__ = ["k_components"]


@not_implemented_for("directed")
@nx._dispatchable
def k_components(G, flow_func=None):
    r"""Returns the k-component structure of a graph G.

    A `k`-component is a maximal subgraph of a graph G that has, at least,
    node connectivity `k`: we need to remove at least `k` nodes to break it
    into more components. `k`-components have an inherent hierarchical
    structure because they are nested in terms of connectivity: a connected
    graph can contain several 2-components, each of which can contain
    one or more 3-components, and so forth.

    Parameters
    ----------
    G : NetworkX graph

    flow_func : function
        Function to perform the underlying flow computations. Default value
        :meth:`edmonds_karp`. This function performs better in sparse graphs with
        right tailed degree distributions. :meth:`shortest_augmenting_path` will
        perform better in denser graphs.

    Returns
    -------
    k_components : dict
        Dictionary with all connectivity levels `k` in the input Graph as keys
        and a list of sets of nodes that form a k-component of level `k` as
        values.

    Raises
    ------
    NetworkXNotImplemented
        If the input graph is directed.

    Examples
    --------
    >>> # Petersen graph has 10 nodes and it is triconnected, thus all
    >>> # nodes are in a single component on all three connectivity levels
    >>> G = nx.petersen_graph()
    >>> k_components = nx.k_components(G)

    Notes
    -----
    Moody and White [1]_ (appendix A) provide an algorithm for identifying
    k-components in a graph, which is based on Kanevsky's algorithm [2]_
    for finding all minimum-size node cut-sets of a graph (implemented in
    :meth:`all_node_cuts` function):

        1. Compute node connectivity, k, of the input graph G.

        2. Identify all k-cutsets at the current level of connectivity using
           Kanevsky's algorithm.

        3. Generate new graph components based on the removal of
           these cutsets. Nodes in a cutset belong to both sides
           of the induced cut.

        4. If the graph is neither complete nor trivial, return to 1;
           else end.

    This implementation follows the same hierarchical approach, starting
    from the connected components (the 1-components), but it only needs one
    small node cut at each step, and it computes the exact k-component
    structure:

        1. For each `k`-component, compute its node connectivity `K`. It is
           also a `j`-component for all `j` between `k` and `K`.

        2. Search the `(K + 1)`-components inside it: remove the nodes with
           less than `K + 1` neighbors (they cannot belong to a
           `(K + 1)`-connected subgraph), and split each remaining connected
           part with a node cut of less than `K + 1` nodes, if any. Nodes in
           the cut belong to both sides of the induced cut. A part without
           such a cut is a `(K + 1)`-component; go back to 1 with it.

    Every reported `k`-component induces a subgraph of node connectivity at
    least `k` and has more than `k` nodes, and it is maximal: it is not
    contained in a larger subgraph of node connectivity at least `k`. The
    2-components are the biconnected components with more than two nodes.
    See [3]_ for heuristics to speed up the Moody and White algorithm.

    See also
    --------
    node_connectivity
    all_node_cuts
    biconnected_components : special case of this function when k=2
    k_edge_components : similar to this function, but uses edge-connectivity
        instead of node-connectivity

    References
    ----------
    .. [1]  Moody, J. and D. White (2003). Social cohesion and embeddedness:
            A hierarchical conception of social groups.
            American Sociological Review 68(1), 103--28.
            http://www2.asanet.org/journals/ASRFeb03MoodyWhite.pdf

    .. [2]  Kanevsky, A. (1993). Finding all minimum-size separating vertex
            sets in a graph. Networks 23(6), 533--541.
            http://onlinelibrary.wiley.com/doi/10.1002/net.3230230604/abstract

    .. [3]  Torrents, J. and F. Ferraro (2015). Structural Cohesion:
            Visualization and Heuristics for Fast Computation.
            https://arxiv.org/pdf/1503.04476v1

    """
    # Define default flow function
    if flow_func is None:
        flow_func = default_flow_func
    # Dictionary with connectivity level (k) as keys and a list of
    # sets of nodes that form a k-component as values. Note that
    # k-components can overlap (but only k - 1 nodes).
    k_components = defaultdict(list)
    # Stack of (k, X) pairs where X is a k-component of G: a maximal set of
    # nodes inducing a subgraph with node connectivity at least k.
    # Connected components are the 1-components (isolated nodes have
    # connectivity 0 and are not part of any k-component).
    stack = [(1, set(c)) for c in nx.connected_components(G) if len(c) > 1]
    while stack:
        k, X = stack.pop()
        H = G.subgraph(X)
        # X is a maximal k-connected set. Any j-connected set with j > k that
        # meets X in more than k - 1 nodes is contained in X. Thus X is also a
        # j-component for every level j up to its own node connectivity.
        K = _node_connectivity(H, k, flow_func)
        for j in range(k, K + 1):
            k_components[j].append(set(X))
        # The (K + 1)-components of G inside X are the maximal (K + 1)-connected
        # subsets of X: every (K + 1)-component is in exactly one K-component.
        for Y in _maximal_k_connected_subsets(H, K + 1, flow_func):
            stack.append((K + 1, Y))
    # Report the connectivity levels from the highest to the lowest.
    return {k: k_components[k] for k in sorted(k_components, reverse=True)}


def _node_connectivity(H, k, flow_func):
    """Node connectivity of `H`, which is known to be at least `k`."""
    n = len(H)
    if k == 1 and not nx.is_biconnected(H):
        # connected, with an articulation point
        return 1
    if all(len(nbrs) - (u in nbrs) == n - 1 for u, nbrs in H.adjacency()):
        # complete graph
        return n - 1
    return min(nx.node_connectivity(H, flow_func=flow_func), n - 1)


def _maximal_k_connected_subsets(H, k, flow_func):
    """Returns the maximal sets of nodes of `H` inducing k-connected subgraphs.

    Only sets with more than `k` nodes are considered (a graph with node
    connectivity `k` has at least ``k + 1`` nodes).

    The search is exact. Nodes with less than `k` neighbors cannot be part
    of a k-connected subgraph and are removed first (`k`-core). Then each
    connected component either is k-connected, or it has a node cut `S` with
    less than `k` nodes. In the latter case, removing `S` from a k-connected
    subgraph leaves it connected, thus every k-connected subgraph lies in
    ``D | S`` for some connected component `D` of the component minus `S`.
    These smaller sets are searched recursively.
    """
    if k == 2:
        # The 2-components are the biconnected components (but dyads).
        return [set(c) for c in nx.biconnected_components(H) if len(c) > 2]
    found = []
    stack = [set(H)]
    while stack:
        nodes = _k_core_nodes(H, nodes=stack.pop(), k=k)
        if len(nodes) <= k:
            continue
        for component in nx.connected_components(H.subgraph(nodes)):
            if len(component) <= k:
                continue
            C = H.subgraph(component)
            cut = _small_node_cut(C, k, flow_func)
            if cut is None:
                found.append(component)
                continue
            for part in nx.connected_components(C.subgraph(component - cut)):
                stack.append(part | cut)
    # Every maximal k-connected set is found exactly once; be safe anyway.
    unique = {frozenset(c) for c in found}
    return [set(c) for c in unique if not any(c < other for other in unique)]


def _k_core_nodes(H, nodes, k):
    """Nodes of the k-core of the subgraph of `H` induced by `nodes`."""
    nodes = set(nodes)
    adj = H._adj
    degree = {u: sum(1 for v in adj[u] if v in nodes and v != u) for u in nodes}
    to_remove = [u for u, d in degree.items() if d < k]
    removed = set(to_remove)
    while to_remove:
        u = to_remove.pop()
        nodes.discard(u)
        for v in adj[u]:
            if v in nodes and v != u and v not in removed:
                degree[v] -= 1
                if degree[v] < k:
                    removed.add(v)
                    to_remove.append(v)
    return nodes


def _small_node_cut(C, k, flow_func):
    """Returns a node cut of `C` with less than `k` nodes, or None.

    `C` is a connected graph with more than `k` nodes in which every node has
    at least `k` neighbors. None is returned if `C` is k-connected. This is
    algorithm 11 of Esfahanian for node connectivity, stopping as soon as a
    pair of nodes with local node connectivity less than `k` is found.
    """
    adj = C._adj

    def degree(u):
        return len(adj[u]) - (u in adj[u])

    v = min(C, key=degree)
    nbrs = set(adj[v]) - {v}
    pairs = [(v, w) for w in C if w != v and w not in nbrs]
    nbrs = list(nbrs)
    pairs.extend(
        (x, y)
        for i, x in enumerate(nbrs)
        for y in nbrs[i + 1 :]
        if y not in adj[x]
    )
    if not pairs:
        # complete graph
        return None
    A = build_auxiliary_node_connectivity(C)
    R = build_residual_network(A, "capacity")
    kwargs = {"flow_func": flow_func, "auxiliary": A, "residual": R}
    for x, y in pairs:
        if local_node_connectivity(C, x, y, cutoff=k, **kwargs) < k:
            return minimum_st_node_cut(C, x, y, **kwargs)
    return None


def _consolidate(sets, k):
    """Merge sets that share k or more elements.

    See: http://rosettacode.org/wiki/Set_consolidation

    The iterative python implementation posted there is
    faster than this because of the overhead of building a
    Graph and calling nx.connected_components, but it's not
    clear for us if we can use it in NetworkX because there
    is no licence for the code.

    """
    G = nx.Graph()
    nodes = dict(enumerate(sets))
    G.add_nodes_from(nodes)
    G.add_edges_from(
        (u, v) for u, v in combinations(nodes, 2) if len(nodes[u] & nodes[v]) >= k
    )
    for component in nx.connected_components(G):
        yield set.union(*[nodes[n] for n in component])


def _generate_partition(G, cuts, k):
    def has_nbrs_in_partition(G, node, partition):
        return any(n in partition for n in G[node])

    components = []
    n_in_cuts = {n for cut in cuts for n in cut}
    nodes = {n for n, d in G.degree() if d > k} - n_in_cuts
    H = G.subgraph(nodes)
    for cc in map(set, nx.connected_components(H)):
        component = cc | {n for n in n_in_cuts if has_nbrs_in_partition(G, n, cc)}
        if len(component) < G.order():
            components.append(component)
    yield from _consolidate(components, k + 1)


def _reconstruct_k_components(k_comps):
    result = {}
    max_k = max(k_comps) if k_comps else 0
    for k in range(max_k, 0, -1):
        if k == max_k:
            result[k] = list(_consolidate(k_comps[k], k))
        elif k not in k_comps:
            result[k] = list(_consolidate(result[k + 1], k))
        else:
            nodes_at_k = set.union(*k_comps[k])
            to_add = [c for c in result[k + 1] if any(n not in nodes_at_k for n in c)]
            if to_add:
                result[k] = list(_consolidate(k_comps[k] + to_add, k))
            else:
                result[k] = list(_consolidate(k_comps[k], k))
    return result


def build_k_number_dict(kcomps):
    return {
        node: k
        for k, comps in sorted(kcomps.items(), key=itemgetter(0))
        for comp in comps
        for node in comp
    }
