"""Functions for counting and generating walks in a graph."""

from bisect import bisect_right
from itertools import accumulate

import networkx as nx
from networkx.utils import py_random_state

__all__ = ["number_of_walks", "random_walk"]


@nx._dispatchable(edge_attrs="weight")
def number_of_walks(G, walk_length, weight=None):
    """Returns the number of walks connecting each pair of nodes in `G`

    A *walk* is a sequence of nodes in which each adjacent pair of nodes
    in the sequence is adjacent in the graph. A walk can repeat the same
    edge and go in the opposite direction just as people can walk on a
    set of paths, but standing still is not counted as part of the walk.

    Each step of a walk traverses one edge, so a self-loop is a step from
    a node to itself, a directed edge can only be traversed in its
    direction and parallel edges of a multigraph are distinct steps. These
    are exactly the steps that :func:`random_walk` chooses from.

    This function only counts the walks with `walk_length` edges. Note that
    the number of nodes in the walk sequence is one more than `walk_length`.
    The number of walks can grow very quickly on a larger graph
    and with a larger walk length.

    Parameters
    ----------
    G : NetworkX graph

    walk_length : int
        A nonnegative integer representing the length of a walk.

    weight : string or None, optional (default=None)
        If None, every edge counts as one step and the number of walks is
        reported. Otherwise, the name of the edge attribute used as the
        weight of each step (edges without the attribute have weight 1).
        Each walk then contributes the product of the weights of its
        steps, so that, e.g., the result is a total probability when the
        weights are transition probabilities.

    Returns
    -------
    dict
        A dictionary of dictionaries in which outer keys are source
        nodes, inner keys are target nodes, and inner values are the
        number of walks of length `walk_length` connecting those nodes.

    Raises
    ------
    ValueError
        If `walk_length` is negative or not an integer.

    Examples
    --------

    >>> G = nx.Graph([(0, 1), (1, 2)])
    >>> walks = nx.number_of_walks(G, 2)
    >>> walks
    {0: {0: 1, 1: 0, 2: 1}, 1: {0: 0, 1: 2, 2: 0}, 2: {0: 1, 1: 0, 2: 1}}
    >>> total_walks = sum(sum(tgts.values()) for _, tgts in walks.items())

    You can also get the number of walks from a specific source node using the
    returned dictionary. For example, number of walks of length 1 from node 0
    can be found as follows:

    >>> walks = nx.number_of_walks(G, 1)
    >>> walks[0]
    {0: 0, 1: 1, 2: 0}
    >>> sum(walks[0].values())  # walks from 0 of length 1
    1

    Similarly, a target node can also be specified:

    >>> walks[0][1]
    1

    Parallel edges are distinct steps:

    >>> M = nx.MultiGraph([(0, 1), (0, 1)])
    >>> nx.number_of_walks(M, 1)[0][1]
    2

    See Also
    --------
    random_walk
    """
    import scipy as sp

    try:
        is_integer = walk_length == int(walk_length)
    except (TypeError, ValueError, OverflowError):
        is_integer = False
    if not is_integer:
        raise ValueError(f"`walk_length` must be an integer: {walk_length!r}")
    if walk_length < 0:
        raise ValueError(f"`walk_length` cannot be negative: {walk_length}")
    walk_length = int(walk_length)

    if len(G) == 0:
        return {}

    A = nx.adjacency_matrix(G, weight=weight)
    power = sp.sparse.linalg.matrix_power(A, walk_length).tocsr()
    result = {
        u: {v: power[u_idx, v_idx].item() for v_idx, v in enumerate(G)}
        for u_idx, u in enumerate(G)
    }
    return result


@py_random_state("seed")
@nx._dispatchable(edge_attrs="weight")
def random_walk(G, *, start, weight=None, seed=None):
    """Generate the nodes visited by a random walk on `G` from `start`.

    A random walk starts at node `start` and repeatedly steps along an
    edge chosen at random among the edges leaving the current node. The
    generator yields `start` first and then each node the walk visits.
    The walk goes on indefinitely, so use e.g. :func:`itertools.islice`
    to obtain a walk of a given length. It stops only if it reaches a node
    without any edge to leave by (e.g. a sink of a directed graph or an
    isolated node).

    The steps are the same as those counted by :func:`number_of_walks`:
    a self-loop is a step from a node to itself, directed edges are only
    followed in their direction and each of the parallel edges of a
    multigraph is a separate step.

    Parameters
    ----------
    G : NetworkX graph

    start : node
        The node where the walk starts. This argument is keyword-only.

    weight : string or None, optional (default=None)
        If None, each step is chosen uniformly at random among the edges
        leaving the current node. Otherwise, the name of an edge attribute
        holding non-negative weights: a step along an edge is chosen with
        probability proportional to its weight (edges without the
        attribute have weight 1, and edges of weight 0 are never followed).

    seed : integer, random_state, or None (default)
        Indicator of random number generation state.
        See :ref:`Randomness<randomness>`.

    Returns
    -------
    generator
        A generator of the nodes visited by the walk, starting with `start`.

    Raises
    ------
    NodeNotFound
        If `start` is not a node of `G`.

    ValueError
        If `weight` is given and a weight of an edge leaving a visited
        node is negative.

    Examples
    --------
    >>> from itertools import islice
    >>> G = nx.cycle_graph(4, create_using=nx.DiGraph)
    >>> list(islice(nx.random_walk(G, start=0, seed=42), 6))
    [0, 1, 2, 3, 0, 1]

    The walk stops at a node without outgoing edges:

    >>> list(nx.random_walk(nx.path_graph(4, create_using=nx.DiGraph), start=1))
    [1, 2, 3]

    Every step of the walk follows an edge of the graph:

    >>> G = nx.petersen_graph()
    >>> walk = list(islice(nx.random_walk(G, start=0, seed=1), 20))
    >>> all(G.has_edge(u, v) for u, v in nx.utils.pairwise(walk))
    True

    Edge weights bias the choice of the steps and a weight of 0 forbids a step:

    >>> G = nx.Graph([(0, 1, {"weight": 1}), (0, 2, {"weight": 0})])
    >>> list(islice(nx.random_walk(G, start=0, weight="weight", seed=3), 5))
    [0, 1, 0, 1, 0]

    See Also
    --------
    number_of_walks
    """
    if start not in G:
        raise nx.NodeNotFound(f"Starting node {start} is not in G")
    return _random_walk(G, start, weight, seed)


def _random_walk(G, node, weight, rng):
    """Generator of the nodes of a random walk on `G` starting at `node`."""
    adj = G._adj
    multigraph = G.is_multigraph()
    # Cache the step distribution of each visited node.
    steps = {}
    while True:
        yield node
        try:
            nbrs, cumulative = steps[node]
        except KeyError:
            nbrs, cumulative = steps[node] = _steps(node, adj[node], weight, multigraph)
        if not nbrs:
            return
        if cumulative is None:
            node = rng.choice(nbrs)
        else:
            r = rng.random() * cumulative[-1]
            node = nbrs[min(bisect_right(cumulative, r), len(nbrs) - 1)]


def _steps(node, nbrsdict, weight, multigraph):
    """Return the possible next nodes of a walk at `node`.

    Returns a pair `(nbrs, cumulative)` where `nbrs` is a list of the nodes
    the walk can step to, and `cumulative` is None if all steps are equally
    likely or the cumulative sums of the (positive) weights of the steps
    otherwise.
    """
    if weight is None and not multigraph:
        return list(nbrsdict), None
    nbrs = []
    weights = []
    for nbr, data in nbrsdict.items():
        if multigraph:
            if weight is None:
                wt = len(data)
            else:
                wt = sum(_weight(node, nbr, dd, weight) for dd in data.values())
        else:
            wt = _weight(node, nbr, data, weight)
        if wt > 0:
            nbrs.append(nbr)
            weights.append(wt)
    return nbrs, list(accumulate(weights))


def _weight(u, v, data, weight):
    wt = data.get(weight, 1)
    if wt < 0:
        raise ValueError(
            f"random_walk requires non-negative weights, but edge ({u}, {v}) "
            f"has weight {wt}"
        )
    return wt
