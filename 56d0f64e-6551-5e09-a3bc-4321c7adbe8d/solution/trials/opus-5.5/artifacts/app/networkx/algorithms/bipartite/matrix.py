"""
====================
Biadjacency matrices
====================
"""

import itertools

import networkx as nx
from networkx.convert_matrix import _generate_weighted_edges

__all__ = ["biadjacency_matrix", "from_biadjacency_matrix"]


@nx._dispatchable(edge_attrs="weight")
def biadjacency_matrix(
    G, row_order, column_order=None, dtype=None, weight="weight", format="csr"
):
    r"""Returns the biadjacency matrix of the bipartite graph G.

    Let `G = (U, V, E)` be a bipartite graph with node sets
    `U = u_{1},...,u_{r}` and `V = v_{1},...,v_{s}`. The biadjacency
    matrix [1]_ is the `r` x `s` matrix `B` in which `b_{i,j} = 1`
    if, and only if, `(u_i, v_j) \in E`. If the parameter `weight` is
    not `None` and matches the name of an edge attribute, its value is
    used instead of 1.

    Parameters
    ----------
    G : graph
       A NetworkX graph

    row_order : list of nodes
       The rows of the matrix are ordered according to the list of nodes.

    column_order : list, optional
       The columns of the matrix are ordered according to the list of nodes.
       If column_order is None, the columns are the nodes of `G` not in
       `row_order`, in the order they appear in `G`.

    dtype : NumPy data-type, optional
        A valid NumPy dtype used to initialize the array. If None, then the
        NumPy default is used.

    weight : string or None, optional (default='weight')
       The edge data key used to provide each value in the matrix.
       If None, then each edge has weight 1.

    format : str in {'dense', 'bsr', 'csr', 'csc', 'coo', 'lil', 'dia', 'dok'}
        The type of the matrix to be returned (default 'csr'). For
        some algorithms different implementations of sparse matrices
        can perform better.  See [2]_ for details.

    Returns
    -------
    M : SciPy sparse array
        Biadjacency matrix representation of the bipartite graph G.

    Notes
    -----
    No attempt is made to check that the input graph is bipartite.

    Row nodes not in `G` give rows of zeros. For multigraphs the weights of
    parallel edges are summed.

    For directed bipartite graphs only successors are considered as neighbors.
    To obtain an adjacency matrix with ones (or weight values) for both
    predecessors and successors you have to generate two biadjacency matrices
    where the rows of one of them are the columns of the other, and then add
    one to the transpose of the other.

    See Also
    --------
    adjacency_matrix
    from_biadjacency_matrix

    References
    ----------
    .. [1] https://en.wikipedia.org/wiki/Adjacency_matrix#Adjacency_matrix_of_a_bipartite_graph
    .. [2] Scipy Dev. References, "Sparse Matrices",
       https://docs.scipy.org/doc/scipy/reference/sparse.html
    """
    import scipy as sp

    row_order = list(row_order)
    nlen = len(row_order)
    if nlen == 0:
        raise nx.NetworkXError("row_order is empty list")
    if len(row_order) != len(set(row_order)):
        msg = "Ambiguous ordering: `row_order` contained duplicates."
        raise nx.NetworkXError(msg)
    if column_order is None:
        row_set = set(row_order)
        column_order = [n for n in G if n not in row_set]
    else:
        column_order = list(column_order)
    mlen = len(column_order)
    if len(column_order) != len(set(column_order)):
        msg = "Ambiguous ordering: `column_order` contained duplicates."
        raise nx.NetworkXError(msg)

    col_index = dict(zip(column_order, itertools.count()))

    multigraph = G.is_multigraph()
    G_adj = G._adj  # successors for directed graphs
    row, col, data = [], [], []
    for i, u in enumerate(row_order):
        if u not in G_adj:
            continue
        for v, d in G_adj[u].items():
            j = col_index.get(v)
            if j is None:
                continue
            if multigraph:
                wt = sum(1 if weight is None else e.get(weight, 1) for e in d.values())
            else:
                wt = 1 if weight is None else d.get(weight, 1)
            row.append(i)
            col.append(j)
            data.append(wt)
    A = sp.sparse.coo_array((data, (row, col)), shape=(nlen, mlen), dtype=dtype)
    try:
        return A.asformat(format)
    except ValueError as err:
        raise nx.NetworkXError(f"Unknown sparse array format: {format}") from err


class _BipartiteOrderError(nx.NetworkXError, ValueError):
    """Raised when a row or column ordering does not match the matrix."""


def _validate_bipartite_nodelists(n, m, row_order, column_order):
    """Return validated row and column node lists for an `n` x `m` matrix.

    Missing orderings default to ``range(n)`` for rows and
    ``range(n, n + m)`` for columns (or ``range(m)`` shifted past the given
    row nodes when they are integers 0..n-1, which is the same thing).
    """
    if row_order is None:
        row_order = list(range(n))
    else:
        row_order = list(row_order)
    if column_order is None:
        row_set = set(row_order)
        column_order = []
        candidate = n
        while len(column_order) < m:
            if candidate not in row_set:
                column_order.append(candidate)
            candidate += 1
    else:
        column_order = list(column_order)

    if len(row_order) != n:
        raise _BipartiteOrderError(
            f"row_order has {len(row_order)} nodes but the matrix has {n} rows"
        )
    if len(column_order) != m:
        raise _BipartiteOrderError(
            f"column_order has {len(column_order)} nodes but the matrix has {m} columns"
        )
    if len(set(row_order)) != n:
        raise _BipartiteOrderError(
            "Ambiguous ordering: `row_order` contained duplicates."
        )
    if len(set(column_order)) != m:
        raise _BipartiteOrderError(
            "Ambiguous ordering: `column_order` contained duplicates."
        )
    if not set(row_order).isdisjoint(column_order):
        raise _BipartiteOrderError(
            "`row_order` and `column_order` must not share nodes."
        )
    return row_order, column_order


@nx._dispatchable(graphs=None, returns_graph=True)
def from_biadjacency_matrix(
    A, create_using=None, edge_attribute="weight", row_order=None, column_order=None
):
    r"""Creates a new bipartite graph from a biadjacency matrix given as a
    SciPy sparse array.

    Parameters
    ----------
    A: scipy sparse array (or array-like)
      A biadjacency matrix representation of a graph. Dense array-likes
      (e.g. NumPy arrays) are converted to a sparse array.

    create_using: NetworkX graph
       Use specified graph for result.  The default is Graph()

    edge_attribute: string
       Name of edge attribute to store matrix numeric value. The data will
       have the same type as the matrix entry (int, float, (real,imag)).

    row_order : list of nodes, optional (default=None)
       The nodes corresponding to the rows of `A`, in order. Row ``i`` of
       `A` becomes node ``row_order[i]``. If None, rows are labeled
       ``0, 1, ..., n-1``.

    column_order : list of nodes, optional (default=None)
       The nodes corresponding to the columns of `A`, in order. Column ``j``
       of `A` becomes node ``column_order[j]``. If None, columns are labeled
       with the integers following the rows, ``n, n+1, ..., n+m-1`` (skipping
       any integer already used in `row_order`).

    Raises
    ------
    NetworkXError
        If `row_order` or `column_order` has the wrong length, contains
        duplicates, or if the two share nodes.

    Notes
    -----
    The nodes are labeled with the attribute `bipartite` set to an integer
    0 or 1 representing membership in part 0 or part 1 of the bipartite graph.
    The row nodes are part 0 and the column nodes are part 1. Using the same
    `row_order` and `column_order` given to :func:`biadjacency_matrix`
    recovers the original node labels.

    Duplicate entries of a sparse array (as allowed in COO format) are
    summed before the graph is built.

    If `create_using` is an instance of :class:`networkx.MultiGraph` or
    :class:`networkx.MultiDiGraph` and the entries of `A` are of
    type :class:`int`, then this function returns a multigraph (of the same
    type as `create_using`) with parallel edges. In this case, `edge_attribute`
    will be ignored.

    See Also
    --------
    biadjacency_matrix
    from_numpy_array

    References
    ----------
    [1] https://en.wikipedia.org/wiki/Adjacency_matrix#Adjacency_matrix_of_a_bipartite_graph
    """
    import scipy as sp

    if not sp.sparse.issparse(A):
        A = sp.sparse.coo_array(A)
    if A.ndim != 2:
        raise nx.NetworkXError("biadjacency matrix must be two dimensional")
    if A.format == "coo":
        A = A.copy()
        A.sum_duplicates()
    G = nx.empty_graph(0, create_using)
    n, m = A.shape
    row_order, column_order = _validate_bipartite_nodelists(
        n, m, row_order, column_order
    )
    # Make sure we get even the isolated nodes of the graph.
    G.add_nodes_from(row_order, bipartite=0)
    G.add_nodes_from(column_order, bipartite=1)
    # Create an iterable over (u, v, w) triples and for each triple, add an
    # edge from u to v with weight w.
    triples = (
        (row_order[r], column_order[c], d)
        for (r, c, d) in _generate_weighted_edges(A)
    )
    # If the entries in the adjacency matrix are integers and the graph is a
    # multigraph, then create parallel edges, each with weight 1, for each
    # entry in the adjacency matrix. Otherwise, create one edge for each
    # positive entry in the adjacency matrix and set the weight of that edge to
    # be the entry in the matrix.
    if A.dtype.kind in ("i", "u") and G.is_multigraph():
        chain = itertools.chain.from_iterable
        triples = chain(((u, v, 1) for d in range(w)) for (u, v, w) in triples)
    G.add_weighted_edges_from(triples, weight=edge_attribute)
    return G
