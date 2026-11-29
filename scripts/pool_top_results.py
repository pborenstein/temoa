"""Top results of each reranking setting for every judged search, for pooled judging.

Pooled judging: before comparing two settings, grade every note either one puts
in its top 10, so neither is scored against judgments that only cover the
other's results. Run one mode per process (MPS memory):

    uv run python scripts/pool_top_results.py semantic pool-semantic.json
    uv run python scripts/pool_top_results.py hybrid pool-hybrid.json

Output: {search_id: {"query": ..., "<mode>-title": [paths], "<mode>-content": [paths]}}.
Notes not yet judged are the ones to grade (2026-11-29: Claude graded 320,
recorded under judge "claude", reasons in <index dir>/claude-judgments.jsonl).
"""
import asyncio, json, sys
from pathlib import Path
from temoa.config import Config
from temoa.search_core import SearchOptions, SearchServices, build_time_scorer, run_search
from temoa.search_log import SearchLog, search_log_path
from temoa.synthesis import SynthesisClient

mode, out = sys.argv[1], sys.argv[2]
config = Config()
vc = config.get_default_vault()
log = SearchLog(search_log_path(config.storage_dir))
async def load():
    await log.init()
    return await log.judged_searches(None)
judged = asyncio.run(load())
client = SynthesisClient(vault_path=config.vault_path, model=vc.get("model") or config.default_model, storage_dir=config.storage_dir)
services = SearchServices(time_scorer=build_time_scorer(config))
res = {}
for t in ("title", "content"):
    for s in judged:
        o = SearchOptions(limit=10, hybrid=mode == "hybrid", rerank=True, time_boost=True, rerank_text=t)
        r = run_search(client, s["query"], o, config=config, vault_path=config.vault_path, vault_name=vc["name"], services=services)
        res.setdefault(str(s["search_id"]), {"query": s["query"]})[f"{mode}-{t}"] = [x.get("relative_path") for x in r.results]
json.dump(res, open(out, "w"), indent=1)
print(len(res))
