"""Helper functions for community-finding algorithms."""

import networkx as nx

__all__ = ["is_partition", "is_cover"]


@nx._dispatchable
def is_partition(G, communities):
    """Returns *True* if `communities` is a partition of the nodes of `G`.

    A partition of a universe set is a family of pairwise disjoint sets
    whose union is the entire universe set.

    Parameters
    ----------
    G : NetworkX graph.

    communities : list or iterable of sets of nodes
        If not a list, the iterable is converted internally to a list.
        If it is an iterator it is exhausted.

    """
    # Alternate implementation:
    # return all(sum(1 if v in c else 0 for c in communities) == 1 for v in G)
    if not isinstance(communities, list):
        communities = list(communities)
    nodes = {n for c in communities for n in c if n in G}

    return len(G) == len(nodes) == sum(len(c) for c in communities)


@nx._dispatchable
def is_cover(G, communities):
    """Returns *True* if `communities` is a cover of the nodes of `G`.

    A *cover* of a universe set is a family of sets whose union is the
    entire universe set. Unlike a partition, the sets of a cover need not
    be pairwise disjoint, so a node may belong to more than one of them.

    Parameters
    ----------
    G : NetworkX graph.

    communities : list or iterable of sets of nodes
        If not a list, the iterable is converted internally to a list.
        If it is an iterator it is exhausted.

    Returns
    -------
    bool
        *True* if every node of `G` is in at least one of the sets in
        `communities`, *False* otherwise. Nodes which appear in
        `communities` but are not nodes of `G` are ignored.

    Examples
    --------
    >>> G = nx.path_graph(4)
    >>> nx.community.is_cover(G, [{0, 1, 2}, {2, 3}])
    True
    >>> nx.community.is_cover(G, [{0, 1}, {1, 2}])
    False

    See Also
    --------
    is_partition
    """
    if not isinstance(communities, list):
        communities = list(communities)
    nodes = {n for c in communities for n in c if n in G}

    return len(G) == len(nodes)
