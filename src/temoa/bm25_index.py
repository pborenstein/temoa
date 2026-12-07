"""
BM25 keyword index for hybrid search, on SQLite FTS5 (DEC-124).

Each note is one document: title, tags twice, description twice and the
note's text, tokenized by BM25Index.tokenize and stored space-joined in a
contentless FTS5 table. FTS5's bm25() ranks matches (k1 1.2, b 0.75). A plain
table keeps each note's path, title, tags, frontmatter and text for results.

The database lives on disk, not in the process: the pickled rank_bm25 index
it replaced added 423 MB to the server. A full build writes a new file and
renames it into place; an incremental reindex updates only the notes that
changed. Each thread keeps its own connection and reopens it when a rebuild
has replaced the file.
"""
import json
import logging
import os
import re
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

logger = logging.getLogger(__name__)

DB_NAME = "keyword_index.db"
# The rank_bm25 index this replaced; removed on the first build
LEGACY_FILES = ("bm25_index.pkl", "bm25_metadata.pkl")

# Strip possessive "'s" / "’s" before splitting on word boundaries so "Josiah's"
# and "Josiah’s" index as "josiah" without a stray "s" token. Remove remaining
# word-internal apostrophes so contractions and names ("don't", "O'Malley")
# stay single tokens regardless of straight vs curly apostrophe.
_POSSESSIVE_RE = re.compile(r"['’]s\b")
_INNER_APOSTROPHE_RE = re.compile(r"(?<=\w)['’](?=\w)")
_WORD_RE = re.compile(r"[^\W_]+")

_SCHEMA = """
CREATE TABLE notes(
    id INTEGER PRIMARY KEY,
    relative_path TEXT,
    title TEXT,
    tags TEXT,
    frontmatter TEXT,
    content TEXT
);
CREATE INDEX notes_path ON notes(relative_path);
CREATE VIRTUAL TABLE notes_fts USING fts5(
    body, content = '', contentless_delete = 1,
    tokenize = "unicode61 remove_diacritics 0"
);
"""


class BM25Index:
    """BM25 keyword search over a vault's notes, stored in SQLite FTS5."""

    def __init__(self, storage_dir: Path):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.storage_dir / DB_NAME
        # Per thread: the connection and the inode of the file it opened
        self._local = threading.local()
        logger.info(f"BM25Index at: {self.db_path}")

    def tokenize(self, text: str) -> List[str]:
        """Word-boundary tokens: lowercased, possessives and inner apostrophes
        removed, split on punctuation, whitespace and underscores."""
        if not text:
            return []
        cleaned = _POSSESSIVE_RE.sub("", text.lower())
        cleaned = _INNER_APOSTROPHE_RE.sub("", cleaned)
        return _WORD_RE.findall(cleaned)

    @staticmethod
    def indexed_text(doc: Dict[str, Any]) -> str:
        """Title, tags twice, description twice, then the note's text.

        Repetition weights tags and the curated description; the text already
        starts with the description once (VaultReader.compose_embedding_content).
        """
        frontmatter = doc.get("frontmatter") or {}
        description = frontmatter.get("description")
        description = str(description) if description is not None else ""
        tags = doc.get("tags") or []
        tags_text = " ".join([str(t) for t in tags] * 2) if isinstance(tags, list) else ""
        title = doc.get("title")
        content = doc.get("content")
        return " ".join([
            str(title) if title is not None else "",
            tags_text,
            (description + " " + description) if description else "",
            str(content) if content is not None else "",
        ])

    # ------------------------------------------------------------------ #
    # Connections
    # ------------------------------------------------------------------ #

    def _connect(self) -> Optional[sqlite3.Connection]:
        """This thread's connection to the current file, or None without one.

        A full build renames a new file into place; a connection to the old
        one would keep reading it, so the inode decides when to reopen.
        """
        try:
            inode = self.db_path.stat().st_ino
        except FileNotFoundError:
            self._close()
            return None
        conn = getattr(self._local, "conn", None)
        if conn is None or getattr(self._local, "inode", None) != inode:
            self._close()
            conn = sqlite3.connect(self.db_path, timeout=30)
            self._local.conn, self._local.inode = conn, inode
        return conn

    def _close(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
        self._local.conn = self._local.inode = None

    def _insert(self, conn: sqlite3.Connection, doc: Dict[str, Any]) -> None:
        cur = conn.execute(
            "INSERT INTO notes(relative_path, title, tags, frontmatter, content) VALUES (?, ?, ?, ?, ?)",
            (doc.get("relative_path"),
             str(doc["title"]) if doc.get("title") is not None else None,
             json.dumps(doc.get("tags") or [], default=str),
             json.dumps(doc.get("frontmatter") or {}, default=str),
             str(doc.get("content") or "")))
        body = " ".join(self.tokenize(self.indexed_text(doc)))
        conn.execute("INSERT INTO notes_fts(rowid, body) VALUES (?, ?)", (cur.lastrowid, body))

    # ------------------------------------------------------------------ #
    # Writing
    # ------------------------------------------------------------------ #

    def build(self, documents: List[Dict[str, Any]]) -> None:
        """Replace the index with these documents.

        Written to a temp file and renamed into place, so searches keep using
        the previous index until the new one is complete.
        """
        if not documents:
            logger.warning("No documents provided for BM25 indexing")
            return
        tmp = self.db_path.with_name(self.db_path.name + ".tmp")
        tmp.unlink(missing_ok=True)
        conn = sqlite3.connect(tmp)
        try:
            conn.executescript(_SCHEMA)
            with conn:
                for doc in documents:
                    self._insert(conn, doc)
            conn.execute("INSERT INTO notes_fts(notes_fts) VALUES ('optimize')")
            conn.commit()
        finally:
            conn.close()
        os.replace(tmp, self.db_path)
        for name in LEGACY_FILES:
            (self.storage_dir / name).unlink(missing_ok=True)
        logger.info(f"✓ BM25 index built: {len(documents)} documents")

    def update(self, changed: Iterable[Dict[str, Any]], deleted_paths: Iterable[str]) -> None:
        """Replace the changed notes and drop the deleted ones, in one transaction."""
        conn = self._connect()
        if conn is None:
            raise FileNotFoundError(f"No BM25 index at {self.db_path}; build it first")
        changed = list(changed)
        with conn:
            for path in [*deleted_paths, *(d.get("relative_path") for d in changed)]:
                for (row_id,) in conn.execute("SELECT id FROM notes WHERE relative_path = ?", (path,)).fetchall():
                    conn.execute("DELETE FROM notes_fts WHERE rowid = ?", (row_id,))
                    conn.execute("DELETE FROM notes WHERE id = ?", (row_id,))
            for doc in changed:
                self._insert(conn, doc)
        logger.info(f"BM25 index updated: {len(changed)} changed")

    # ------------------------------------------------------------------ #
    # Reading
    # ------------------------------------------------------------------ #

    def search(
        self,
        query: str,
        limit: int = 10,
        min_score: float = 0.0,
        file_filter: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Notes matching any query token, best BM25 score first.

        Args:
            query: Search query
            limit: Maximum number of results
            min_score: Keep results scoring above this
            file_filter: Only these relative paths, when given

        Returns:
            Result dicts: relative_path, title, content, tags, frontmatter, bm25_score
        """
        conn = self._connect()
        if conn is None:
            logger.warning("No BM25 index available")
            return []
        tokens = list(dict.fromkeys(self.tokenize(query)))
        if not tokens:
            logger.warning("Empty query after tokenization")
            return []
        match = " OR ".join('"' + t.replace('"', '""') + '"' for t in tokens)

        sql = ("SELECT n.relative_path, n.title, n.content, n.tags, n.frontmatter, -bm25(notes_fts) "
               "FROM notes_fts JOIN notes n ON n.id = notes_fts.rowid WHERE notes_fts MATCH ?")
        params: List[Any] = [match]
        if file_filter is not None:
            conn.execute("CREATE TEMP TABLE IF NOT EXISTS allowed(path TEXT PRIMARY KEY)")
            conn.execute("DELETE FROM allowed")
            conn.executemany("INSERT OR IGNORE INTO allowed VALUES (?)", [(p,) for p in file_filter])
            sql += " AND n.relative_path IN (SELECT path FROM allowed)"
        sql += " ORDER BY bm25(notes_fts) LIMIT ?"
        params.append(limit)

        results = []
        for path, title, content, tags, frontmatter, score in conn.execute(sql, params):
            if score <= min_score:
                continue
            results.append({
                "relative_path": path,
                "title": title,
                "content": content,
                "tags": json.loads(tags),
                "frontmatter": json.loads(frontmatter),
                "bm25_score": float(score),
            })
        logger.debug(f"BM25 search: query='{query}', results={len(results)}")
        return results

    def exists(self) -> bool:
        """Whether the index has been built."""
        return self.db_path.exists()

    def document_paths(self) -> List[str]:
        """Every indexed note's relative path, sorted (one per note)."""
        conn = self._connect()
        if conn is None:
            return []
        return sorted(r[0] for r in conn.execute("SELECT relative_path FROM notes"))


def reciprocal_rank_fusion(
    results_lists: List[List[Dict[str, Any]]],
    k: int = 60
) -> List[Dict[str, Any]]:
    """
    Merge multiple result lists using Reciprocal Rank Fusion (RRF).

    RRF is a simple but effective way to combine rankings from different
    search systems. It gives each result a score based on its rank position
    in each list, then combines scores.

    Formula: RRF(doc) = sum(1 / (k + rank)) for each list where doc appears

    Args:
        results_lists: List of result lists (e.g., [semantic_results, bm25_results])
        k: Constant for RRF formula (default: 60, standard value)

    Returns:
        Merged and re-ranked results
    """
    # Collect all unique documents by path
    doc_scores: Dict[str, float] = {}
    doc_data: Dict[str, Dict[str, Any]] = {}

    for results in results_lists:
        for rank, result in enumerate(results, start=1):
            path = result.get('relative_path', result.get('file_path', ''))

            if not path:
                continue

            # Calculate RRF score contribution from this ranking
            rrf_score = 1.0 / (k + rank)

            # Accumulate scores
            doc_scores[path] = doc_scores.get(path, 0.0) + rrf_score

            # Store document data (prefer first occurrence for metadata)
            if path not in doc_data:
                doc_data[path] = result

    # Create merged results
    merged = []
    for path, rrf_score in doc_scores.items():
        result = doc_data[path].copy()
        result['rrf_score'] = rrf_score
        merged.append(result)

    # Sort by RRF score (descending)
    merged.sort(key=lambda x: x['rrf_score'], reverse=True)

    return merged
