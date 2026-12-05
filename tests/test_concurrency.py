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
from temoa.client_cache import ClientCache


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
                        lambda request, vault=None: (synthesis, Path("/vault"), "vault"))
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


def test_client_cache_builds_each_client_once():
    built = []

    def slow_client(**kwargs):
        time.sleep(0.05)
        built.append(kwargs)
        return object()

    cache = ClientCache(max_size=2)
    got = []
    with patch("temoa.client_cache.SynthesisClient", side_effect=slow_client):
        threads = [threading.Thread(target=lambda: got.append(
            cache.get(vault_path=Path("/v"), model="m", storage_dir=Path("/s"))))
            for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

    assert len(built) == 1
    assert len(got) == 8 and all(g is got[0] for g in got)
