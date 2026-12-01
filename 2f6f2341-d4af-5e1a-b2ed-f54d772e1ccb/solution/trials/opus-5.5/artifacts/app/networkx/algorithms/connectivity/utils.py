"""
Utilities for connectivity package
"""

import networkx as nx

__all__ = ["build_auxiliary_node_connectivity", "build_auxiliary_edge_connectivity"]


@nx._dispatchable(returns_graph=True)
def build_auxiliary_node_connectivity(G):
    r"""Creates a directed graph D from an undirected graph G to compute flow
    based node connectivity.

    For an undirected graph G having `n` nodes and `m` edges we derive a
    directed graph D with `2n` nodes and `2m+n` arcs by replacing each
    original node `v` with two nodes `vA`, `vB` linked by an (internal)
    arc in D. Then for each edge (`u`, `v`) in G we add two arcs (`uB`, `vA`)
    and (`vB`, `uA`) in D. Finally we set the attribute capacity = 1 for each
    arc in D [1]_.

    For a directed graph having `n` nodes and `m` arcs we derive a
    directed graph D with `2n` nodes and `m+n` arcs by replacing each
    original node `v` with two nodes `vA`, `vB` linked by an (internal)
    arc (`vA`, `vB`) in D. Then for each arc (`u`, `v`) in G we add one
    arc (`uB`, `vA`) in D. Finally we set the attribute capacity = 1 for
    each arc in D.

    A dictionary with a mapping between nodes in the original graph and the
    auxiliary digraph is stored as a graph attribute: D.graph['mapping'].

    References
    ----------
    .. [1] Kammer, Frank and Hanjo Taubig. Graph Connectivity. in Brandes and
        Erlebach, 'Network Analysis: Methodological Foundations', Lecture
        Notes in Computer Science, Volume 3418, Springer-Verlag, 2005.
        https://doi.org/10.1007/978-3-540-31955-9_7

    """
    directed = G.is_directed()

    mapping = {}
    H = nx.DiGraph()

    for i, node in enumerate(G):
        mapping[node] = i
        H.add_node(f"{i}A", id=node)
        H.add_node(f"{i}B", id=node)
        H.add_edge(f"{i}A", f"{i}B", capacity=1)

    edges = []
    for source, target in G.edges():
        edges.append((f"{mapping[source]}B", f"{mapping[target]}A"))
        if not directed:
            edges.append((f"{mapping[target]}B", f"{mapping[source]}A"))
    H.add_edges_from(edges, capacity=1)

    # Store mapping as graph attribute
    H.graph["mapping"] = mapping
    return H


@nx._dispatchable(returns_graph=True)
def build_auxiliary_edge_connectivity(G):
    """Auxiliary digraph for computing flow based edge connectivity

    If the input graph is undirected, we replace each edge (`u`,`v`) with
    two reciprocal arcs (`u`, `v`) and (`v`, `u`) and then we set the attribute
    'capacity' for each arc to 1. If the input graph is directed we simply
    add the 'capacity' attribute. Part of algorithm 1 in [1]_ .

    References
    ----------
    .. [1] Abdol-Hossein Esfahanian. Connectivity Algorithms. (this is a
        chapter, look for the reference of the book).
        http://www.cse.msu.edu/~cse835/Papers/Graph_connectivity_revised.pdf
    """
    if G.is_directed():
        H = nx.DiGraph()
        H.add_nodes_from(G.nodes())
        H.add_edges_from(G.edges(), capacity=1)
        return H
    else:
        H = nx.DiGraph()
        H.add_nodes_from(G.nodes())
        for source, target in G.edges():
            H.add_edges_from([(source, target), (target, source)], capacity=1)
        return H



def _directed_node_cut_candidates(G):
    """Returns the data needed to compute the node connectivity of a digraph.

    `G` must be a strongly connected directed graph. Returns a pair
    ``(cut, pairs)`` where `cut` is a set of nodes whose removal leaves a
    node unable to reach (or to be reached from) any other node, which
    bounds the node connectivity of `G` from above, and `pairs` is an
    iterator of node pairs ``(s, t)`` without an edge from `s` to `t`.
    The node connectivity of `G` is the minimum of ``len(cut)`` and of the
    local node connectivity of each pair; that is, among these pairs one is
    separated by a minimum node cut of `G` (unless `cut` is already
    minimum).

    This is the directed version of the pair selection used in algorithm 11
    in [1]_. Let `v` be any node, `S` a minimum node cut, `A` the nodes of
    ``G - S`` that can be reached from a given node of ``G - S`` and `B`
    the other nodes of ``G - S``: there is no edge from `A` to `B`.

    - If `v` is in `A`, then `S` separates `v` from every node `w` of `B`,
      and there is no edge from `v` to `w`.
    - If `v` is in `B`, then `S` separates every node `w` of `A` from `v`,
      and there is no edge from `w` to `v`.
    - If `v` is in `S`, then, by Menger's theorem, `v` lies on a path from
      a predecessor `x` of `v` in `A` to a successor `y` of `v` in `B` and
      `S` separates `x` from `y`, with no edge from `x` to `y`.

    Unlike in the undirected case, it is not enough to look at the non
    neighbors of `v`: a neighbor of `v` may be separated from `v` in the
    direction where they are not adjacent.

    References
    ----------
    .. [1] Abdol-Hossein Esfahanian. Connectivity Algorithms.
        http://www.cse.msu.edu/~cse835/Papers/Graph_connectivity_revised.pdf
    """
    succ = G._succ
    pred = G._pred

    def out_degree(u):
        return len(succ[u]) - (u in succ[u])

    def in_degree(u):
        return len(pred[u]) - (u in pred[u])

    # The successors (predecessors) of a node separate it from the nodes that
    # are not its successors (predecessors), if any. Otherwise G is complete.
    u = min(G, key=lambda u: min(out_degree(u), in_degree(u)))
    if out_degree(u) <= in_degree(u):
        cut = set(succ[u]) - {u}
    else:
        cut = set(pred[u]) - {u}

    # Any node works; choose one with few (predecessor, successor) pairs.
    v = min(G, key=lambda u: out_degree(u) * in_degree(u))

    def pairs():
        for w in G:
            if w == v:
                continue
            if w not in succ[v]:
                yield v, w
            if v not in succ[w]:
                yield w, v
        for x in pred[v]:
            if x == v:
                continue
            for y in succ[v]:
                if y != v and y != x and y not in succ[x]:
                    yield x, y

    return cut, pairs()
