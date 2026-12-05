"""Server handlers run on worker threads; shared caches are locked."""
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from temoa import server


class SlowSynthesis:
    """Stands in for SynthesisClient: reindex blocks until released."""

    model_name = "all-MiniLM-L6-v2"

    def __init__(self):
        self.reindex_lock = threading.Lock()
        self.started = threading.Event()
        self.release = threading.Event()

    def get_stats(self):
        return {"total_files": 1}

    def reindex(self, **kwargs):
        self.started.set()
        assert self.release.wait(10), "test never released the reindex"
        return {"status": "success", "files_indexed": 1}


@pytest.fixture
def slow_server(monkeypatch):
    """The real app on one event loop, with no models: _get_client returns SlowSynthesis."""
    synthesis = SlowSynthesis()

    @asynccontextmanager
    async def no_models(app):
        app.state.config = SimpleNamespace(_config={})
        yield

    monkeypatch.setattr(server.app.router, "lifespan_context", no_models)
    monkeypatch.setattr(server, "_get_client",
                        lambda request: (synthesis, Path("/vault"), "vault"))
    server.rate_limiter.reset()
    with TestClient(server.app) as c:
        yield c, synthesis
    server.rate_limiter.reset()


def test_health_answers_during_reindex(slow_server):
    client, synthesis = slow_server
    reindex_status = {}

    def run_reindex():
        reindex_status["code"] = client.post("/reindex").status_code

    t = threading.Thread(target=run_reindex)
    t.start()
    try:
        assert synthesis.started.wait(10)

        start = time.monotonic()
        health = client.get("/health")
        assert health.status_code == 200
        assert time.monotonic() - start < 2

        # A second reindex of the same vault is refused, not queued
        second = client.post("/reindex")
        assert second.status_code == 409
    finally:
        synthesis.release.set()
        t.join(10)
    assert reindex_status["code"] == 200


def test_embedding_model_loads_once():
    """Threads asking for the lazily loaded model share one load."""
    from temoa.engine.engine import EmbeddingEngine

    loads = []

    def slow_load(*args, **kwargs):
        time.sleep(0.05)
        loads.append(args)
        return object()

    engine = EmbeddingEngine("all-MiniLM-L6-v2")
    got = []
    with patch("temoa.engine.engine.SentenceTransformer", side_effect=slow_load):
        threads = [threading.Thread(target=lambda: got.append(engine.model)) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

    assert len(loads) == 1
    assert len(got) == 8 and all(g is got[0] for g in got)
