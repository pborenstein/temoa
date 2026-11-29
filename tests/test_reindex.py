"""Incremental reindex with chunked notes: no stale entries, chunking kept.

Before 2026-11-28 the merge assumed one index entry per note, so a deleted
chunked note left all but one chunk behind and a modified one kept its old
chunks; and incremental reindex never chunked.
"""
import json
import os
import time

import pytest
from click.testing import CliRunner

from temoa.cli import main

LONG = " ".join(f"Paragraph {i} about medieval bookbinding and paper sizing." for i in range(120))  # ~7 KB


def entries(storage, path):
    meta = json.load(open(storage / "metadata.json"))
    return [m for m in meta if m["relative_path"] == path]


def touch_later(path, seconds=10):
    t = time.time() + seconds
    os.utime(path, (t, t))


@pytest.fixture
def chunked_vault(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "long.md").write_text(f"---\ntype: note\n---\n\n{LONG}\n")
    for i in range(5):
        (vault / f"short{i}.md").write_text(f"---\ntype: note\n---\n\nShort note {i} about gardens.\n")
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({
        "vault_path": str(vault), "index_path": None, "default_model": "all-MiniLM-L6-v2",
        "index": {"enable_chunking": True},
        "search": {"default_limit": 10}, "server": {"host": "127.0.0.1", "port": 8080},
    }))
    monkeypatch.setenv("TEMOA_CONFIG_PATH", str(cfg))
    result = CliRunner().invoke(main, ["index"])
    assert result.exit_code == 0, result.output
    return vault, vault / ".temoa"


def reindex(*args):
    result = CliRunner().invoke(main, ["reindex", *args])
    assert result.exit_code == 0, result.output
    return result


def test_full_index_chunks_long_note(chunked_vault):
    vault, storage = chunked_vault
    chunks = entries(storage, "long.md")
    assert len(chunks) > 1
    assert all(c["is_chunk"] for c in chunks)
    assert len(entries(storage, "short0.md")) == 1


def test_modified_chunked_note_replaces_all_its_chunks(chunked_vault):
    vault, storage = chunked_vault
    (vault / "long.md").write_text("---\ntype: note\n---\n\n" + LONG.replace("bookbinding", "letterpress") + "\n")
    touch_later(vault / "long.md")
    reindex()
    chunks = entries(storage, "long.md")
    assert len(chunks) > 1 and all(c["is_chunk"] for c in chunks)
    assert len(chunks) == chunks[0]["chunk_total"]                  # no stale extras
    assert sorted(c["chunk_index"] for c in chunks) == list(range(len(chunks)))
    total = len(json.load(open(storage / "metadata.json")))
    assert total == len(chunks) + 5


def test_deleted_chunked_note_leaves_no_entries(chunked_vault):
    vault, storage = chunked_vault
    (vault / "long.md").unlink()
    reindex()
    assert entries(storage, "long.md") == []
    assert len(json.load(open(storage / "metadata.json"))) == 5


def test_new_long_note_is_chunked_incrementally(chunked_vault):
    vault, storage = chunked_vault
    (vault / "another.md").write_text(f"---\ntype: note\n---\n\n{LONG}\n")
    reindex()
    assert len(entries(storage, "another.md")) > 1


def test_no_chunking_replaces_chunks_with_one_entry(chunked_vault):
    vault, storage = chunked_vault
    (vault / "long.md").write_text("---\ntype: note\n---\n\n" + LONG + " Edited.\n")
    touch_later(vault / "long.md")
    reindex("--no-chunking")
    assert len(entries(storage, "long.md")) == 1
    assert len(json.load(open(storage / "metadata.json"))) == 6


def test_embeddings_and_metadata_stay_aligned(chunked_vault):
    import numpy as np
    vault, storage = chunked_vault
    (vault / "short0.md").unlink()
    (vault / "long.md").write_text("---\ntype: note\n---\n\n" + LONG + " More.\n")
    touch_later(vault / "long.md")
    (vault / "new.md").write_text("A new short note.\n")
    reindex()
    emb = np.load(storage / "embeddings.npy")
    meta = json.load(open(storage / "metadata.json"))
    assert len(emb) == len(meta)
