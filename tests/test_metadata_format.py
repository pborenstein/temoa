"""metadata.json stores each note's fields once (DEC-125)"""
import json

import numpy as np

from temoa.engine.store import EmbeddingStore, pack_metadata, read_metadata, unpack_metadata


def entries():
    fm = {"type": "article", "description": "about apples", "tags": ["fruit"]}
    common = {"title": "Apples", "tags": ["fruit"], "created_date": "2026-01-01",
              "modified_date": "2026-02-01", "frontmatter": fm}
    return [
        {"relative_path": "apples.md", **common, "content_length": 10, "is_chunk": True,
         "chunk_index": 0, "chunk_total": 2, "chunk_start": 0, "chunk_end": 10},
        {"relative_path": "apples.md", **common, "content_length": 12, "is_chunk": True,
         "chunk_index": 1, "chunk_total": 2, "chunk_start": 8, "chunk_end": 20},
        {"relative_path": "pears.md", "title": "Pears", "tags": [], "created_date": None,
         "modified_date": "2026-03-01", "frontmatter": {}, "content_length": 5, "is_chunk": False,
         "chunk_index": None, "chunk_total": None, "chunk_start": None, "chunk_end": None},
    ]


def test_round_trip_keeps_every_entry():
    packed = json.loads(json.dumps(pack_metadata(entries())))
    assert len(packed["notes"]) == 2
    assert unpack_metadata(packed) == entries()


def test_chunks_of_a_note_share_its_fields():
    a, b, c = unpack_metadata(json.loads(json.dumps(pack_metadata(entries()))))
    assert a["frontmatter"] is b["frontmatter"]
    assert a["tags"] is b["tags"]
    assert a["frontmatter"] is not c["frontmatter"]


def test_store_writes_per_note_and_reads_the_old_list(tmp_path):
    store = EmbeddingStore(tmp_path)
    emb = np.zeros((3, 2), dtype=np.float32)
    store.save_embeddings(emb, entries(), {"model_name": "m"})
    raw = json.loads((tmp_path / "metadata.json").read_text())
    assert raw["format"] == 2 and len(raw["notes"]) == 2 and len(raw["entries"]) == 3
    assert store.load_embeddings()[1] == entries()

    # An index written before DEC-125: a plain list
    (tmp_path / "metadata.json").write_text(json.dumps(entries()))
    assert read_metadata(tmp_path / "metadata.json") == entries()
    assert EmbeddingStore(tmp_path).load_embeddings()[1] == entries()
