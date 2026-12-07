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
from temoa.engine.store import read_metadata

LONG = " ".join(f"Paragraph {i} about medieval bookbinding and paper sizing." for i in range(120))  # ~7 KB


def entries(storage, path):
    meta = read_metadata(storage / "metadata.json")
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
    total = len(read_metadata(storage / "metadata.json"))
    assert total == len(chunks) + 5


def test_deleted_chunked_note_leaves_no_entries(chunked_vault):
    vault, storage = chunked_vault
    (vault / "long.md").unlink()
    reindex()
    assert entries(storage, "long.md") == []
    assert len(read_metadata(storage / "metadata.json")) == 5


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
    assert len(read_metadata(storage / "metadata.json")) == 6


def test_embeddings_and_metadata_stay_aligned(chunked_vault):
    import numpy as np
    vault, storage = chunked_vault
    (vault / "short0.md").unlink()
    (vault / "long.md").write_text("---\ntype: note\n---\n\n" + LONG + " More.\n")
    touch_later(vault / "long.md")
    (vault / "new.md").write_text("A new short note.\n")
    reindex()
    emb = np.load(storage / "embeddings.npy")
    meta = read_metadata(storage / "metadata.json")
    assert len(emb) == len(meta)


def test_bm25_uses_whole_files_in_both_full_and_incremental_index(chunked_vault):
    """Full index and incremental reindex both build whole-file BM25 (one doc per file)."""
    from temoa.bm25_index import BM25Index

    vault, storage = chunked_vault

    # Semantic index chunked long.md, so it has >6 entries
    assert len(entries(storage, "long.md")) > 1

    # Full index must still build whole-file BM25: 6 files = 6 BM25 documents
    bm25 = BM25Index(storage)
    assert bm25.exists()
    assert bm25.document_paths() == [
        "long.md", "short0.md", "short1.md", "short2.md", "short3.md", "short4.md"
    ]

    # Incremental reindex keeps the exact same whole-file BM25 granularity
    (vault / "short0.md").write_text("---\ntype: note\n---\n\nUpdated short note 0.\n")
    touch_later(vault / "short0.md")
    reindex()

    bm25_after = BM25Index(storage)
    assert bm25_after.document_paths() == [
        "long.md", "short0.md", "short1.md", "short2.md", "short3.md", "short4.md"
    ]


def test_semantic_candidate_pool_counts_notes_not_chunks(tmp_path):
    """find_similar returns top_k distinct notes even when one note has many top-scoring chunks."""
    import numpy as np
    from unittest.mock import MagicMock
    from temoa.synthesis import SynthesisClient

    vault = tmp_path / "vault"
    storage = tmp_path / "storage"
    vault.mkdir()
    for name in ("big.md", "other1.md", "other2.md", "other3.md"):
        (vault / name).write_text(f"Content of {name}\n")

    pipe = SynthesisClient(vault, "all-MiniLM-L6-v2", storage_dir=storage)
    # 5 chunks of big.md score highest, followed by 3 distinct notes
    embeddings = np.array([
        [1.00, 0.00],  # big.md chunk 0 (best chunk for big.md: sim 1.0)
        [0.99, 0.14],  # big.md chunk 1
        [0.98, 0.20],  # big.md chunk 2
        [0.97, 0.24],  # big.md chunk 3
        [0.96, 0.28],  # big.md chunk 4
        [0.80, 0.60],  # other1.md (sim 0.8)
        [0.60, 0.80],  # other2.md (sim 0.6)
        [0.40, 0.92],  # other3.md (sim ~0.4)
    ], dtype=np.float32)
    metadata = [
        {"relative_path": "big.md", "title": "Big", "is_chunk": True, "chunk_index": i, "chunk_total": 5}
        for i in range(5)
    ] + [
        {"relative_path": "other1.md", "title": "Other 1", "is_chunk": False},
        {"relative_path": "other2.md", "title": "Other 2", "is_chunk": False},
        {"relative_path": "other3.md", "title": "Other 3", "is_chunk": False},
    ]

    pipe.store.load_embeddings = MagicMock(return_value=(embeddings, metadata, {}))
    pipe.engine.embed_text = MagicMock(return_value=np.array([1.0, 0.0], dtype=np.float32))

    results = pipe.find_similar("query", top_k=3)
    assert [r["relative_path"] for r in results] == ["big.md", "other1.md", "other2.md"]
    assert results[0]["chunk_index"] == 0
    assert results[0]["similarity_score"] == pytest.approx(1.0)


def test_similarities_chunked_float16_no_full_copy():
    """similarities scores float16 rows chunk by chunk, handles zero vectors, and never copies the whole matrix."""
    import numpy as np
    from unittest.mock import patch
    from temoa.engine.engine import EmbeddingEngine

    two_d_slices = []

    class Spy(np.ndarray):
        def __getitem__(self, key):
            result = super().__getitem__(key)
            if isinstance(result, np.ndarray) and result.ndim == 2:
                two_d_slices.append(result.shape[0])
            return result

    engine = EmbeddingEngine("test-model")
    embeddings = np.array([[1.0, 0.0], [0.0, 2.0], [0.0, 0.0], [3.0, 3.0], [-1.0, 0.0]],
                          dtype=np.float16).view(Spy)
    query = np.array([1.0, 0.0], dtype=np.float32)

    with patch("temoa.engine.engine.SIMILARITY_CHUNK", 2):
        scores = engine.similarities(query, embeddings)

    assert scores.dtype == np.float32
    assert scores.tolist() == pytest.approx([1.0, 0.0, 0.0, 2 ** -0.5, -1.0], abs=1e-3)
    assert two_d_slices and max(two_d_slices) <= 2  # one chunk at a time
    assert engine.similarities(query, np.empty((0, 2), dtype=np.float16)).size == 0


def test_atomic_embedding_save_leaves_no_tmp_and_preserves_old_on_failure(tmp_path, monkeypatch):
    """save_embeddings writes temp files atomically and keeps existing index intact on error."""
    import numpy as np
    from temoa.engine.store import EmbeddingStore

    store = EmbeddingStore(tmp_path)
    old_emb = np.array([[1.0, 0.0]], dtype=np.float32)
    old_meta = [{"relative_path": "old.md", "modified_date": 1.0, "content_length": 10}]
    store.save_embeddings(old_emb, old_meta, {"model_name": "test"})

    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "embeddings.npy", "index.json", "metadata.json"
    ]
    assert np.load(tmp_path / "embeddings.npy").dtype == np.float16

    # Simulate a failure while writing metadata.json.tmp; existing index must survive
    import json as _json
    real_dump = _json.dump

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(_json, "dump", boom)
    with pytest.raises(OSError, match="disk full"):
        store.save_embeddings(
            np.array([[0.0, 1.0], [0.5, 0.5]], dtype=np.float32),
            [
                {"relative_path": "new1.md", "modified_date": 2.0, "content_length": 5},
                {"relative_path": "new2.md", "modified_date": 2.0, "content_length": 5},
            ],
            {"model_name": "test"},
        )
    monkeypatch.setattr(_json, "dump", real_dump)

    # No leftover .tmp files, and old index is completely intact
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "embeddings.npy", "index.json", "metadata.json"
    ]
    loaded_emb, loaded_meta, _ = store.load_embeddings()
    assert len(loaded_emb) == 1
    assert loaded_meta[0]["relative_path"] == "old.md"


def test_full_rebuild_keeps_existing_index_until_save(chunked_vault, monkeypatch):
    """Full rebuild does not clear embeddings before embed_texts finishes."""
    from temoa.synthesis import SynthesisClient

    vault, storage = chunked_vault
    client = SynthesisClient(vault_path=vault, model="all-MiniLM-L6-v2", storage_dir=storage)
    before_emb, before_meta, _ = client.store.load_embeddings()
    assert before_emb is not None

    saw_existing_during_embed = False

    def failing_embed(texts, show_progress=True):
        nonlocal saw_existing_during_embed
        saw_existing_during_embed = client.store.exists()
        raise RuntimeError("interrupted mid-rebuild")

    monkeypatch.setattr(client.engine, "embed_texts", failing_embed)
    with pytest.raises(Exception, match="interrupted mid-rebuild"):
        client.reindex(force=True, enable_chunking=True, show_progress=False)

    assert saw_existing_during_embed is True
    after_emb, after_meta, _ = client.store.load_embeddings()
    assert after_emb is not None
    assert len(after_emb) == len(before_emb)
    assert len(after_meta) == len(before_meta)




def test_save_records_vault_path(tmp_path):
    """Each save writes the vault into index.json for the vault-mismatch check."""
    import json as _json
    import numpy as np
    from temoa.engine.store import EmbeddingStore

    vault = tmp_path / "vault"
    vault.mkdir()
    storage = tmp_path / "idx"
    store = EmbeddingStore(storage, vault_path=vault)
    store.save_embeddings(np.array([[1.0, 0.0]], dtype=np.float32),
                          [{"relative_path": "a.md", "modified_date": 1.0, "content_length": 1}],
                          {"model_name": "all-MiniLM-L6-v2"})

    index = _json.loads((storage / "index.json").read_text())
    assert index["vault_path"] == str(vault.resolve())
    assert index["vault_name"] == "vault"


def test_reindex_builds_a_missing_keyword_index(chunked_vault):
    """After the move to FTS5 (or a deleted index file) a reindex with no note changes builds it."""
    from temoa.bm25_index import BM25Index

    vault, storage = chunked_vault
    (storage / "keyword_index.db").unlink()
    (storage / "bm25_index.pkl").write_bytes(b"old rank_bm25 pickle")
    reindex()
    bm25 = BM25Index(storage)
    assert bm25.document_paths() == ["long.md", "short0.md", "short1.md", "short2.md", "short3.md", "short4.md"]
    assert not (storage / "bm25_index.pkl").exists()
