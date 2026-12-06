"""Query filters run on index metadata before retrieval (DEC-116)."""
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from temoa.search_core import SearchOptions, run_search
from temoa.server_filters import has_filters, prefilter_paths

META = [
    {"relative_path": "Daily/2026-12-01.md", "frontmatter": {"type": "daily", "tags": ["journal"]}},
    {"relative_path": "L/Gleanings/abc.md", "frontmatter": {"type": "gleaning", "tags": ["ai"], "author": "[[Ed]]"}},
    {"relative_path": "L/Gleanings/abc.md", "frontmatter": {"type": "gleaning", "tags": ["ai"], "author": "[[Ed]]"},
     "is_chunk": True},
    {"relative_path": "Reference/rare.md", "frontmatter": {"type": "rare", "tags": ["x"]}},
    {"relative_path": "notes/plain.txt", "frontmatter": {}},
]


def opts(**kw):
    return SearchOptions(limit=5, rerank=False, time_boost=False, **kw)


def test_no_filters():
    assert not has_filters(opts())
    assert has_filters(opts(exclude_types=["daily"]))


def test_each_note_once():
    assert prefilter_paths(META, opts(include_tags=["ai"])) == ["L/Gleanings/abc.md"]


def test_rules_match_post_filters():
    assert prefilter_paths(META, opts(include_types=["rare"])) == ["Reference/rare.md"]
    assert "Daily/2026-12-01.md" not in prefilter_paths(META, opts(exclude_types=["daily"]))
    assert prefilter_paths(META, opts(include_props=[{"prop": "author", "value": "[[Ed]]"}])) == ["L/Gleanings/abc.md"]
    assert prefilter_paths(META, opts(include_paths=["Reference/"])) == ["Reference/rare.md"]


def test_txt_notes_included():
    # the old vault walk globbed *.md only
    assert prefilter_paths(META, opts(include_files=["plain"])) == ["notes/plain.txt"]


class FilteringClient:
    model_name = "m"

    def __init__(self):
        self.pipeline = SimpleNamespace(store=SimpleNamespace(load_embeddings=lambda: (None, META, None)))
        self.file_filter = "unset"

    def search(self, query, limit, file_filter=None):
        self.file_filter = file_filter
        return {"results": []}

    def bm25_search(self, query, limit, file_filter=None):
        self.file_filter = file_filter
        return {"results": []}


def cfg():
    return SimpleNamespace(_config={"search": {}}, default_model="m")


def test_run_search_passes_prefiltered_paths():
    client = FilteringClient()
    run_search(client, "q", opts(include_types=["rare"]), config=cfg(), vault_path=Path("/v"), vault_name="v")
    assert client.file_filter == ["Reference/rare.md"]


def test_bm25_only_is_filtered_too():
    client = FilteringClient()
    run_search(client, "q", opts(bm25_only=True, include_tags=["journal"]), config=cfg(),
               vault_path=Path("/v"), vault_name="v")
    assert client.file_filter == ["Daily/2026-12-01.md"]


def test_no_filter_no_prefilter():
    client = FilteringClient()
    run_search(client, "q", opts(), config=cfg(), vault_path=Path("/v"), vault_name="v")
    assert client.file_filter is None


def test_find_similar_masks_rows(tmp_path):
    from temoa.engine.pipeline import EmbeddingPipeline

    p = EmbeddingPipeline.__new__(EmbeddingPipeline)
    emb = np.array([[1.0, 0.0], [0.9, 0.1], [0.0, 1.0]], dtype=np.float32)
    meta = [{"relative_path": "a.md"}, {"relative_path": "b.md"}, {"relative_path": "c.md"}]
    p.store = SimpleNamespace(load_embeddings=lambda: (emb, meta, {}))
    p.engine = SimpleNamespace(
        embed_text=lambda q: np.array([1.0, 0.0], dtype=np.float32),
        similarities=lambda q, e: e @ q,
    )
    got = [r["relative_path"] for r in p.find_similar("q", top_k=5, file_filter=["b.md", "c.md"])]
    assert got == ["b.md", "c.md"]
    assert p.find_similar("q", file_filter=["zzz.md"]) == []
    assert emb.shape == (3, 2)  # not copied or changed


HIDDEN_META = META + [
    {"relative_path": "old/gone.md", "frontmatter": {"type": "rare", "status": "inactive"}},
    {"relative_path": "old/secret.md", "frontmatter": {"status": "hidden"}},
    {"relative_path": "old/fine.md", "frontmatter": {"status": "archived"}},
]


def test_hidden_notes_leave_every_pool():
    unfiltered = prefilter_paths(HIDDEN_META, opts())
    assert "old/gone.md" not in unfiltered and "old/secret.md" not in unfiltered
    assert "old/fine.md" in unfiltered and "notes/plain.txt" in unfiltered
    assert prefilter_paths(HIDDEN_META, opts(include_types=["rare"])) == ["Reference/rare.md"]


def test_no_hidden_notes_no_restriction():
    assert prefilter_paths(META, opts()) is None
