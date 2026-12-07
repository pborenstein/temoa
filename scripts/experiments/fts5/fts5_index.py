"""Prototype: BM25Index's interface on SQLite FTS5, for measurement only.

Same input text and tokens as BM25Index (title + tags x2 + description x2 +
content, tokenized by BM25Index.tokenize and stored space-joined), so the
comparison isolates the engine: FTS5's bm25() (k1=1.2, b=0.75) against
rank_bm25's BM25Okapi (k1=1.5, b=0.75, epsilon floor on negative idf).
Queries are an OR of the query tokens, as BM25Okapi scores any document that
has one of them.
"""
import json
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from temoa.bm25_index import BM25Index


class Fts5Index:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self._tok = BM25Index.__new__(BM25Index)  # only for tokenize()
        self._local = threading.local()
        self.bm25 = True  # SynthesisClient checks `bm25 is None` before searching

    def _db(self) -> sqlite3.Connection:
        db = getattr(self._local, "db", None)
        if db is None:
            db = sqlite3.connect(self.db_path, check_same_thread=False)
            self._local.db = db
        return db

    def tokenize(self, text: str) -> List[str]:
        return BM25Index.tokenize(self._tok, text)

    @staticmethod
    def indexed_text(doc: Dict[str, Any]) -> str:
        """The text BM25Index.build indexes for a document (same weighting by repetition)."""
        fm = doc.get("frontmatter") or {}
        desc = fm.get("description")
        desc = str(desc) if desc is not None else ""
        tags = doc.get("tags") or []
        tags_text = " ".join([str(t) for t in tags] * 2) if isinstance(tags, list) else ""
        title = doc.get("title")
        content = doc.get("content")
        return " ".join([
            str(title) if title is not None else "",
            tags_text,
            (desc + " " + desc) if desc else "",
            str(content) if content is not None else "",
        ])

    def _schema(self, db):
        db.executescript("""
            CREATE TABLE IF NOT EXISTS notes(
                id INTEGER PRIMARY KEY, relative_path TEXT UNIQUE, title TEXT,
                tags TEXT, frontmatter TEXT, content TEXT);
            CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(
                body, tokenize = "unicode61 remove_diacritics 0");
        """)

    def _insert(self, db, doc):
        cur = db.execute(
            "INSERT INTO notes(relative_path, title, tags, frontmatter, content) VALUES (?,?,?,?,?)",
            (doc["relative_path"], str(doc.get("title") or ""), json.dumps(doc.get("tags") or [], default=str),
             json.dumps(doc.get("frontmatter") or {}, default=str), str(doc.get("content") or "")))
        body = " ".join(self.tokenize(self.indexed_text(doc)))
        db.execute("INSERT INTO notes_fts(rowid, body) VALUES (?, ?)", (cur.lastrowid, body))

    def build(self, documents: List[Dict[str, Any]]) -> None:
        tmp = self.db_path.with_suffix(".tmp")
        tmp.unlink(missing_ok=True)
        db = sqlite3.connect(tmp)
        self._schema(db)
        with db:
            for doc in documents:
                self._insert(db, doc)
        db.execute("INSERT INTO notes_fts(notes_fts) VALUES ('optimize')")
        db.commit()
        db.close()
        tmp.replace(self.db_path)
        self._local = threading.local()

    def update(self, changed: List[Dict[str, Any]], deleted_paths: List[str]) -> None:
        """Incremental: replace changed notes, drop deleted ones."""
        db = self._db()
        with db:
            for path in list(deleted_paths) + [d["relative_path"] for d in changed]:
                row = db.execute("SELECT id FROM notes WHERE relative_path = ?", (path,)).fetchone()
                if row:
                    db.execute("DELETE FROM notes_fts WHERE rowid = ?", (row[0],))
                    db.execute("DELETE FROM notes WHERE id = ?", (row[0],))
            for doc in changed:
                self._insert(db, doc)

    def exists(self) -> bool:
        return self.db_path.exists()

    def load(self) -> bool:
        return self.exists()

    def reload_if_changed(self) -> bool:
        return False

    def search(self, query: str, limit: int = 10, min_score: float = 0.0,
               tag_boost: float = 1.0, file_filter: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        tokens = list(dict.fromkeys(self.tokenize(query)))
        if not tokens:
            return []
        match = " OR ".join('"' + t.replace('"', '""') + '"' for t in tokens)
        db = self._db()
        sql = ("SELECT n.relative_path, n.title, n.tags, n.frontmatter, n.content, -bm25(notes_fts) AS s "
               "FROM notes_fts JOIN notes n ON n.id = notes_fts.rowid WHERE notes_fts MATCH ?")
        params: list = [match]
        if file_filter is not None:
            db.execute("CREATE TEMP TABLE IF NOT EXISTS allowed(p TEXT PRIMARY KEY)")
            db.execute("DELETE FROM allowed")
            db.executemany("INSERT OR IGNORE INTO allowed VALUES (?)", [(p,) for p in file_filter])
            sql += " AND n.relative_path IN (SELECT p FROM allowed)"
        sql += " ORDER BY bm25(notes_fts) LIMIT ?"
        params.append(limit)
        out = []
        for path, title, tags, fm, content, score in db.execute(sql, params):
            if score <= min_score:
                continue
            out.append({"relative_path": path, "title": title, "tags": json.loads(tags),
                        "frontmatter": json.loads(fm), "content": content, "bm25_score": float(score),
                        "bm25_base_score": float(score)})
        return out
