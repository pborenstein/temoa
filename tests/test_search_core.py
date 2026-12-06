"""run_search() retrieval sizing: the candidate pool."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from temoa.search_core import SearchOptions, candidate_pool, run_search


def cfg(search=None):
    return SimpleNamespace(_config={"search": search or {}}, default_model="m")


@pytest.mark.parametrize("limit,search,expected", [
    (5, {}, 15),                           # default: limit * 3
    (10, {}, 30),
    (5, {"candidate_pool": 100}, 100),     # a configured floor raises small pools
    (50, {"candidate_pool": 100}, 150),    # limit * 3 wins above the floor
    (20, {"candidate_pool": 30}, 60),
])
def test_candidate_pool(limit, search, expected):
    assert candidate_pool(cfg(search), limit) == expected


class RecordingClient:
    model_name = "m"

    def __init__(self):
        self.calls = []

    def search(self, query, limit, file_filter=None):
        self.calls.append(("search", limit))
        return {"results": []}

    def hybrid_search(self, query, limit, file_filter=None):
        self.calls.append(("hybrid", limit))
        return {"results": []}


@pytest.mark.parametrize("hybrid,kind", [(False, "search"), (True, "hybrid")])
def test_run_search_retrieves_the_pool(hybrid, kind):
    client = RecordingClient()
    run_search(client, "q", SearchOptions(limit=5, hybrid=hybrid, rerank=False, time_boost=False),
               config=cfg({"candidate_pool": 100}), vault_path=Path("/v"), vault_name="v")
    assert client.calls == [(kind, 100)]


def test_option_overrides_config_pool():
    client = RecordingClient()
    run_search(client, "q", SearchOptions(limit=5, rerank=False, time_boost=False, candidate_pool=0),
               config=cfg({"candidate_pool": 100}), vault_path=Path("/v"), vault_name="v")
    assert client.calls == [("search", 15)]


def test_output_drops_internal_text_fields(tmp_path):
    from temoa.search_core import SearchServices
    (tmp_path / "a.md").write_text("Body of a.")

    class OneResult(RecordingClient):
        def search(self, query, limit, file_filter=None):
            return {"results": [{"relative_path": "a.md", "title": "A", "similarity_score": 0.9,
                                 "content": "full text " * 100}]}

    class Reranker:
        def rerank(self, query, results, top_k, rerank_top_n):
            assert results[0]["rerank_text"].startswith("A. Body of a.")  # it did read the note
            for r in results:
                r["cross_encoder_score"] = 1.0
            return results

    outcome = run_search(OneResult(), "q", SearchOptions(limit=5, rerank_text="content", time_boost=False),
                         config=cfg(), vault_path=tmp_path, vault_name="v",
                         services=SearchServices(reranker=Reranker()))
    r = outcome.response["results"][0]
    assert "content" not in r and "rerank_text" not in r
    assert r["cross_encoder_score"] == 1.0


class Candidates(RecordingClient):
    """Three candidates; only b.md has a frontmatter description."""

    def search(self, query, limit, file_filter=None):
        return {"results": [
            {"relative_path": "a.md", "title": "A", "similarity_score": 0.9, "description": None},
            {"relative_path": "b.md", "title": "B", "similarity_score": 0.8, "description": "Curated."},
            {"relative_path": "c.md", "title": "C", "similarity_score": 0.7, "description": None},
        ]}


def test_descriptions_read_only_for_returned_notes(tmp_path, monkeypatch):
    """A snippet is read for each returned note without a frontmatter description, and no others."""
    from temoa.engine import pipeline as engine_pipeline
    (tmp_path / "a.md").write_text("Body of a, the first note.")
    (tmp_path / "c.md").write_text("Body of c.")
    reads = []
    real = engine_pipeline.read_description
    monkeypatch.setattr(engine_pipeline, "read_description",
                        lambda root, rel, *a: reads.append(rel) or real(root, rel, *a))

    outcome = run_search(Candidates(), "q", SearchOptions(limit=2, rerank=False, time_boost=False),
                         config=cfg(), vault_path=tmp_path, vault_name="v")
    got = {r["relative_path"]: r["description"] for r in outcome.response["results"]}
    assert got == {"a.md": "Body of a, the first note.", "b.md": "Curated."}
    assert reads == ["a.md"]


def test_content_rerank_fills_snippet_from_its_own_read(tmp_path):
    from temoa.search_core import SearchServices
    (tmp_path / "a.md").write_text("---\ntitle: A\n---\nThe **start** of a.")
    (tmp_path / "c.md").write_text("Body of c.")
    seen = {}

    class Reranker:
        def rerank(self, query, results, top_k, rerank_top_n):
            seen.update({r["relative_path"]: r["rerank_text"] for r in results})
            return results

    outcome = run_search(Candidates(), "q", SearchOptions(limit=3, rerank_text="content", time_boost=False),
                         config=cfg(), vault_path=tmp_path, vault_name="v",
                         services=SearchServices(reranker=Reranker()))
    assert seen["a.md"].startswith("A. The start of a.. ")  # title, snippet, raw body
    assert outcome.response["results"][0]["description"] == "The start of a."


class WeakMatch(RecordingClient):
    def search(self, query, limit, file_filter=None):
        return {"results": [{"relative_path": "a.md", "title": "A", "similarity_score": 0.1,
                             "description": "d"}]}


@pytest.mark.parametrize("extra,kept,reported", [
    ({}, 0, 0.3),                                         # unfiltered: default cutoff drops it
    ({"include_files": ["a"]}, 1, 0.0),                   # filtered: rank, don't drop
    ({"include_files": ["a"], "min_score": 0.3}, 0, 0.3), # an explicit cutoff still applies
])
def test_filtered_search_skips_default_min_score(tmp_path, extra, kept, reported):
    outcome = run_search(WeakMatch(), "q", SearchOptions(limit=5, rerank=False, time_boost=False, **extra),
                         config=cfg(), vault_path=tmp_path, vault_name="v")
    assert len(outcome.results) == kept
    assert outcome.response["min_score"] == reported
