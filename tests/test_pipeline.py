"""Unit tests for the composable search pipeline (src/temoa/pipeline.py).

These exercise the Stage/Pipeline abstraction and the pure post-retrieval
stages with fixture result dicts — no config, vault, index, or model required,
so they run in any environment.
"""

import pytest

from temoa.pipeline import (
    Pipeline,
    RerankStage,
    SearchContext,
    ScoreFilterStage,
    StatusFilterStage,
    TimeBoostStage,
    LimitStage,
    QueryFilterStage,
    default_pipeline,
)


# --------------------------------------------------------------------------- #
# ScoreFilterStage
# --------------------------------------------------------------------------- #

def _results(*scores):
    return [{"relative_path": f"n{i}.md", "similarity_score": s} for i, s in enumerate(scores)]


def test_score_filter_semantic_mode_drops_below_threshold():
    ctx = SearchContext(query="q", search_mode="semantic", params={"min_score": 0.3})
    ctx.results = _results(0.5, 0.2, 0.31, 0.29)
    ScoreFilterStage().run(ctx)
    assert [r["similarity_score"] for r in ctx.results] == [0.5, 0.31]
    assert ctx.meta["score_removed"] == 2


def test_score_filter_skipped_in_hybrid_mode():
    stage = ScoreFilterStage()
    ctx = SearchContext(query="q", search_mode="hybrid")
    assert stage.applies(ctx) is False


def test_score_filter_uses_param_over_default():
    ctx = SearchContext(query="q", search_mode="semantic", params={"min_score": 0.4})
    ctx.results = _results(0.5, 0.35)
    ScoreFilterStage(min_score=0.1).run(ctx)
    assert len(ctx.results) == 1  # param 0.4 wins over constructor default 0.1


# --------------------------------------------------------------------------- #
# StatusFilterStage
# --------------------------------------------------------------------------- #

def test_status_filter_removes_inactive_and_hidden():
    ctx = SearchContext(query="q")
    ctx.results = [
        {"title": "a", "frontmatter": {"status": "active"}},
        {"title": "b", "frontmatter": {"status": "inactive"}},
        {"title": "c", "frontmatter": {"status": "hidden"}},
        {"title": "d", "frontmatter": {}},          # no status -> active
        {"title": "e"},                              # no frontmatter -> fail open
    ]
    StatusFilterStage().run(ctx)
    assert [r["title"] for r in ctx.results] == ["a", "d", "e"]
    assert ctx.meta["status_removed"] == 2


# --------------------------------------------------------------------------- #
# Pipeline runner + gating + debug
# --------------------------------------------------------------------------- #

def test_pipeline_runs_stages_in_order_and_gates_with_applies():
    ctx = SearchContext(query="q", search_mode="hybrid", limit=2,
                        params={"rerank": False})  # rerank=False so LimitStage fires
    ctx.results = [
        {"title": "a", "similarity_score": 0.9, "frontmatter": {"status": "active"}},
        {"title": "b", "similarity_score": 0.1, "frontmatter": {"status": "inactive"}},
        {"title": "c", "similarity_score": 0.8, "frontmatter": {"status": "active"}},
        {"title": "d", "similarity_score": 0.7, "frontmatter": {"status": "active"}},
    ]
    pipe = Pipeline([ScoreFilterStage(), StatusFilterStage(), LimitStage()])
    pipe.run(ctx)
    # ScoreFilter skipped (hybrid); StatusFilter drops "b"; Limit keeps 2 of (a, c, d)
    assert [r["title"] for r in ctx.results] == ["a", "c"]


def test_pipeline_debug_capture_records_each_applied_stage():
    ctx = SearchContext(query="q", search_mode="semantic", limit=10,
                        params={"min_score": 0.3, "pipeline_debug": True})
    ctx.results = _results(0.5, 0.1)
    Pipeline([ScoreFilterStage(), StatusFilterStage()]).run(ctx)
    names = [s["stage"] for s in ctx.stages_debug]
    assert names == ["score_filter", "status_filter"]
    assert all("elapsed_ms" in s for s in ctx.stages_debug)


def test_context_defaults_original_query_to_query():
    ctx = SearchContext(query="hello")
    assert ctx.original_query == "hello"


# --------------------------------------------------------------------------- #
# RerankStage (stub reranker via services dict)
# --------------------------------------------------------------------------- #

class _StubReranker:
    """Reverses result order — detectable without a real cross-encoder."""
    def rerank(self, query, results, top_k, rerank_top_n):
        return list(reversed(results))[:top_k]


def test_rerank_stage_reorders_without_truncating():
    # truncation is LimitStage's job, after time boost
    ctx = SearchContext(query="q", limit=2, params={"rerank": True},
                        services={"reranker": _StubReranker()})
    ctx.results = [{"title": str(i)} for i in range(4)]
    RerankStage().run(ctx)
    assert [r["title"] for r in ctx.results] == ["3", "2", "1", "0"]


def test_rerank_stage_skipped_when_param_false():
    ctx = SearchContext(query="q", params={"rerank": False})
    ctx.results = [{"title": "x"}]
    assert RerankStage().applies(ctx) is False


def test_rerank_stage_skipped_when_no_results():
    ctx = SearchContext(query="q", params={"rerank": True})
    assert RerankStage().applies(ctx) is False


def test_rerank_stage_noop_when_service_missing():
    ctx = SearchContext(query="q", limit=5, params={"rerank": True})
    ctx.results = [{"title": "a"}]
    RerankStage().run(ctx)
    assert ctx.results == [{"title": "a"}]  # unchanged


# --------------------------------------------------------------------------- #
# TimeBoostStage (stub scorer via services dict)
# --------------------------------------------------------------------------- #

class _StubScorer:
    """Adds a fixed time_boost field so we can assert the stage ran."""
    def apply_boost(self, results, vault_path):
        for r in results:
            r["time_boost"] = 0.1
        return results


def test_time_boost_stage_applies_scorer():
    ctx = SearchContext(query="q", params={"time_boost": True},
                        services={"time_scorer": _StubScorer()})
    ctx.results = [{"title": "a"}]
    TimeBoostStage().run(ctx)
    assert ctx.results[0]["time_boost"] == 0.1


def test_time_boost_stage_skipped_when_param_false():
    ctx = SearchContext(query="q", params={"time_boost": False})
    ctx.results = [{"title": "a"}]
    assert TimeBoostStage().applies(ctx) is False


def test_time_boost_stage_noop_when_service_missing():
    ctx = SearchContext(query="q", params={"time_boost": True})
    ctx.results = [{"title": "a"}]
    TimeBoostStage().run(ctx)
    assert "time_boost" not in ctx.results[0]


# --------------------------------------------------------------------------- #
# LimitStage — always last, whether or not results were reranked
# --------------------------------------------------------------------------- #

def test_limit_stage_applies_when_rerank_true():
    ctx = SearchContext(query="q", limit=1, params={"rerank": True})
    ctx.results = [{"title": str(i)} for i in range(5)]
    assert LimitStage().applies(ctx) is True


def test_limit_stage_fires_when_rerank_false():
    ctx = SearchContext(query="q", limit=2, params={"rerank": False})
    ctx.results = [{"title": str(i)} for i in range(5)]
    LimitStage().run(ctx)
    assert len(ctx.results) == 2


# --------------------------------------------------------------------------- #
# QueryFilterStage — skips when no filter params present
# --------------------------------------------------------------------------- #

def test_query_filter_skipped_when_no_params():
    ctx = SearchContext(query="q", params={})
    ctx.results = [{"title": "a"}]
    assert QueryFilterStage().applies(ctx) is False


# --------------------------------------------------------------------------- #
# default_pipeline factory
# --------------------------------------------------------------------------- #

def test_default_pipeline_contains_all_stages():
    pipe = default_pipeline()
    names = [s.name for s in pipe.stages]
    assert names == [
        "score_filter", "status_filter", "query_filter",
        "rerank", "time_boost", "blend", "limit",
    ]


def _blend_ctx(results, **params):
    return SearchContext(query="q", search_mode="hybrid", limit=2,
                         params={"rerank": True, **params}, results=results)


def test_blend_reorders_only_the_top_limit():
    """A strong fused rank lifts a note within the top limit; the note outside stays out."""
    from temoa.pipeline import BlendStage
    results = [
        {"relative_path": "a.md", "cross_encoder_score": 3.0, "rrf_score": 0.001},
        {"relative_path": "b.md", "cross_encoder_score": 2.8, "rrf_score": 0.030},
        {"relative_path": "c.md", "cross_encoder_score": -5.0, "rrf_score": 0.033},
    ]
    ctx = _blend_ctx(results)
    stage = BlendStage()
    assert stage.applies(ctx)
    stage.run(ctx)
    assert [r["relative_path"] for r in ctx.results] == ["b.md", "a.md", "c.md"]
    assert "blend_score" in ctx.results[0] and "blend_score" not in ctx.results[2]


def test_blend_skipped_for_semantic_off_or_without_rerank():
    from temoa.pipeline import BlendStage
    results = [{"relative_path": "a.md", "cross_encoder_score": 1.0, "rrf_score": 0.01}]
    assert not BlendStage().applies(_blend_ctx(results, rank_blend=0))
    assert not BlendStage().applies(_blend_ctx(results, rerank=False))
    semantic = SearchContext(query="q", search_mode="semantic", limit=2, params={"rerank": True},
                             results=[{"relative_path": "a.md", "cross_encoder_score": 1.0}])
    assert not BlendStage().applies(semantic)


def test_default_pipeline_end_to_end_semantic_no_services():
    """Full semantic run with no services — rerank/time_boost noop, limit applied."""
    ctx = SearchContext(query="q", search_mode="semantic", limit=2,
                        params={"min_score": 0.3, "rerank": False, "time_boost": False})
    ctx.results = [
        {"title": "a", "similarity_score": 0.8, "frontmatter": {"status": "active"}},
        {"title": "b", "similarity_score": 0.1, "frontmatter": {"status": "active"}},  # below threshold
        {"title": "c", "similarity_score": 0.7, "frontmatter": {"status": "inactive"}},  # filtered
        {"title": "d", "similarity_score": 0.6, "frontmatter": {"status": "active"}},
        {"title": "e", "similarity_score": 0.5, "frontmatter": {"status": "active"}},
    ]
    default_pipeline().run(ctx)
    # b removed by score, c by status; a + d kept (limit 2 from remaining a, d, e)
    assert [r["title"] for r in ctx.results] == ["a", "d"]


# --------------------------------------------------------------------------- #
# Final order: cross-encoder score with time boost applied (2026-11-28 fix)
# --------------------------------------------------------------------------- #

class _ScoreTable:
    """Fake reranker: assigns cross-encoder scores from a table, honoring top_k."""
    def __init__(self, scores):
        self.scores = scores
        self.calls = []

    def rerank(self, query, results, top_k, rerank_top_n):
        self.calls.append((top_k, rerank_top_n))
        cands = results[:rerank_top_n]
        for r in cands:
            r["cross_encoder_score"] = self.scores[r["relative_path"]]
        return sorted(cands, key=lambda r: r["cross_encoder_score"], reverse=True)[:top_k]


def _vault_with_ages(tmp_path, ages_days):
    import os
    import time as _time
    now = _time.time()
    for name, days in ages_days.items():
        f = tmp_path / name
        f.write_text("x")
        os.utime(f, (now - days * 86400, now - days * 86400))
    return tmp_path


def _rank(tmp_path, ce_scores, ages, limit, sims=None):
    from temoa.time_scoring import TimeAwareScorer
    vault = _vault_with_ages(tmp_path, ages)
    sims = sims or {p: 0.5 for p in ce_scores}
    ctx = SearchContext(
        query="q", vault_path=vault, limit=limit, search_mode="semantic",
        params={"min_score": 0.0, "rerank": True, "time_boost": True},
        services={"reranker": _ScoreTable(ce_scores),
                  "time_scorer": TimeAwareScorer(half_life_days=90, max_boost=0.2)},
        results=[{"relative_path": p, "similarity_score": sims[p]} for p in ce_scores],
    )
    default_pipeline().run(ctx)
    return ctx


def test_final_order_follows_cross_encoder_not_similarity(tmp_path):
    # similarity says c > b > a; the cross-encoder says a > b > c
    ce = {"a.md": 4.0, "b.md": 0.4, "c.md": -11.0}
    sims = {"a.md": 0.40, "b.md": 0.50, "c.md": 0.90}
    ctx = _rank(tmp_path, ce, {"a.md": 400, "b.md": 400, "c.md": 400}, limit=3, sims=sims)
    assert [r["relative_path"] for r in ctx.results] == ["a.md", "b.md", "c.md"]


def test_time_boost_is_additive_on_cross_encoder_logits(tmp_path):
    ctx = _rank(tmp_path, {"new.md": -5.0}, {"new.md": 0}, limit=1)
    r = ctx.results[0]
    assert r["original_cross_encoder_score"] == -5.0
    assert r["cross_encoder_score"] == pytest.approx(-5.0 + 0.2, abs=1e-3)  # raised, not lowered


def test_time_boost_breaks_near_ties_toward_recent(tmp_path):
    ce = {"old.md": -10.9, "new.md": -11.0}
    ctx = _rank(tmp_path, ce, {"old.md": 1000, "new.md": 0}, limit=2)
    assert [r["relative_path"] for r in ctx.results] == ["new.md", "old.md"]


def test_limit_applied_after_time_boost(tmp_path):
    # new.md is third by cross-encoder but recent enough to pass b.md
    ce = {"a.md": 2.0, "b.md": -3.05, "new.md": -3.1}
    ctx = _rank(tmp_path, ce, {"a.md": 1000, "b.md": 1000, "new.md": 0}, limit=2)
    assert [r["relative_path"] for r in ctx.results] == ["a.md", "new.md"]


def test_reranker_scores_at_least_limit_candidates(tmp_path):
    ce = {f"{i}.md": float(-i) for i in range(150)}
    ctx = _rank(tmp_path, ce, {p: 1000 for p in ce}, limit=120)
    assert len(ctx.results) == 120
    reranker = ctx.services["reranker"]
    assert reranker.calls == [(120, 120)]  # max(100, limit) of the 150 candidates


# --------------------------------------------------------------------------- #
# Rerank text: what the cross-encoder reads
# --------------------------------------------------------------------------- #

def test_note_text_for_rerank_reads_the_note(tmp_path):
    from temoa.pipeline import note_text_for_rerank
    (tmp_path / "n.md").write_text("---\ntype: note\ndescription: d\n---\n\nThe body text.\n")
    r = {"relative_path": "n.md", "title": "T", "description": "Short summary"}
    assert note_text_for_rerank(r, tmp_path) == "T. Short summary. The body text."


def test_note_text_for_rerank_truncates_and_survives_missing_file(tmp_path):
    from temoa.pipeline import note_text_for_rerank
    (tmp_path / "long.md").write_text("x" * 5000)
    assert len(note_text_for_rerank({"relative_path": "long.md", "title": "T"}, tmp_path, 300)) == 300
    assert note_text_for_rerank({"relative_path": "gone.md", "title": "T", "description": "D"}, tmp_path) == "T. D"


def test_vault_reader_compose_embedding_content(tmp_path):
    """Embedded content is description + cleaned body, and empty files stay empty."""
    from temoa.engine.vault_reader import VaultReader

    with_desc = tmp_path / "The Reinvention of the Jews.md"
    with_desc.write_text("---\ndescription: Historical essay\n---\n\nBody text here.\n")
    no_desc = tmp_path / "Plain Note.md"
    no_desc.write_text("Just the body.\n")
    empty = tmp_path / "empty.md"
    empty.write_text("---\ntype: note\n---\n\n   \n")

    reader = VaultReader(tmp_path)
    assert reader.read_file(with_desc).content == "Historical essay. Body text here."
    assert reader.read_file(no_desc).content == "Just the body."
    assert reader.read_file(empty).content == ""


class _TextRecorder:
    def __init__(self):
        self.texts = []

    def rerank(self, query, results, top_k, rerank_top_n):
        for r in results:
            self.texts.append(r.get("rerank_text"))
            r["cross_encoder_score"] = 0.0
        return results[:top_k]


@pytest.mark.parametrize("mode,expect_text", [("title", False), ("content", True)])
def test_rerank_stage_sets_text_only_in_content_mode(tmp_path, mode, expect_text):
    (tmp_path / "a.md").write_text("Body of a.")
    rec = _TextRecorder()
    ctx = SearchContext(query="q", vault_path=tmp_path, limit=5,
                        params={"rerank": True, "rerank_text": mode, "rerank_text_chars": 100},
                        services={"reranker": rec},
                        results=[{"relative_path": "a.md", "title": "A"}])
    RerankStage().run(ctx)
    assert (rec.texts[0] is not None) is expect_text
    if expect_text:
        assert rec.texts[0] == "A. Body of a."
