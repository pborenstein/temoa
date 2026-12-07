"""Query and document prompts for instruction-trained embedding models"""
import numpy as np

from temoa.engine.engine import EmbeddingEngine
from temoa.engine.models import ModelRegistry


class FakeModel:
    def __init__(self):
        self.calls = []

    def encode(self, texts, prompt=None, **kwargs):
        self.calls.append((list(texts), prompt))
        return np.zeros((len(texts), 2), dtype=np.float32)


def engine_with(query_prompt="", document_prompt=""):
    engine = EmbeddingEngine("test-model", query_prompt=query_prompt,
                             document_prompt=document_prompt)
    engine._model = FakeModel()
    return engine


def test_query_and_document_prompts_go_to_their_side():
    engine = engine_with("Q: ", "D: ")
    engine.embed_text("what is temoa")
    engine.embed_texts(["a note"], show_progress=False)
    assert engine._model.calls == [(["what is temoa"], "Q: "), (["a note"], "D: ")]


def test_no_prompt_passes_none():
    engine = engine_with()
    engine.embed_text("q")
    engine.embed_texts(["d"], show_progress=False)
    assert [p for _, p in engine._model.calls] == [None, None]


def test_registry_prompts():
    assert ModelRegistry.get_model("all-mpnet-base-v2").query_prompt == ""
    bge = ModelRegistry.get_model("BAAI/bge-base-en-v1.5")
    assert bge.query_prompt.startswith("Represent this sentence")
    assert bge.document_prompt == ""


def test_long_lists_encode_in_slices_in_order(monkeypatch):
    import temoa.engine.engine as eng

    class Rows(FakeModel):
        def encode(self, texts, prompt=None, **kwargs):
            self.calls.append((list(texts), prompt))
            return np.array([[float(t), 0.0] for t in texts], dtype=np.float32)

    monkeypatch.setattr(eng, "ENCODE_SLICE", 2)
    monkeypatch.setattr(eng, "_empty_device_cache", lambda: None)
    engine = engine_with(document_prompt="D: ")
    engine._model = Rows()
    out = engine.embed_texts(["1", "2", "3", "4", "5"], show_progress=False)
    assert out[:, 0].tolist() == [1, 2, 3, 4, 5]
    assert [len(t) for t, _ in engine._model.calls] == [2, 2, 1]
    assert {p for _, p in engine._model.calls} == {"D: "}


def test_max_tokens_caps_sequence_length(monkeypatch):
    import temoa.engine.engine as eng

    class Loaded:
        def __init__(self, *a, **k):
            self.max_seq_length = 8192

    monkeypatch.setattr(eng, "SentenceTransformer", Loaded)
    assert EmbeddingEngine("m", max_tokens=1024).model.max_seq_length == 1024
    assert EmbeddingEngine("m").model.max_seq_length == 8192
    assert ModelRegistry.get_model("ibm-granite/granite-embedding-english-r2").max_tokens == 1024
