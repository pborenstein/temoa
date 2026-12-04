"""A long-lived process picks up a reindex done by another process (DEC-105).

BM25Index keeps its index in memory and reloads when its files change. Since
2026-12-04 EmbeddingStore does the same for embeddings.npy and metadata.json:
the index is read once and served from memory until its files change.
"""
import json
import pickle

import pytest
from click.testing import CliRunner

from temoa.bm25_index import BM25Index
from temoa.cli import main


FILLER = ["birch", "cedar", "maple", "oak", "willow", "aspen"]


def docs(*words):
    """Documents for the given words plus filler, so each word is rare enough
    to get a positive BM25 IDF (in a two-document corpus it scores 0)."""
    return [{"relative_path": f"{w}.md", "title": w, "content": f"note about {w}"}
            for w in (*words, *FILLER)]


def build(storage_dir, documents):
    index = BM25Index(storage_dir)
    index.build(documents)
    return index


def found(index, query):
    return [r["relative_path"] for r in index.search(query)]


def test_reloads_after_another_process_reindexes(tmp_path):
    build(tmp_path, docs("apple", "pear"))
    server_side = BM25Index(tmp_path)
    assert found(server_side, "apple") == ["apple.md"]

    build(tmp_path, docs("apple", "pear", "quince"))  # the cron reindex
    assert found(server_side, "quince") == ["quince.md"]


def test_no_reload_when_unchanged(tmp_path, monkeypatch):
    build(tmp_path, docs("apple", "pear"))
    index = BM25Index(tmp_path)
    assert index.load()
    monkeypatch.setattr(index, "load", lambda: pytest.fail("reloaded an unchanged index"))
    assert not index.reload_if_changed()
    assert found(index, "apple") == ["apple.md"]


def test_own_save_does_not_trigger_reload(tmp_path, monkeypatch):
    index = build(tmp_path, docs("apple", "pear"))
    monkeypatch.setattr(index, "load", lambda: pytest.fail("reloaded its own save"))
    assert not index.reload_if_changed()


def test_mismatched_files_keep_current_index(tmp_path):
    build(tmp_path, docs("apple", "pear"))
    index = BM25Index(tmp_path)
    assert found(index, "apple") == ["apple.md"]

    # simulate a reindex caught between its two writes: new index, old metadata
    newer = BM25Index(tmp_path / "newer")
    newer.build(docs("apple", "pear", "quince"))
    (tmp_path / "bm25_index.pkl").write_bytes((tmp_path / "newer" / "bm25_index.pkl").read_bytes())

    assert not index.reload_if_changed()
    assert found(index, "apple") == ["apple.md"]
    assert len(index.documents) == 2 + len(FILLER)


def test_save_leaves_no_temp_files(tmp_path):
    build(tmp_path, docs("apple"))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bm25_index.pkl", "bm25_metadata.pkl"]


# --------------------------------------------------------------------------- #
# End to end: running server, CLI reindex, server sees the new note
# --------------------------------------------------------------------------- #

@pytest.fixture
def small_vault(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "orchard.md").write_text("---\ntype: note\n---\n\nApples and pears in the orchard.\n")
    (vault / "kitchen.md").write_text("---\ntype: note\n---\n\nBread and soup in the kitchen.\n")
    config = tmp_path / "config.json"
    config.write_text(json.dumps({
        "vault_path": str(vault),
        "index_path": None,
        "default_model": "all-MiniLM-L6-v2",
        "search": {"hybrid_enabled": False, "default_limit": 10},
        "server": {"host": "127.0.0.1", "port": 8080},
    }))
    monkeypatch.setenv("TEMOA_CONFIG_PATH", str(config))
    result = CliRunner().invoke(main, ["index"])
    assert result.exit_code == 0, result.output
    return vault


def test_server_sees_cli_reindex(small_vault):
    from fastapi.testclient import TestClient
    from temoa.server import app

    def server_paths(client, q, **params):
        resp = client.get("/search", params={"q": q, "rerank": "false", "min_score": 0, **params})
        assert resp.status_code == 200, resp.text
        return [r["relative_path"] for r in resp.json()["results"]]

    with TestClient(app) as client:
        assert server_paths(client, "quince", bm25_only="true") == []

        (small_vault / "quince.md").write_text("---\ntype: note\n---\n\nQuince jelly recipe.\n")
        result = CliRunner().invoke(main, ["reindex"])
        assert result.exit_code == 0, result.output

        assert server_paths(client, "quince", bm25_only="true") == ["quince.md"]
        assert "quince.md" in server_paths(client, "quince jelly", hybrid="true")
        assert "quince.md" in server_paths(client, "quince jelly")


# --------------------------------------------------------------------------- #
# Embeddings: read once, served from memory until the files change
# --------------------------------------------------------------------------- #

def write_index(storage_dir, paths):
    """Save a small index with one distinct embedding per path; return its store."""
    import numpy as np
    from temoa.engine.store import EmbeddingStore

    store = EmbeddingStore(storage_dir)
    metadata = [{"relative_path": p, "content_length": 10} for p in paths]
    store.save_embeddings(np.eye(len(paths), dtype=np.float32), metadata, {"model_name": "test"})
    return store


def loaded_paths(store):
    _, metadata, _ = store.load_embeddings()
    return [m["relative_path"] for m in metadata]


def test_embeddings_read_once_while_unchanged(tmp_path, monkeypatch):
    store = write_index(tmp_path, ["apple.md", "pear.md"])
    assert loaded_paths(store) == ["apple.md", "pear.md"]

    monkeypatch.setattr(store, "_read_index", lambda: pytest.fail("reread an unchanged index"))
    assert loaded_paths(store) == ["apple.md", "pear.md"]


def test_embeddings_reload_after_another_process_reindexes(tmp_path):
    server_side = write_index(tmp_path, ["apple.md", "pear.md"])
    assert loaded_paths(server_side) == ["apple.md", "pear.md"]

    write_index(tmp_path, ["apple.md", "pear.md", "quince.md"])  # the cron reindex
    assert loaded_paths(server_side) == ["apple.md", "pear.md", "quince.md"]


def test_own_save_is_read_back_from_disk(tmp_path):
    """What load returns is what is on disk, never the objects that were saved:
    the tuple is a list after the round trip through JSON."""
    import numpy as np

    store = write_index(tmp_path, ["apple.md"])
    assert loaded_paths(store) == ["apple.md"]

    store.save_embeddings(np.eye(2, dtype=np.float32),
                          [{"relative_path": "pear.md", "tags": ("fruit", "round")},
                           {"relative_path": "plum.md", "tags": ()}],
                          {"model_name": "test"})
    _, metadata, _ = store.load_embeddings()
    assert [m["relative_path"] for m in metadata] == ["pear.md", "plum.md"]
    assert metadata[0]["tags"] == ["fruit", "round"]


def test_mismatched_embedding_files_keep_current_index(tmp_path):
    server_side = write_index(tmp_path, ["apple.md", "pear.md"])
    assert loaded_paths(server_side) == ["apple.md", "pear.md"]

    # simulate a reindex caught between its writes: new embeddings, old metadata
    newer = write_index(tmp_path / "newer", ["apple.md", "pear.md", "quince.md"])
    (tmp_path / "embeddings.npy").write_bytes((tmp_path / "newer" / "embeddings.npy").read_bytes())
    assert loaded_paths(server_side) == ["apple.md", "pear.md"]

    # once the reindex finishes, the new index is picked up
    for name in ("metadata.json", "index.json"):
        (tmp_path / name).write_bytes((tmp_path / "newer" / name).read_bytes())
    assert loaded_paths(server_side) == ["apple.md", "pear.md", "quince.md"]


def test_index_rewritten_while_loading_is_not_served(tmp_path, monkeypatch):
    """The search that overlaps the end of a reindex keeps the old index."""
    store = write_index(tmp_path, ["apple.md"])
    assert loaded_paths(store) == ["apple.md"]
    write_index(tmp_path, ["apple.md", "pear.md"])  # a reindex landed between searches

    real_load = json.load
    landed = []

    def load_as_another_reindex_lands(f, *args, **kwargs):
        data = real_load(f, *args, **kwargs)
        if not landed:  # right after the metadata has been read
            landed.append(True)
            write_index(tmp_path, ["apple.md", "pear.md", "plum.md"])
        return data

    with monkeypatch.context() as m:
        m.setattr(json, "load", load_as_another_reindex_lands)
        assert loaded_paths(store) == ["apple.md"]

    assert loaded_paths(store) == ["apple.md", "pear.md", "plum.md"]


def test_missing_files_clear_the_cached_index(tmp_path):
    store = write_index(tmp_path, ["apple.md"])
    assert loaded_paths(store) == ["apple.md"]

    for name in ("embeddings.npy", "metadata.json", "index.json"):
        (tmp_path / name).unlink()
    assert store.load_embeddings() == (None, None, None)

    write_index(tmp_path, ["pear.md"])
    assert loaded_paths(store) == ["pear.md"]


def test_search_results_do_not_write_into_the_cached_index(tmp_path):
    import numpy as np
    from unittest.mock import MagicMock
    from temoa.engine.pipeline import EmbeddingPipeline

    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "apple.md").write_text("About apples.\n")
    pipe = EmbeddingPipeline(vault_root=vault, storage_dir=tmp_path / "storage")
    write_index(tmp_path / "storage", ["apple.md"])
    pipe.engine.embed_text = MagicMock(return_value=np.array([1.0], dtype=np.float32))

    (result,) = pipe.find_similar("apple", top_k=1)
    result["description"] = "changed"
    del result["content_length"]

    assert pipe.store.load_embeddings()[1][0] == {"relative_path": "apple.md", "content_length": 10}
