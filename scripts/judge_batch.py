#!/usr/bin/env python3
"""Batch relevance judging by Claude, for growing the eval's test set.

Agents rarely record `temoa judge` calls (they filter search output), so a
Claude session grades searches in batches instead. Two steps:

    uv run python scripts/judge_batch.py prepare [--searches 15]
        Pick real, unjudged searches from the log, rerun each under the
        configurations being compared, and write excerpt batches of every
        top-10 note nobody has graded yet (pooling) to <index dir>/judge-batch/.

    (Claude reads batch-NN.txt and writes verdicts.txt: one line per note,
     "<id> R|N <short reason>", R = would help with what the query asks.)

    uv run python scripts/judge_batch.py record
        Store the verdicts as judgments under judge "claude" and append the
        reasons to <index dir>/claude-judgments.jsonl.

Searches are skipped when they come from a session run in this repo (Temoa's
own development and testing), errored, returned nothing, asked for fewer than
5 or more than 20 results (probes, tools, tests), run longer than 100
characters (pasted passages), come from a caller named like "*probe*"
(development probes), or repeat a query already judged. Run one
`prepare` at a time: it loads the models once and runs both modes in-process.
"""
import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from temoa.config import Config  # noqa: E402
from temoa.search_log import SearchLog, search_log_path  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
TRANSCRIPTS = Path.home() / ".claude" / "projects"
DEPTH = 10
MAX_QUERY = 100  # longer queries are pasted passages, not questions
EXCERPT_CHARS = 500
BATCH_CHARS = 14000
# (mode, rerank_text) pairs to pool; the live default plus the alternative
CONFIGS = [("semantic", None), ("hybrid", None)]


def repo_sessions() -> set[str]:
    """Session ids of Claude Code transcripts recorded in this repo."""
    slug = str(REPO).replace("/", "-")
    d = TRANSCRIPTS / slug
    return {p.stem for p in d.glob("*.jsonl")} if d.is_dir() else set()


def candidates(db: sqlite3.Connection, limit: int) -> list[dict]:
    db.row_factory = sqlite3.Row
    judged_queries = {r[0].strip().lower() for r in db.execute(
        "SELECT DISTINCT s.query FROM judgments j JOIN searches s ON s.id = j.search_id")}
    skip_sessions = repo_sessions()
    picked, seen = [], set()
    for r in db.execute("""SELECT * FROM searches WHERE error IS NULL AND result_count > 0
                           ORDER BY id DESC"""):
        q = (r["query"] or "").strip()
        key = q.lower()
        if not q or key in judged_queries or key in seen:
            continue
        # agents ask for 5-20 results; fewer is a narrow probe, more is a
        # tool or a test run (resonance, project checks, pool experiments)
        if r["session"] in skip_sessions or not 5 <= (r["limit"] or 10) <= 20 or len(q) > MAX_QUERY:
            continue
        # development probes (TEMOA_CALLER=...-probe); curl probes carry no session
        if "probe" in (r["caller"] or ""):
            continue
        seen.add(key)
        picked.append({"search_id": r["id"], "query": q})
        if len(picked) >= limit:
            break
    return picked


def excerpt(vault: Path, rel: str) -> tuple[str, str, str]:
    from nahuatl_frontmatter import parse_content
    text = (vault / rel).read_text(encoding="utf-8", errors="ignore")
    try:
        meta, body = parse_content(text)
        meta = meta or {}
    except Exception:
        meta, body = {}, text
    title = str(meta.get("title") or Path(rel).stem)
    desc = " ".join(str(meta.get("description") or "").split())[:200]
    return title, desc, re.sub(r"\s+", " ", body).strip()[:EXCERPT_CHARS]


def prepare(args, config, log_path):
    from temoa.search_core import SearchOptions, SearchServices, build_time_scorer, run_search
    from temoa.synthesis import SynthesisClient

    vault = Path(config.vault_path).expanduser().resolve()
    work = Path(config.storage_dir) / "judge-batch"
    if work.exists() and any(work.iterdir()) and not args.force:
        sys.exit(f"{work} has an unrecorded batch; run 'record' first, or --force")
    work.mkdir(parents=True, exist_ok=True)
    for f in work.iterdir():
        f.unlink()

    db = sqlite3.connect(log_path)
    searches = candidates(db, args.searches)
    if not searches:
        print("No new searches to judge.")
        return
    client = SynthesisClient(vault_path=config.vault_path, model=config.default_model,
                             storage_dir=config.storage_dir)
    services = SearchServices(time_scorer=build_time_scorer(config))

    items, key = [], []
    for s in searches:
        pooled = []
        for mode, rerank_text in CONFIGS:
            opts = SearchOptions(limit=DEPTH, hybrid=mode == "hybrid", rerank=True,
                                 time_boost=True, rerank_text=rerank_text)
            out = run_search(client, s["query"], opts, config=config, vault_path=config.vault_path,
                             vault_name=config.vault_name, services=services)
            pooled += [r.get("relative_path") for r in out.results]
        graded = {r[0] for r in db.execute("SELECT path FROM judgments WHERE search_id = ?", (s["search_id"],))}
        paths = [p for p in dict.fromkeys(pooled) if p and p not in graded and (vault / p).is_file()]
        items.append((s, paths))

    n, batch, bno = 0, [], 0
    def flush():
        nonlocal batch, bno
        if batch:
            bno += 1
            (work / f"batch-{bno:02d}.txt").write_text("\n\n".join(batch), encoding="utf-8")
            batch = []
    for s, paths in items:
        lines = [f"### Q{s['search_id']}: {s['query']}"]
        for p in paths:
            n += 1
            key.append({"id": n, "search_id": s["search_id"], "query": s["query"], "path": p})
            t, d, b = excerpt(vault, p)
            lines.append(f"[{n}] {p}\n  title: {t}\n  desc: {d}\n  text: {b}")
        batch.append("\n".join(lines))
        if sum(len(x) for x in batch) > BATCH_CHARS:
            flush()
    flush()
    (work / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    print(f"{len(searches)} searches, {n} notes to grade in {bno} batches: {work}")
    print("Write verdicts to verdicts.txt there, one line per note: '<id> R|N <reason>'")


def record(args, config, log_path):
    work = Path(config.storage_dir) / "judge-batch"
    key_path, verdict_path = work / "key.json", work / "verdicts.txt"
    if not key_path.exists() or not verdict_path.exists():
        sys.exit(f"need {key_path} and {verdict_path}")
    key = {k["id"]: k for k in json.loads(key_path.read_text())}
    verdicts, problems = {}, []
    for line in verdict_path.read_text().splitlines():
        if not line.strip():
            continue
        m = re.match(r"(\d+)\s+([RN])\s*(.*)$", line.strip())
        if not m:
            problems.append(f"can't read: {line}")
            continue
        verdicts[int(m.group(1))] = (m.group(2) == "R", m.group(3))
    missing = sorted(set(key) - set(verdicts))
    extra = sorted(set(verdicts) - set(key))
    if missing:
        problems.append(f"no verdict for ids {missing[:20]}{'...' if len(missing) > 20 else ''}")
    if extra:
        problems.append(f"verdicts for unknown ids {extra[:20]}")
    if problems:
        sys.exit("nothing recorded:\n" + "\n".join(problems))

    db = sqlite3.connect(log_path)
    by_search, reasons = {}, []
    for i, k in key.items():
        relevant, reason = verdicts[i]
        returned = {r.get("path") for r in json.loads(
            db.execute("SELECT results FROM searches WHERE id = ?", (k["search_id"],)).fetchone()[0] or "[]")}
        verdict = "irrelevant" if not relevant else ("used" if k["path"] in returned else "missed")
        by_search.setdefault(k["search_id"], []).append(
            {"path": k["path"], "verdict": verdict,
             "found_by": None if verdict == "irrelevant" else ("temoa" if verdict == "used" else "other")})
        reasons.append({"search_id": k["search_id"], "query": k["query"], "path": k["path"],
                        "relevant": relevant, "reason": reason})
    db.close()

    if args.dry_run:
        print(f"would record {len(key)} verdicts for {len(by_search)} searches")
        return
    log = SearchLog(log_path)

    log.init()
    for sid, js in by_search.items():
        log.judge(sid, js, judge="claude", session="judge-batch")
    with open(Path(config.storage_dir) / "claude-judgments.jsonl", "a", encoding="utf-8") as f:
        for r in reasons:
            f.write(json.dumps(r) + "\n")
    for f in work.iterdir():
        f.unlink()
    n_rel = sum(1 for r in reasons if r["relevant"])
    print(f"recorded {len(key)} verdicts ({n_rel} relevant) for {len(by_search)} searches")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare", help="pick searches and write excerpt batches")
    p.add_argument("--searches", type=int, default=15, help="how many searches (default 15)")
    p.add_argument("--force", action="store_true", help="discard an unrecorded batch")
    r = sub.add_parser("record", help="store verdicts.txt as judge 'claude'")
    r.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    config = Config()
    log_path = search_log_path(config.storage_dir)
    {"prepare": prepare, "record": record}[args.cmd](args, config, log_path)


if __name__ == "__main__":
    main()
