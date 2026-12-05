"""scripts/judge_batch.py: which searches get picked, and verdict checking."""
import importlib.util
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location(
    "judge_batch", Path(__file__).resolve().parent.parent / "scripts" / "judge_batch.py")
jb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jb)


@pytest.fixture
def db(tmp_path):
    conn = sqlite3.connect(tmp_path / "log.db")
    conn.execute("""CREATE TABLE searches (id INTEGER PRIMARY KEY, query TEXT, "limit" INTEGER,
                    result_count INTEGER, error TEXT, session TEXT, results TEXT, caller TEXT)""")
    conn.execute("CREATE TABLE judgments (search_id INTEGER, path TEXT, verdict TEXT, judge TEXT)")
    rows = [
        (1, "already judged", 10, 5, None, "s1"),
        (2, "errored", 10, 0, "boom", "s1"),
        (3, "probe", 1, 1, None, "s1"),
        (4, "tool run", 200, 50, None, None),
        (5, "x" * 150, 10, 5, None, None),
        (6, "from this repo", 10, 5, None, "dev"),
        (7, "Good Question", 10, 5, None, "s2"),
        (8, "good question", 8, 5, None, "s3"),   # newer duplicate, case differs
        (9, "nothing found", 10, 0, None, "s2"),
    ]
    conn.executemany("INSERT INTO searches VALUES (?, ?, ?, ?, ?, ?, '[]', 'cli')", rows)
    # a curl probe from a development session: no session id, a probe caller
    conn.execute("INSERT INTO searches VALUES (10, 'memex', 10, 5, NULL, NULL, '[]', 'zcode-probe')")
    conn.execute("INSERT INTO judgments VALUES (1, 'a.md', 'used', 'agent')")
    conn.commit()
    return conn


def test_candidates_skip_rules(db, monkeypatch):
    monkeypatch.setattr(jb, "repo_sessions", lambda: {"dev"})
    picked = jb.candidates(db, 10)
    assert [p["search_id"] for p in picked] == [8]   # newest of the duplicate pair only


def test_record_refuses_missing_verdicts(tmp_path):
    work = tmp_path / "judge-batch"
    work.mkdir()
    (work / "key.json").write_text(json.dumps([
        {"id": 1, "search_id": 7, "query": "q", "path": "a.md"},
        {"id": 2, "search_id": 7, "query": "q", "path": "b.md"}]))
    (work / "verdicts.txt").write_text("1 R on topic\n")
    config = SimpleNamespace(storage_dir=tmp_path)
    with pytest.raises(SystemExit, match="no verdict for ids \\[2\\]"):
        jb.record(SimpleNamespace(dry_run=False), config, tmp_path / "log.db")
