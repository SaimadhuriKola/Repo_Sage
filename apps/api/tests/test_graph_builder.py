"""Unit tests for graph PageRank and related-file traversal."""

import networkx as nx

from app.services.graph.graph_builder import compute_pagerank, get_related_files


def _graph() -> nx.DiGraph:
    g = nx.DiGraph()
    g.add_edge("a.py", "b.py", weight=1.0)
    g.add_edge("b.py", "c.py", weight=0.9)
    g.add_edge("a.py", "c.py", weight=0.8)
    return g


class TestComputePagerank:
    def test_empty_graph(self):
        assert compute_pagerank(nx.DiGraph()) == {}

    def test_scores_normalized_to_unit_range(self):
        scores = compute_pagerank(_graph())
        assert set(scores) == {"a.py", "b.py", "c.py"}
        assert min(scores.values()) >= 0.0
        assert max(scores.values()) <= 1.0

    def test_hub_node_more_important(self):
        # c.py has the most incoming edges, so it should score highest.
        scores = compute_pagerank(_graph())
        assert scores["c.py"] == max(scores.values())

    def test_single_node_uniform(self):
        g = nx.DiGraph()
        g.add_node("only.py")
        scores = compute_pagerank(g)
        assert scores == {"only.py": 0.5}


class TestGetRelatedFiles:
    def test_empty_inputs(self):
        assert get_related_files(nx.DiGraph(), []) == []
        assert get_related_files(_graph(), []) == []

    def test_one_hop_neighbors(self):
        related = get_related_files(_graph(), ["a.py"], hops=1)
        assert "b.py" in related
        assert "c.py" in related
        assert "a.py" not in related  # seeds excluded

    def test_bidirectional_traversal(self):
        # c.py has only incoming edges; related files come from predecessors.
        related = get_related_files(_graph(), ["c.py"], hops=1)
        assert "a.py" in related or "b.py" in related

    def test_seed_not_in_graph(self):
        assert get_related_files(_graph(), ["missing.py"]) == []

    def test_respects_max_results(self):
        g = nx.DiGraph()
        for i in range(30):
            g.add_edge("root.py", f"f{i}.py")
        related = get_related_files(g, ["root.py"], hops=1, max_results=5)
        assert len(related) == 5

    def test_zero_hops(self):
        assert get_related_files(_graph(), ["a.py"], hops=0) == []
