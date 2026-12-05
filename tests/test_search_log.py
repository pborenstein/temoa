"""Tests for SearchLog — SQLite-backed query log."""

import json
from pathlib import Path

import pytest

from temoa.search_log import LOG_PATH_ENV, SearchLog, search_log_path


@pytest.fixture
def log_path(tmp_path):
    return tmp_path / "search_log.db"


@pytest.fixture
def search_log(log_path):
    return SearchLog(log_path)


def run(value):
    """SearchLog was async until 2026-12-04; the calls now return values."""
    return value


def test_init_creates_db(log_path, search_log):
    run(search_log.init())
    assert log_path.exists()


def test_log_search_basic(search_log):
    run(search_log.init())
    run(search_log.log_search(
        query="semantic search",
        vault="amoxtli",
        mode="hybrid",
        limit=10,
        rerank=True,
        expand_query=False,
        retrieval_ms=250,
        total_ms=310,
        results=[
            {"relative_path": "Reference/article.md", "rrf_score": 0.82},
            {"relative_path": "L/note.md", "rrf_score": 0.71},
        ],
    ))
    rows = run(search_log.recent(10))
    assert len(rows) == 1
    row = rows[0]
    assert row["query"] == "semantic search"
    assert row["vault"] == "amoxtli"
    assert row["mode"] == "hybrid"
    assert row["result_count"] == 2
    assert abs(row["top_score"] - 0.82) < 0.001
    assert row["retrieval_ms"] == 250
    assert row["rerank"] == 1
    assert row["expand_query"] == 0


def test_results_json_stored(search_log):
    run(search_log.init())
    run(search_log.log_search(
        query="test",
        results=[{"relative_path": "foo.md", "similarity_score": 0.5}],
    ))
    rows = run(search_log.recent(1))
    stored = json.loads(rows[0]["results"])
    assert stored == [{"path": "foo.md", "score": 0.5}]


def test_get_stats_empty(search_log):
    run(search_log.init())
    stats = run(search_log.get_stats())
    assert stats["total_searches"] == 0
    assert stats["by_mode"] == {}


def test_get_stats_with_data(search_log):
    run(search_log.init())
    run(search_log.log_search(query="q1", mode="semantic", total_ms=100, retrieval_ms=80))
    run(search_log.log_search(query="q2", mode="hybrid", total_ms=200, retrieval_ms=150))
    stats = run(search_log.get_stats())
    assert stats["total_searches"] == 2
    assert stats["by_mode"]["semantic"] == 1
    assert stats["by_mode"]["hybrid"] == 1
    assert stats["timing"]["avg_total_ms"] == 150


def test_pipeline_stages_stored(search_log):
    run(search_log.init())
    stages = [{"stage": "rerank", "before_count": 30, "after_count": 10, "elapsed_ms": 45.2}]
    run(search_log.log_search(query="q", pipeline_stages=stages))
    rows = run(search_log.recent(1))
    stored = json.loads(rows[0]["pipeline_stages"])
    assert stored[0]["stage"] == "rerank"


def test_error_logged(search_log):
    run(search_log.init())
    run(search_log.log_search(query="bad", error="timeout"))
    rows = run(search_log.recent(1))
    assert rows[0]["error"] == "timeout"


def test_init_idempotent(log_path, search_log):
    run(search_log.init())
    run(search_log.init())  # second init must not fail
    assert log_path.exists()


def test_search_log_path_default(monkeypatch, tmp_path):
    monkeypatch.delenv(LOG_PATH_ENV, raising=False)
    assert search_log_path(tmp_path) == tmp_path / "search_log.db"


def test_search_log_path_env_override(monkeypatch, tmp_path):
    override = tmp_path / "elsewhere.db"
    monkeypatch.setenv(LOG_PATH_ENV, str(override))
    assert search_log_path(tmp_path / "storage") == override


OLD_SCHEMA = """
CREATE TABLE searches (
  id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, query TEXT NOT NULL,
  vault TEXT, mode TEXT, "limit" INTEGER, rerank INTEGER, expand_query INTEGER,
  retrieval_ms INTEGER, total_ms INTEGER, result_count INTEGER, top_score REAL,
  score_p50 REAL, results TEXT, pipeline_stages TEXT, error TEXT
);
INSERT INTO searches (timestamp, query) VALUES ('2026-01-01T00:00:00Z', 'old row');
"""


def test_init_migrates_old_table(log_path):
    import sqlite3
    with sqlite3.connect(log_path) as conn:
        conn.executescript(OLD_SCHEMA)
    log = SearchLog(log_path)
    run(log.init())
    run(log.init())  # migration is idempotent
    with sqlite3.connect(log_path) as conn:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(searches)")}
        indexes = {r[1] for r in conn.execute("PRAGMA index_list(searches)")}
    assert {"caller", "session", "served_by"} <= cols
    assert "idx_session" in indexes
    rows = run(log.recent(5))
    assert [r["query"] for r in rows] == ["old row"]
    assert rows[0]["caller"] is None


def test_log_search_returns_id_and_stores_identity(search_log):
    run(search_log.init())
    first = run(search_log.log_search(query="a"))
    second = run(search_log.log_search(query="b", caller="cli", session="s-1", served_by="server"))
    assert second == first + 1
    row = run(search_log.recent(1))[0]
    assert row["id"] == second
    assert (row["caller"], row["session"], row["served_by"]) == ("cli", "s-1", "server")


def test_concurrent_writes_from_threads(search_log):
    """Server handlers log from worker threads; every row lands, ids distinct."""
    import threading
    search_log.init()
    ids = []
    threads = [threading.Thread(target=lambda i=i: ids.append(search_log.log_search(query=f"q{i}")))
               for i in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(set(ids)) == 16
    assert search_log.get_stats()["total_searches"] == 16


def test_init_turns_on_wal(search_log, log_path):
    import sqlite3
    search_log.init()
    with sqlite3.connect(log_path) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
