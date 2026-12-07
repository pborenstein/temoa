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
