"""
Adjacency matrix and incidence matrix of graphs.
"""

import networkx as nx

__all__ = ["incidence_matrix", "adjacency_matrix"]


@nx._dispatchable(edge_attrs="weight")
def incidence_matrix(
    G, nodelist=None, edgelist=None, oriented=False, weight=None, *, dtype=None
):
    """Returns incidence matrix of G.

    The incidence matrix assigns each row to a node and each column to an edge.
    For a standard incidence matrix a 1 appears wherever a row's node is
    incident on the column's edge.  For an oriented incidence matrix each
    edge is assigned an orientation (arbitrarily for undirected and aligning to
    direction for directed).  A -1 appears for the source (tail) of an edge and
    1 for the destination (head) of the edge.  The elements are zero otherwise.

    Parameters
    ----------
    G : graph
       A NetworkX graph

    nodelist : list, optional   (default= all nodes in G)
       The rows are ordered according to the nodes in nodelist.
       If nodelist is None, then the ordering is produced by G.nodes().

    edgelist : list, optional (default= all edges in G)
       The columns are ordered according to the edges in edgelist.
       If edgelist is None, then the ordering is produced by G.edges().

    oriented: bool, optional (default=False)
       If True, matrix elements are +1 or -1 for the head or tail node
       respectively of each edge.  If False, +1 occurs at both nodes.

    weight : string or None, optional (default=None)
       The edge data key used to provide each value in the matrix.
       If None, then each edge has weight 1.  Edge weights, if used,
       should be positive so that the orientation can provide the sign.

    dtype : a NumPy dtype or None (default=None)
        The dtype of the output sparse array. This type should be a compatible
        type of the weight argument, eg. if weight would return a float this
        argument should also be a float.
        If None, then the default for SciPy is used.

    Returns
    -------
    A : SciPy sparse array
      The incidence matrix of G.

    Raises
    ------
    NetworkXError
        If `nodelist` contains duplicates or nodes that are not in `G`,
        if an edge in `edgelist` is not an edge of `G`, or if an edge in
        `edgelist` has a node that is not in `nodelist`.

    Notes
    -----
    For MultiGraph/MultiDiGraph, the edges in edgelist should be
    (u,v,key) 3-tuples. If 2-tuples are given instead, the repeated
    occurrences of an edge correspond to its parallel edges in the order
    of their keys (the order of ``G.edges()``).

    Self-loops give a zero column, so that the columns of the oriented
    incidence matrix sum to zero.

    "Networks are the best discrete model for so many problems in
    applied mathematics" [1]_.

    References
    ----------
    .. [1] Gil Strang, Network applications: A = incidence matrix,
       http://videolectures.net/mit18085f07_strang_lec03/
    """
    import scipy as sp

    if nodelist is None:
        nodelist = list(G)
    else:
        nodelist = list(nodelist)
        if len(set(G.nbunch_iter(nodelist))) != len(nodelist):
            for n in nodelist:
                if n not in G:
                    raise nx.NetworkXError(f"Node {n} in nodelist is not in G")
            raise nx.NetworkXError("nodelist contains duplicates.")
    multigraph = G.is_multigraph()
    if edgelist is None:
        if multigraph:
            edgelist = list(G.edges(keys=True))
        else:
            edgelist = list(G.edges())
    else:
        edgelist = list(edgelist)
    A = sp.sparse.lil_array((len(nodelist), len(edgelist)), dtype=dtype)
    node_index = {node: i for i, node in enumerate(nodelist)}
    # For multigraph edges given as 2-tuples, the repeated occurrences of an
    # edge are matched with the parallel edges (not given with their key) in
    # the order of their keys, which is the order of ``G.edges()``.
    used_keys = {}
    if multigraph:
        # the keys given explicitly are not available for 2-tuples
        for e in edgelist:
            if len(e) > 2 and not isinstance(e[2], dict):
                u, v = e[:2]
                pair = (u, v) if G.is_directed() else frozenset((u, v))
                used_keys.setdefault(pair, set()).add(e[2])
    for ei, e in enumerate(edgelist):
        (u, v) = e[:2]
        try:
            edge_data = G._adj[u][v]
        except (KeyError, TypeError) as err:
            raise nx.NetworkXError(f"edge {e} in edgelist is not in G") from err
        if multigraph:
            pair = (u, v) if G.is_directed() else frozenset((u, v))
            used = used_keys.setdefault(pair, set())
            key = e[2] if len(e) > 2 else None
            try:
                given_key = key is not None and key in edge_data
            except TypeError:  # e.g. a (u, v, datadict) edge tuple
                given_key = False
            if not given_key:
                if len(e) > 2 and not isinstance(key, dict):
                    raise nx.NetworkXError(f"edge {e} in edgelist is not in G")
                key = next((k for k in edge_data if k not in used), None)
                if key is None:
                    raise nx.NetworkXError(
                        f"edge {e} appears in edgelist more often than in G"
                    )
            used.add(key)
            edge_data = edge_data[key]
        if u == v:
            continue  # self loops give zero column
        try:
            ui = node_index[u]
            vi = node_index[v]
        except KeyError as err:
            raise nx.NetworkXError(
                f"node {u} or {v} in edgelist but not in nodelist"
            ) from err
        wt = 1 if weight is None else edge_data.get(weight, 1)
        if oriented:
            A[ui, ei] = -wt
            A[vi, ei] = wt
        else:
            A[ui, ei] = wt
            A[vi, ei] = wt
    return A.asformat("csc")


@nx._dispatchable(edge_attrs="weight")
def adjacency_matrix(G, nodelist=None, dtype=None, weight="weight"):
    """Returns adjacency matrix of `G`.

    Parameters
    ----------
    G : graph
       A NetworkX graph

    nodelist : list, optional
       The rows and columns are ordered according to the nodes in `nodelist`.
       If ``nodelist=None`` (the default), then the ordering is produced by
       ``G.nodes()``.

    dtype : NumPy data-type, optional
        The desired data-type for the array.
        If `None`, then the NumPy default is used.

    weight : string or None, optional (default='weight')
       The edge data key used to provide each value in the matrix.
       If None, then each edge has weight 1.

    Returns
    -------
    A : SciPy sparse array
      Adjacency matrix representation of G.

    Notes
    -----
    For directed graphs, entry ``i, j`` corresponds to an edge from ``i`` to ``j``.

    If you want a pure Python adjacency matrix representation try
    :func:`~networkx.convert.to_dict_of_dicts` which will return a
    dictionary-of-dictionaries format that can be addressed as a
    sparse matrix.

    For multigraphs with parallel edges the weights are summed.
    See :func:`networkx.convert_matrix.to_numpy_array` for other options.

    The adjacency matrix of the null graph (or for an empty `nodelist`) is
    an empty ``0 x 0`` array.

    The convention used for self-loop edges in graphs is to assign the
    diagonal matrix entry value to the edge weight attribute
    (or the number 1 if the edge has no weight attribute).  If the
    alternate convention of doubling the edge weight is desired the
    resulting SciPy sparse array can be modified as follows::

        >>> G = nx.Graph([(1, 1)])
        >>> A = nx.adjacency_matrix(G)
        >>> A.toarray()
        array([[1]])
        >>> A.setdiag(A.diagonal() * 2)
        >>> A.toarray()
        array([[2]])

    See Also
    --------
    to_numpy_array
    to_scipy_sparse_array
    to_dict_of_dicts
    adjacency_spectrum
    """
    import scipy as sp

    if nodelist is not None:
        nodelist = list(nodelist)
    if len(G) == 0 or (nodelist is not None and len(nodelist) == 0):
        # The null graph (or an empty nodelist) has an empty adjacency matrix
        if nodelist:
            raise nx.NetworkXError(f"Node {nodelist[0]} in nodelist is not in G")
        return sp.sparse.csr_array((0, 0), dtype=dtype)
    return nx.to_scipy_sparse_array(G, nodelist=nodelist, dtype=dtype, weight=weight)
