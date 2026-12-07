"""How much memory and time the vector index's metadata costs, and what three
alternatives would save (2026-12-07).

    uv run python scripts/experiments/metadata/compare.py

Each variant runs in its own process. Memory is Python's own allocation
(tracemalloc) for the loaded structure, after garbage collection, plus the
peak during loading. Writes results.json next to this file. tracemalloc
undercounts what macOS charges: Python keeps the memory freed after parsing,
so the load peak sets the footprint. results.json adds footprint numbers
measured by hand (footprint -p on a process holding each structure).

  current     metadata.json as today: one dict per entry, each chunk with its
              note's whole frontmatter
  shared      today's file, but entries of one note share one frontmatter,
              tags and title object after loading (no file change)
  per_note    a file that stores note fields once and chunk fields per entry
              (notes + entries), loaded into the same shared shape
  sqlite      notes and entries in SQLite; in memory only what every search
              needs: each entry's note number and the note paths
"""
import gc
import json
import os
import sqlite3
import statistics
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path

HERE = Path(__file__).resolve().parent
META = Path(os.path.expanduser("~/Obsidian/amoxtli/.temoa/all-mpnet-base-v2/metadata.json"))
PER_NOTE = HERE / "per_note.json"
DB = HERE / "metadata.db"
NOTE_FIELDS = ("relative_path", "title", "tags", "created_date", "modified_date", "frontmatter")
ENTRY_FIELDS = ("content_length", "is_chunk", "chunk_index", "chunk_total", "chunk_start", "chunk_end")


def share(entries):
    """Point every entry of a note at one copy of its note-level fields."""
    first = {}
    for e in entries:
        f = first.setdefault(e["relative_path"], e)
        if f is not e:
            for k in ("frontmatter", "tags", "title", "created_date", "modified_date"):
                e[k] = f[k]
    return entries


def write_alternatives():
    entries = json.load(open(META))
    notes, index = [], {}
    rows = []
    for e in entries:
        p = e["relative_path"]
        if p not in index:
            index[p] = len(notes)
            notes.append({k: e.get(k) for k in NOTE_FIELDS})
        rows.append([index[p]] + [e.get(k) for k in ENTRY_FIELDS])
    PER_NOTE.write_text(json.dumps({"notes": notes, "entry_fields": ENTRY_FIELDS, "entries": rows},
                                   default=str, separators=(",", ":")))
    DB.unlink(missing_ok=True)
    db = sqlite3.connect(DB)
    db.executescript("""
        CREATE TABLE notes(id INTEGER PRIMARY KEY, relative_path TEXT, title TEXT, tags TEXT,
                           created_date TEXT, modified_date TEXT, frontmatter TEXT, type TEXT);
        CREATE TABLE entries(row INTEGER PRIMARY KEY, note_id INTEGER, content_length INTEGER,
                             is_chunk INTEGER, chunk_index INTEGER, chunk_total INTEGER,
                             chunk_start INTEGER, chunk_end INTEGER);
        CREATE INDEX notes_type ON notes(type);
    """)
    with db:
        for i, n in enumerate(notes):
            fm = n["frontmatter"] or {}
            db.execute("INSERT INTO notes VALUES (?,?,?,?,?,?,?,?)",
                       (i, n["relative_path"], str(n["title"]), json.dumps(n["tags"], default=str),
                        str(n["created_date"]), str(n["modified_date"]), json.dumps(fm, default=str),
                        str(fm.get("type")) if fm.get("type") is not None else None))
        db.executemany("INSERT INTO entries VALUES (?,?,?,?,?,?,?,?)",
                       [(r, *row) for r, row in enumerate(rows)])
    db.close()
    return len(entries), len(notes)


def measure(variant):
    """Run in a child process: load one variant, report memory and time."""
    gc.collect()
    tracemalloc.start()
    t = time.perf_counter()
    if variant == "current":
        data = json.load(open(META))
    elif variant == "shared":
        data = share(json.load(open(META)))
    elif variant == "per_note":
        raw = json.load(open(PER_NOTE))
        notes = raw["notes"]
        data = [dict(notes[row[0]], **dict(zip(raw["entry_fields"], row[1:]))) for row in raw["entries"]]
        data = share(data)
    elif variant == "sqlite":
        import numpy as np
        db = sqlite3.connect(DB)
        note_of = np.fromiter((r[0] for r in db.execute("SELECT note_id FROM entries ORDER BY row")), dtype=np.int32)
        paths = [r[0] for r in db.execute("SELECT relative_path FROM notes ORDER BY id")]
        data = (note_of, paths, db)
    load_s = time.perf_counter() - t
    gc.collect()
    current, peak = tracemalloc.get_traced_memory()
    print(json.dumps({"variant": variant, "load_s": round(load_s, 2),
                      "memory_mb": round(current / 2**20, 1), "load_peak_mb": round(peak / 2**20, 1)}))


def per_search_costs():
    """What a search does with metadata today vs. against SQLite."""
    from temoa.server_filters import prefilter_paths
    from temoa.search_core import SearchOptions
    entries = json.load(open(META))
    db = sqlite3.connect(DB)

    def timeit(fn, n=20):
        ts = []
        for _ in range(n):
            t = time.perf_counter(); fn(); ts.append((time.perf_counter() - t) * 1000)
        return round(statistics.median(ts), 2)

    out = {
        # every search: hidden/inactive notes leave the pool
        "prefilter_status_only_ms": {"python_over_entries": timeit(lambda: prefilter_paths(entries, SearchOptions()))},
        "prefilter_type_film_ms": {"python_over_entries": timeit(
            lambda: prefilter_paths(entries, SearchOptions(include_types=["film"])))},
    }
    out["prefilter_type_film_ms"]["sql"] = timeit(
        lambda: db.execute("SELECT relative_path FROM notes WHERE type = 'film'").fetchall())
    rows = list(range(0, len(entries), max(1, len(entries) // 30)))[:30]
    q = ("SELECT n.relative_path, n.title, n.tags, n.created_date, n.modified_date, n.frontmatter, e.* "
         "FROM entries e JOIN notes n ON n.id = e.note_id WHERE e.row IN (%s)" % ",".join("?" * len(rows)))
    out["fetch_30_results_ms"] = {
        "python_list": timeit(lambda: [dict(entries[r]) for r in rows]),
        "sql_with_json_decode": timeit(lambda: [json.loads(x[5]) for x in db.execute(q, rows)]),
    }
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1:
        measure(sys.argv[1])
        sys.exit()
    n_entries, n_notes = write_alternatives()
    results = {"entries": n_entries, "notes": n_notes,
               "file_mb": {"current": round(META.stat().st_size / 2**20, 1),
                           "per_note": round(PER_NOTE.stat().st_size / 2**20, 1),
                           "sqlite": round(DB.stat().st_size / 2**20, 1)},
               "variants": []}
    for v in ("current", "shared", "per_note", "sqlite"):
        r = subprocess.run([sys.executable, __file__, v], capture_output=True, text=True, check=True)
        results["variants"].append(json.loads(r.stdout.strip().splitlines()[-1]))
    results["per_search"] = per_search_costs()
    PER_NOTE.unlink()
    DB.unlink()
    (HERE / "results.json").write_text(json.dumps(results, indent=1))
    print(json.dumps(results, indent=1))
