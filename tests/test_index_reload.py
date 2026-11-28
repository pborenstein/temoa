"""A long-lived process picks up a reindex done by another process (DEC-105).

Semantic search reads embeddings from disk on every query, so only the
in-memory BM25 index can go stale; BM25Index reloads when its files change.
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
