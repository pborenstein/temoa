"""Persistent search query log backed by SQLite.

Logs every search request: query, mode, params, timing, and top results
(path + score only — no content). Used to compare result quality before
and after algorithm changes.
"""

from __future__ import annotations

import json
import logging
import os
import statistics
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS searches (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  timestamp     TEXT NOT NULL,
  query         TEXT NOT NULL,
  vault         TEXT,
  mode          TEXT,
  "limit"       INTEGER,
  rerank        INTEGER,
  expand_query  INTEGER,
  retrieval_ms  INTEGER,
  total_ms      INTEGER,
  result_count  INTEGER,
  top_score     REAL,
  score_p50     REAL,
  results       TEXT,
  pipeline_stages TEXT,
  error         TEXT,
  caller        TEXT,
  session       TEXT,
  served_by     TEXT
);
CREATE INDEX IF NOT EXISTS idx_timestamp ON searches(timestamp);
CREATE INDEX IF NOT EXISTS idx_vault     ON searches(vault, timestamp);
"""

# Columns added after the first schema; init() adds any that are missing.
# caller: who asked ("cli", "http", or TEMOA_CALLER); session: the agent's
# session id, matching its transcript; served_by: "server" or "local".
_ADDED_COLUMNS = {"caller": "TEXT", "session": "TEXT", "served_by": "TEXT"}
_POST_MIGRATION = """
CREATE INDEX IF NOT EXISTS idx_session ON searches(session);

-- Search-quality Phase 2: what an agent (or Philip) found useful.
-- verdict: used (returned and useful), irrelevant (returned, not useful),
-- missed (relevant, not returned; found_by says how it was found).
CREATE TABLE IF NOT EXISTS judgments (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  search_id  INTEGER NOT NULL REFERENCES searches(id),
  path       TEXT NOT NULL,
  verdict    TEXT NOT NULL CHECK (verdict IN ('used', 'irrelevant', 'missed')),
  found_by   TEXT,
  judge      TEXT NOT NULL,
  session    TEXT,
  timestamp  TEXT NOT NULL,
  UNIQUE (search_id, path, judge)
);
CREATE INDEX IF NOT EXISTS idx_judgments_search ON judgments(search_id);
"""

VERDICTS = ("used", "irrelevant", "missed")


LOG_PATH_ENV = "TEMOA_SEARCH_LOG"


def search_log_path(storage_dir: Path) -> Path:
    """Where the search log lives for a vault's storage dir.

    TEMOA_SEARCH_LOG overrides it; the test suite sets it so tests never
    write to a real vault's log.
    """
    override = os.environ.get(LOG_PATH_ENV)
    if override:
        return Path(override).expanduser()
    return storage_dir / "search_log.db"


def _final_score(result: dict) -> Optional[float]:
    """Pick the most-derived score available for a result."""
    for key in ("cross_encoder_score", "rrf_score", "similarity_score", "bm25_score"):
        v = result.get(key)
        if v is not None:
            return float(v)
    return None


class SearchLog:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def _conn(self):
        # A connection per call, so the server's worker threads and the CLI
        # never share one. WAL lets a reader and a writer overlap; the busy
        # timeout waits out another process's write instead of failing.
        conn = sqlite3.connect(self.path, timeout=5)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA busy_timeout = 5000")
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init(self) -> None:
        with self._conn() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(_SCHEMA)
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(searches)").fetchall()}
            for name, sqltype in _ADDED_COLUMNS.items():
                if name not in cols:
                    conn.execute(f"ALTER TABLE searches ADD COLUMN {name} {sqltype}")
                    logger.info(f"Search log migrated: added column {name}")
            conn.executescript(_POST_MIGRATION)
        logger.info(f"Search log initialized: {self.path}")

    def log_search(
        self,
        *,
        query: str,
        vault: Optional[str] = None,
        mode: Optional[str] = None,
        limit: Optional[int] = None,
        rerank: bool = False,
        expand_query: bool = False,
        retrieval_ms: Optional[int] = None,
        total_ms: Optional[int] = None,
        results: list[dict] = (),
        pipeline_stages: Optional[list[dict]] = None,
        error: Optional[str] = None,
        caller: Optional[str] = None,
        session: Optional[str] = None,
        served_by: Optional[str] = None,
    ) -> int:
        """Insert one search; returns its row id."""
        scores = [s for r in results if (s := _final_score(r)) is not None]
        top_score = max(scores) if scores else None
        score_p50 = statistics.median(scores) if len(scores) >= 2 else None

        results_json = json.dumps([
            {"path": r.get("relative_path"), "score": _final_score(r)}
            for r in results
        ])

        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO searches
                  (timestamp, query, vault, mode, "limit", rerank, expand_query,
                   retrieval_ms, total_ms, result_count, top_score, score_p50,
                   results, pipeline_stages, error, caller, session, served_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                    query,
                    vault,
                    mode,
                    limit,
                    int(rerank),
                    int(expand_query),
                    retrieval_ms,
                    total_ms,
                    len(results),
                    top_score,
                    score_p50,
                    results_json,
                    json.dumps(pipeline_stages) if pipeline_stages else None,
                    error,
                    caller,
                    session,
                    served_by,
                ),
            )
            return cur.lastrowid

    def get_stats(self) -> dict[str, Any]:
        with self._conn() as conn:
            row = (conn.execute(
                "SELECT COUNT(*) as total, MIN(timestamp) as first, MAX(timestamp) as last FROM searches WHERE error IS NULL"
            )).fetchone()
            total = row["total"]
            first = row["first"]
            last = row["last"]

            by_mode = {}
            for r in conn.execute(
                "SELECT mode, COUNT(*) as n FROM searches WHERE error IS NULL GROUP BY mode"
            ):
                by_mode[r["mode"] or "unknown"] = r["n"]

            timing = {}
            t_row = (conn.execute(
                """SELECT
                     AVG(retrieval_ms) as avg_retrieval,
                     AVG(total_ms)     as avg_total
                   FROM searches WHERE error IS NULL AND total_ms IS NOT NULL"""
            )).fetchone()
            if t_row:
                timing = {
                    "avg_retrieval_ms": round(t_row["avg_retrieval"] or 0),
                    "avg_total_ms": round(t_row["avg_total"] or 0),
                }

        return {
            "total_searches": total,
            "date_range": {"first": first, "last": last},
            "by_mode": by_mode,
            "timing": timing,
        }

    def recent(self, n: int = 20, session: Optional[str] = None) -> list[dict[str, Any]]:
        """Return the n most recent searches as plain dicts, optionally for one
        session. Each carries ``judged``: how many paths have judgments."""
        select = ("SELECT s.*, (SELECT COUNT(*) FROM judgments j WHERE j.search_id = s.id) AS judged "
                  "FROM searches s")
        with self._conn() as conn:
            if session:
                cur = conn.execute(
                    f"{select} WHERE s.session = ? ORDER BY s.id DESC LIMIT ?", (session, n)
                )
            else:
                cur = conn.execute(f"{select} ORDER BY s.id DESC LIMIT ?", (n,))
            rows = cur.fetchall()
        return [dict(r) for r in rows]

    def get_search(self, search_id: int) -> Optional[dict[str, Any]]:
        with self._conn() as conn:
            row = (conn.execute(
                "SELECT * FROM searches WHERE id = ?", (search_id,)
            )).fetchone()
        return dict(row) if row else None

    def judge(self, search_id: int, judgments: list[dict], *, judge: str,
                    session: Optional[str] = None) -> int:
        """Record judgments for one search; a path judged again by the same
        judge replaces the earlier verdict. Each judgment is a dict with
        ``path``, ``verdict`` and optional ``found_by``. Returns rows written."""
        ts = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        with self._conn() as conn:
            for j in judgments:
                if j["verdict"] not in VERDICTS:
                    raise ValueError(f"unknown verdict {j['verdict']!r}")
                conn.execute(
                    """
                    INSERT INTO judgments (search_id, path, verdict, found_by, judge, session, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (search_id, path, judge) DO UPDATE SET
                      verdict = excluded.verdict, found_by = excluded.found_by,
                      session = excluded.session, timestamp = excluded.timestamp
                    """,
                    (search_id, j["path"], j["verdict"], j.get("found_by"), judge, session, ts),
                )
        return len(judgments)

    def judgments_for(self, search_id: int) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = (conn.execute(
                "SELECT * FROM judgments WHERE search_id = ? ORDER BY id", (search_id,)
            )).fetchall()
        return [dict(r) for r in rows]

    def judged_searches(self, judges: Optional[list[str]] = None) -> list[dict[str, Any]]:
        """Every judged search with its query and judged paths, oldest first.

        ``relevant`` is the set of used and missed paths, ``irrelevant`` the
        irrelevant ones, across the given judges (all judges when None).
        """
        where, params = "", []
        if judges:
            where = f"WHERE j.judge IN ({','.join('?' * len(judges))})"
            params = list(judges)
        with self._conn() as conn:
            rows = (conn.execute(
                f"""SELECT j.search_id, s.query, s.mode, j.path, j.verdict, j.judge
                    FROM judgments j JOIN searches s ON s.id = j.search_id
                    {where} ORDER BY j.search_id, j.id""", params
            )).fetchall()
        searches: dict[int, dict[str, Any]] = {}
        for r in rows:
            s = searches.setdefault(r["search_id"], {
                "search_id": r["search_id"], "query": r["query"], "mode": r["mode"],
                "relevant": set(), "irrelevant": set(), "judges": set(),
            })
            s["judges"].add(r["judge"])
            (s["irrelevant"] if r["verdict"] == "irrelevant" else s["relevant"]).add(r["path"])
        return list(searches.values())
