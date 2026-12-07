"""Pool test-index results for the judged searches into a judge-batch.

    TEMOA_CONFIG_PATH=<test config> TEMOA_SEARCH_LOG=<live log> \
        uv run python scripts/pool_indexes.py run <out.json>
        Replay every judged search, semantic and hybrid, top 10; write
        {search_id: [paths]} to out.json.

    uv run python scripts/pool_indexes.py batch <out1.json> [<out2.json> ...]
        Union the runs, drop notes already graded for that search, write
        batch-NN.txt and key.json to the live index's judge-batch/ in the
        format `scripts/judge_batch.py record` reads. The batches do not say
        which index returned a note.
"""
import json
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))


def run(out):
    from temoa.config import Config
    from temoa.search_core import SearchOptions, SearchServices, build_time_scorer, run_search
    from temoa.search_log import SearchLog, search_log_path
    from temoa.synthesis import SynthesisClient
    from temoa.reranker import CrossEncoderReranker, rerank_model_name

    config = Config()
    log = SearchLog(search_log_path(config.storage_dir))
    judged = log.judged_searches(None)
    client = SynthesisClient(vault_path=config.vault_path, model=config.default_model,
                             storage_dir=config.storage_dir)
    services = SearchServices(reranker=CrossEncoderReranker(rerank_model_name(config)),
                              time_scorer=build_time_scorer(config))
    pooled = {}
    for s in judged:
        paths = []
        for hybrid in (False, True):
            opts = SearchOptions(limit=10, hybrid=hybrid, rerank=True, time_boost=True)
            o = run_search(client, s["query"], opts, config=config, vault_path=config.vault_path,
                           vault_name=config.vault_name, services=services)
            paths += [r.get("relative_path") for r in o.results]
        pooled[s["search_id"]] = {"query": s["query"], "paths": list(dict.fromkeys(paths))}
    Path(out).write_text(json.dumps(pooled, indent=1))
    print(f"{len(pooled)} searches, model {config.default_model}, index {config.storage_dir}")


def batch(outs):
    import judge_batch as jb
    from temoa.config import Config
    from temoa.search_log import search_log_path

    config = Config()
    vault = Path(config.vault_path).expanduser().resolve()
    work = Path(config.storage_dir) / "judge-batch"
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        sys.exit(f"{work} is not empty")
    runs = [json.loads(Path(o).read_text()) for o in outs]
    db = sqlite3.connect(search_log_path(config.storage_dir))
    key, chunks, cur, n = [], [], [], 0
    for sid in sorted(set().union(*runs), key=int):
        query = next(r[sid]["query"] for r in runs if sid in r)
        paths = list(dict.fromkeys(p for r in runs for p in r.get(sid, {}).get("paths", [])))
        graded = {row[0] for row in db.execute("SELECT path FROM judgments WHERE search_id = ?", (int(sid),))}
        paths = [p for p in paths if p and p not in graded and (vault / p).is_file()]
        if not paths:
            continue
        lines = [f"### Q{sid}: {query}"]
        for p in paths:
            n += 1
            key.append({"id": n, "search_id": int(sid), "query": query, "path": p})
            t, d, b = jb.excerpt(vault, p)
            lines.append(f"[{n}] {p}\n  title: {t}\n  desc: {d}\n  text: {b}")
        cur.append("\n".join(lines))
        if sum(len(x) for x in cur) > jb.BATCH_CHARS:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    for i, c in enumerate(chunks, 1):
        (work / f"batch-{i:02d}.txt").write_text("\n\n".join(c), encoding="utf-8")
    (work / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    print(f"{n} notes to grade in {len(chunks)} batches: {work}")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("run", "batch"):
        sys.exit(__doc__)
    {"run": lambda: run(sys.argv[2]), "batch": lambda: batch(sys.argv[2:])}[sys.argv[1]]()
