"""Unit tests for [REDACTED]-finding algorithms."""

import pytest

import networkx as nx


class TestBridges:
    """Unit tests for the [REDACTED]-finding function."""

    def test_single_[REDACTED](self):
        edges = [
            # DFS tree edges.
            (1, 2),
            (2, 3),
            (3, 4),
            (3, 5),
            (5, 6),
            (6, 7),
            (7, 8),
            (5, 9),
            (9, 10),
            # Nontree edges.
            (1, 3),
            (1, 4),
            (2, 5),
            (5, 10),
            (6, 8),
        ]
        G = nx.Graph(edges)
        source = 1
        [REDACTED]s = list(nx.[REDACTED]s(G, source))
        assert [REDACTED]s == [(5, 6)]

    def test_barbell_graph(self):
        # The (3, 0) barbell graph has two triangles joined by a single edge.
        G = nx.barbell_graph(3, 0)
        source = 0
        [REDACTED]s = list(nx.[REDACTED]s(G, source))
        assert [REDACTED]s == [(2, 3)]

    def test_multiedge_[REDACTED](self):
        edges = [
            (0, 1),
            (0, 2),
            (1, 2),
            (1, 2),
            (2, 3),
            (3, 4),
            (3, 4),
        ]
        G = nx.MultiGraph(edges)
        assert list(nx.[REDACTED]s(G)) == [(2, 3)]


class TestHasBridges:
    """Unit tests for the has [REDACTED]s function."""

    def test_single_[REDACTED](self):
        edges = [
            # DFS tree edges.
            (1, 2),
            (2, 3),
            (3, 4),
            (3, 5),
            (5, 6),  # The only [REDACTED] edge
            (6, 7),
            (7, 8),
            (5, 9),
            (9, 10),
            # Nontree edges.
            (1, 3),
            (1, 4),
            (2, 5),
            (5, 10),
            (6, 8),
        ]
        G = nx.Graph(edges)
        assert nx.has_[REDACTED]s(G)  # Default root
        assert nx.has_[REDACTED]s(G, root=1)  # arbitrary root in G

    def test_has_[REDACTED]s_raises_root_not_in_G(self):
        G = nx.Graph()
        G.add_nodes_from([1, 2, 3])
        with pytest.raises(nx.NodeNotFound):
            nx.has_[REDACTED]s(G, root=6)

    def test_multiedge_[REDACTED](self):
        edges = [
            (0, 1),
            (0, 2),
            (1, 2),
            (1, 2),
            (2, 3),
            (3, 4),
            (3, 4),
        ]
        G = nx.MultiGraph(edges)
        assert nx.has_[REDACTED]s(G)
        # Make every edge a multiedge
        G.add_edges_from([(0, 1), (0, 2), (2, 3)])
        assert not nx.has_[REDACTED]s(G)

    def test_[REDACTED]s_multiple_components(self):
        G = nx.Graph()
        nx.add_path(G, [0, 1, 2])  # One connected component
        nx.add_path(G, [4, 5, 6])  # Another connected component
        assert list(nx.[REDACTED]s(G, root=4)) == [(4, 5), (5, 6)]


class TestLocalBridges:
    """Unit tests for the local_[REDACTED] function."""

    @classmethod
    def setup_class(cls):
        cls.BB = nx.barbell_graph(4, 0)
        cls.square = nx.cycle_graph(4)
        cls.tri = nx.cycle_graph(3)

    def test_nospan(self):
        expected = {(3, 4), (4, 3)}
        assert next(nx.local_[REDACTED]s(self.BB, with_span=False)) in expected
        assert set(nx.local_[REDACTED]s(self.square, with_span=False)) == self.square.edges
        assert list(nx.local_[REDACTED]s(self.tri, with_span=False)) == []

    def test_no_weight(self):
        inf = float("inf")
        expected = {(3, 4, inf), (4, 3, inf)}
        assert next(nx.local_[REDACTED]s(self.BB)) in expected
        expected = {(u, v, 3) for u, v in self.square.edges}
        assert set(nx.local_[REDACTED]s(self.square)) == expected
        assert list(nx.local_[REDACTED]s(self.tri)) == []

    def test_weight(self):
        inf = float("inf")
        G = self.square.copy()

        G.edges[1, 2]["weight"] = 2
        expected = {(u, v, 5 - wt) for u, v, wt in G.edges(data="weight", default=1)}
        assert set(nx.local_[REDACTED]s(G, weight="weight")) == expected

        expected = {(u, v, 6) for u, v in G.edges}
        lb = nx.local_[REDACTED]s(G, weight=lambda u, v, d: 2)
        assert set(lb) == expected
