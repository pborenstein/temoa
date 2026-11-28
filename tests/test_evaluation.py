"""Metrics for temoa eval (src/temoa/evaluation.py)."""
import pytest

from temoa.evaluation import ConfigScore, EvalConfig, score_query


def test_recall_and_rr():
    q = score_query(1, "q", ["a", "b", "c", "d"], relevant={"c", "x"}, irrelevant=set())
    assert q.ranks == {"c": 3, "x": None}
    assert q.recall == 0.5
    assert q.rr == pytest.approx(1 / 3)
    assert q.flooded is None


def test_only_top_k_counts():
    returned = [f"p{i}" for i in range(15)]
    q = score_query(1, "q", returned, relevant={"p12"}, irrelevant=set(), k=10)
    assert q.ranks == {"p12": None} and q.recall == 0 and q.rr == 0


def test_flood():
    flooded = score_query(1, "q", ["a", "b", "c", "d"], relevant={"d"}, irrelevant={"a", "b", "c"})
    assert flooded.flooded is True
    partly = score_query(2, "q", ["a", "d", "c"], relevant={"d"}, irrelevant={"a", "c"})
    assert partly.flooded is False


def test_config_averages_skip_searches_without_relevant_paths():
    cs = ConfigScore(EvalConfig())
    cs.queries = [
        score_query(1, "q1", ["a"], relevant={"a"}, irrelevant=set()),          # recall 1, rr 1
        score_query(2, "q2", ["b", "a"], relevant={"a", "z"}, irrelevant=set()),  # recall .5, rr .5
        score_query(3, "q3", ["x", "y", "w"], relevant=set(), irrelevant={"x", "y", "w"}),  # flood only
    ]
    assert cs.n == 2
    assert cs.recall == pytest.approx(0.75)
    assert cs.mrr == pytest.approx(0.75)
    assert cs.flood_counted == 1 and cs.flood_rate == 1.0


def test_labels():
    assert EvalConfig("hybrid", 0, rerank=False).label() == "hybrid pool=0 no-rerank"
    assert EvalConfig().label() == "semantic pool=config"
