"""run_search() retrieval sizing: the candidate pool."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from temoa.search_core import SearchOptions, candidate_pool, run_search


def cfg(search=None):
    return SimpleNamespace(_config={"search": search or {}}, default_model="m")


@pytest.mark.parametrize("limit,search,expected", [
    (5, {}, 15),                           # default: limit * 3
    (10, {}, 30),
    (5, {"candidate_pool": 100}, 100),     # a configured floor raises small pools
    (50, {"candidate_pool": 100}, 150),    # limit * 3 wins above the floor
    (20, {"candidate_pool": 30}, 60),
])
def test_candidate_pool(limit, search, expected):
    assert candidate_pool(cfg(search), limit) == expected


class RecordingClient:
    model_name = "m"

    def __init__(self):
        self.calls = []

    def search(self, query, limit, file_filter=None):
        self.calls.append(("search", limit))
        return {"results": []}

    def hybrid_search(self, query, limit, file_filter=None):
        self.calls.append(("hybrid", limit))
        return {"results": []}


@pytest.mark.parametrize("hybrid,kind", [(False, "search"), (True, "hybrid")])
def test_run_search_retrieves_the_pool(hybrid, kind):
    client = RecordingClient()
    run_search(client, "q", SearchOptions(limit=5, hybrid=hybrid, rerank=False, time_boost=False),
               config=cfg({"candidate_pool": 100}), vault_path=Path("/v"), vault_name="v")
    assert client.calls == [(kind, 100)]


def test_option_overrides_config_pool():
    client = RecordingClient()
    run_search(client, "q", SearchOptions(limit=5, rerank=False, time_boost=False, candidate_pool=0),
               config=cfg({"candidate_pool": 100}), vault_path=Path("/v"), vault_name="v")
    assert client.calls == [("search", 15)]
