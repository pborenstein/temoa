"""Compare rank_bm25 (BM25Index) with the FTS5 prototype on the live amoxtli vault.

Measured the code before the switch: it needs BM25Index on rank_bm25, so run it
from a checkout of 2c698e3: uv run python scripts/experiments/fts5/compare.py
Builds both indexes under this folder (rb/, fts.db: delete afterwards), writes
results.json and prints it. Takes about 5 minutes with the reranker.
"""
import json
import random
import sqlite3
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from temoa.bm25_index import BM25Index
from temoa.config import Config, apply_index_settings
from temoa.engine.vault_reader import glob_match
from temoa.evaluation import score_query
from temoa.search_core import SearchOptions, SearchServices, build_time_scorer, run_search
from temoa.search_log import SearchLog, search_log_path
from temoa.synthesis import SynthesisClient, _to_bm25_documents
from fts5_index import Fts5Index

out = {}
cfg = Config()
vault = Path(cfg.vault_path).expanduser().resolve()
client = SynthesisClient(vault_path=cfg.vault_path, model=cfg.default_model, storage_dir=cfg.storage_dir)
apply_index_settings(client, cfg)

# --- documents, as reindex builds them (whole notes) -----------------------
t = time.perf_counter()
docs = _to_bm25_documents(client.reader.read_vault(enable_chunking=False, show_progress=False))
out["read_vault_s"] = round(time.perf_counter() - t, 2)
out["documents"] = len(docs)

# --- build -------------------------------------------------------------------
rb_dir = HERE / "rb"
rb_dir.mkdir(exist_ok=True)
rb = BM25Index(rb_dir)
t = time.perf_counter(); rb.build(docs); out["rb_build_s"] = round(time.perf_counter() - t, 2)
fts = Fts5Index(HERE / "fts.db")
t = time.perf_counter(); fts.build(docs); out["fts_build_s"] = round(time.perf_counter() - t, 2)
out["rb_disk_mb"] = round(sum(p.stat().st_size for p in rb_dir.glob("*.pkl")) / 2**20, 1)
out["fts_disk_mb"] = round((HERE / "fts.db").stat().st_size / 2**20, 1)

# --- cold load: what a server start or a reload after reindex pays ----------
rb2 = BM25Index(rb_dir)
t = time.perf_counter(); rb2.load(); out["rb_load_s"] = round(time.perf_counter() - t, 2)
fts2 = Fts5Index(HERE / "fts.db")
t = time.perf_counter(); fts2.search("temoa", limit=1); out["fts_open_first_query_s"] = round(time.perf_counter() - t, 3)

# --- incremental update of 20 notes vs the full rebuild reindex does today ---
random.seed(0)
changed = random.sample(docs, 20)
t = time.perf_counter(); fts.update(changed, deleted_paths=[]); out["fts_update_20_s"] = round(time.perf_counter() - t, 3)
assert sqlite3.connect(HERE / "fts.db").execute("SELECT count(*) FROM notes").fetchone()[0] == len(docs)

# --- queries: judged set + recent distinct logged queries --------------------
log = SearchLog(search_log_path(cfg.storage_dir))
judged = log.judged_searches(None)
excludes = (cfg._config.get("index", {}) or {}).get("exclude", []) or []
for s in judged:
    s["relevant"] = {p for p in s["relevant"] if (vault / p).is_file() and not any(glob_match(p, x) for x in excludes)}
db = sqlite3.connect(search_log_path(cfg.storage_dir))
recent = [r[0] for r in db.execute(
    "SELECT query FROM searches WHERE query IS NOT NULL AND length(query) BETWEEN 2 AND 100 "
    "GROUP BY lower(query) ORDER BY max(id) DESC LIMIT 300")]
queries = list(dict.fromkeys([s["query"] for s in judged] + recent))
out["queries"] = len(queries)


def timed(engine, q, limit=30):
    t = time.perf_counter()
    r = engine.search(q, limit=limit)
    return (time.perf_counter() - t) * 1000, [x["relative_path"] for x in r]


lat = {"rb": [], "fts": []}
overlap10, top1_same, both_empty = [], 0, 0
for q in queries:
    a_ms, a = timed(rb, q)
    b_ms, b = timed(fts, q)
    lat["rb"].append(a_ms); lat["fts"].append(b_ms)
    if not a and not b:
        both_empty += 1
        continue
    overlap10.append(len(set(a[:10]) & set(b[:10])) / max(1, min(10, max(len(a[:10]), len(b[:10])))))
    top1_same += bool(a and b and a[0] == b[0])
n = len(queries) - both_empty
out["latency_ms"] = {k: {"median": round(statistics.median(v), 1), "p90": round(sorted(v)[int(len(v) * .9)], 1)}
                     for k, v in lat.items()}
out["agreement"] = {"top10_overlap_mean": round(statistics.mean(overlap10), 3), "top1_same": f"{top1_same}/{n}"}

# --- file filter (prefiltered searches) --------------------------------------
subset = [d["relative_path"] for d in docs if d["relative_path"].startswith("Reference/")]
t = time.perf_counter(); rb.search("film noir", limit=30, file_filter=subset); rb_ff = time.perf_counter() - t
t = time.perf_counter(); fts.search("film noir", limit=30, file_filter=subset); fts_ff = time.perf_counter() - t
out["file_filter_ms"] = {"subset": len(subset), "rb": round(rb_ff * 1000, 1), "fts": round(fts_ff * 1000, 1)}

# --- recall on the judged searches -------------------------------------------
from temoa.reranker import CrossEncoderReranker, rerank_model_name
services = SearchServices(reranker=CrossEncoderReranker(rerank_model_name(cfg)), time_scorer=build_time_scorer(cfg))


def evaluate(engine, mode):
    client.bm25_index = engine
    scores, ms = [], []
    for s in judged:
        opts = SearchOptions(limit=10, hybrid=mode == "hybrid", bm25_only=mode == "bm25", rerank=True, time_boost=True)
        o = run_search(client, s["query"], opts, config=cfg, vault_path=cfg.vault_path,
                       vault_name=cfg.vault_name, services=services)
        ms.append(o.total_ms)
        scores.append(score_query(s["search_id"], s["query"], [r.get("relative_path") for r in o.results],
                                  s["relevant"], s["irrelevant"]))
    sc = [q for q in scores if q.relevant]
    return {"recall@10": round(statistics.mean(q.recall for q in sc), 4),
            "mrr": round(statistics.mean(q.rr for q in sc), 4),
            "right_first": sum(q.rr == 1.0 for q in sc),
            "floods": sum(1 for q in scores if q.flooded),
            "median_ms": round(statistics.median(ms)),
            "per_query": {q.search_id: (q.recall, q.rr) for q in sc}}


ev = {}
for mode in ("bm25", "hybrid"):
    for name, engine in (("rb", rb), ("fts", fts)):
        ev[f"{mode}/{name}"] = evaluate(engine, mode)
for mode in ("bm25", "hybrid"):
    a, b = ev[f"{mode}/rb"]["per_query"], ev[f"{mode}/fts"]["per_query"]
    ev[f"{mode}/diff"] = {"fts_better": sum(b[k][0] > a[k][0] for k in a), "fts_worse": sum(b[k][0] < a[k][0] for k in a)}
out["eval"] = {k: {kk: vv for kk, vv in v.items() if kk != "per_query"} for k, v in ev.items()}
out["eval_searches"] = len([s for s in judged if s["relevant"]])

(HERE / "results.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
