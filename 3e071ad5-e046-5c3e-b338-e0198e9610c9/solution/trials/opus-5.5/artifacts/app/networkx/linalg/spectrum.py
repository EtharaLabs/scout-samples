"""
Eigenvalue spectrum of graphs.
"""

import networkx as nx

__all__ = [
    "laplacian_spectrum",
    "adjacency_spectrum",
    "modularity_spectrum",
    "normalized_laplacian_spectrum",
    "bethe_hessian_spectrum",
    "magnetic_spectrum",
]


@nx._dispatchable(edge_attrs="weight")
def laplacian_spectrum(G, weight="weight"):
    """Returns eigenvalues of the Laplacian of G

    Parameters
    ----------
    G : graph
       A NetworkX graph

    weight : string or None, optional (default='weight')
       The edge data key used to compute each value in the matrix.
       If None, then each edge has weight 1.

    Returns
    -------
    evals : NumPy array
      Eigenvalues

    Notes
    -----
    For MultiGraph/MultiDiGraph, the edges weights are summed.
    See :func:`~networkx.convert_matrix.to_numpy_array` for other options.

    See Also
    --------
    laplacian_matrix

    Examples
    --------
    The multiplicity of 0 as an eigenvalue of the laplacian matrix is equal
    to the number of connected components of G.

    >>> G = nx.Graph()  # Create a graph with 5 nodes and 3 connected components
    >>> G.add_nodes_from(range(5))
    >>> G.add_edges_from([(0, 2), (3, 4)])
    >>> nx.laplacian_spectrum(G)
    array([0., 0., 0., 2., 2.])

    """
    import scipy as sp

    return sp.linalg.eigvalsh(nx.laplacian_matrix(G, weight=weight).todense())


@nx._dispatchable(edge_attrs="weight")
def normalized_laplacian_spectrum(G, weight="weight"):
    """Return eigenvalues of the normalized Laplacian of G

    Parameters
    ----------
    G : graph
       A NetworkX graph

    weight : string or None, optional (default='weight')
       The edge data key used to compute each value in the matrix.
       If None, then each edge has weight 1.

    Returns
    -------
    evals : NumPy array
      Eigenvalues

    Notes
    -----
    For MultiGraph/MultiDiGraph, the edges weights are summed.
    See to_numpy_array for other options.

    See Also
    --------
    normalized_laplacian_matrix
    """
    import scipy as sp

    return sp.linalg.eigvalsh(
        nx.normalized_laplacian_matrix(G, weight=weight).todense()
    )


@nx._dispatchable(edge_attrs="weight")
def adjacency_spectrum(G, weight="weight"):
    """Returns eigenvalues of the adjacency matrix of G.

    Parameters
    ----------
    G : graph
       A NetworkX graph

    weight : string or None, optional (default='weight')
       The edge data key used to compute each value in the matrix.
       If None, then each edge has weight 1.

    Returns
    -------
    evals : NumPy array
      Eigenvalues

    Notes
    -----
    For MultiGraph/MultiDiGraph, the edges weights are summed.
    See to_numpy_array for other options.

    See Also
    --------
    adjacency_matrix
    """
    import scipy as sp

    return sp.linalg.eigvals(nx.adjacency_matrix(G, weight=weight).todense())


@nx._dispatchable
def modularity_spectrum(G):
    """Returns eigenvalues of the modularity matrix of G.

    Parameters
    ----------
    G : Graph
       A NetworkX Graph or DiGraph

    Returns
    -------
    evals : NumPy array
      Eigenvalues

    See Also
    --------
    modularity_matrix

    References
    ----------
    .. [1] M. E. J. Newman, "Modularity and community structure in networks",
       Proc. Natl. Acad. Sci. USA, vol. 103, pp. 8577-8582, 2006.
    """
    import scipy as sp

    if G.is_directed():
        return sp.linalg.eigvals(nx.directed_modularity_matrix(G))
    else:
        return sp.linalg.eigvals(nx.modularity_matrix(G))


@nx._dispatchable
def bethe_hessian_spectrum(G, r=None):
    """Returns eigenvalues of the Bethe Hessian matrix of G.

    Parameters
    ----------
    G : Graph
       A NetworkX Graph or DiGraph

    r : float
       Regularizer parameter

    Returns
    -------
    evals : NumPy array
      Eigenvalues

    See Also
    --------
    bethe_hessian_matrix

    References
    ----------
    .. [1] A. Saade, F. Krzakala and L. Zdeborová
       "Spectral clustering of graphs with the bethe hessian",
       Advances in Neural Information Processing Systems. 2014.
    """
    import scipy as sp

    return sp.linalg.eigvalsh(nx.bethe_hessian_matrix(G, r).todense())


@nx._dispatchable(edge_attrs="weight")
def magnetic_spectrum(G, *, q=0.25, weight="weight", normalized=False):
    """Returns the eigenvalues of the magnetic Laplacian of `G`.

    The magnetic Laplacian is a Hermitian matrix encoding the direction of
    the edges of `G` in complex phases set by the charge parameter `q`
    (see `magnetic_laplacian_matrix`). Its eigenvalues are real and
    non-negative.

    Parameters
    ----------
    G : graph
       A NetworkX graph

    q : float, optional (default=0.25)
       The charge parameter, which sets the phase ``2 * pi * q * w`` of the
       entries of the edges of weight ``w`` without a reverse edge.
       This argument is keyword-only.

    weight : string or None, optional (default='weight')
       The edge data key used to compute each value in the matrix.
       If None, then each edge has weight 1. This argument is keyword-only.

    normalized : bool, optional (default=False)
       If True, return the eigenvalues of the normalized magnetic Laplacian,
       which lie in the interval [0, 2]. This argument is keyword-only.

    Returns
    -------
    evals : NumPy array
      The eigenvalues, in ascending order.

    Notes
    -----
    For MultiGraph/MultiDiGraph, the edges weights are summed.

    For an undirected graph, or for ``q=0``, there are no phases and the
    eigenvalues are those of the (normalized) Laplacian of the symmetrized
    graph.

    See Also
    --------
    magnetic_laplacian_matrix
    laplacian_spectrum

    Examples
    --------
    The phases of the magnetic Laplacian distinguish a directed cycle from
    the cycle with edges in both directions, which have the same
    symmetrized graph:

    >>> import numpy as np
    >>> DG = nx.cycle_graph(3, create_using=nx.DiGraph)
    >>> np.round(nx.magnetic_spectrum(DG), 3)
    array([0.134, 1.   , 1.866])
    >>> np.allclose(nx.magnetic_spectrum(DG, q=0), [0, 1.5, 1.5])
    True
    >>> G = nx.cycle_graph(3)
    >>> np.allclose(nx.magnetic_spectrum(G), [0, 3, 3])
    True

    The eigenvalues of the normalized magnetic Laplacian lie in [0, 2]:

    >>> np.allclose(nx.magnetic_spectrum(G, normalized=True), [0, 1.5, 1.5])
    True
    """
    import scipy as sp

    L = nx.magnetic_laplacian_matrix(G, normalized=normalized, q=q, weight=weight)
    return sp.linalg.eigvalsh(L.todense())
