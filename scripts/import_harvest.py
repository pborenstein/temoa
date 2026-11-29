#!/usr/bin/env python3
"""Import harvested candidates as judgments, under judge "harvest".

Each candidate search is matched to its search log row by exact query and a
timestamp within 120 seconds (or by its log_id, when the transcript showed
one). Only "used" and "missed" suggestions are imported; "unopened" means
nothing is known about the result, so it stays unjudged. Paths are checked
against the log: used paths must be among the logged results, and every path
must exist in the vault; agent context files (CLAUDE.md, clauding/memory/,
and similar) are never imported. A "missed" path the log shows was returned becomes
"used": the agent opened or cited it, and the transcript output had been
filtered, so the harvester didn't see it returned.

Rejected judgments are listed in <index dir>/harvest-rejected.jsonl, one
{"search_id", "path", "reason"} object per line, written by hand after
review. They are never imported, and an import removes any already in the
log, so the file is the record of what review took out.

Safe to rerun: a path judged again by "harvest" replaces the earlier verdict.
"""
import argparse
import asyncio
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from temoa.config import Config  # noqa: E402
from temoa.search_log import SearchLog, search_log_path  # noqa: E402

MATCH_SECONDS = 120

# Files agents open for working context, never answers to a search; the
# harvester sees them opened and grep-surfaced and suggests "missed"
AGENT_CONTEXT = ("CLAUDE.md", "AGENTS.md", "clauding/memory/", "clauding/CONTEXT.md",
                 "clauding/history/", "clauding/hooks/", "clauding/transcripts/", ".claude/")


def load_rejected(path):
    """{(search_id, path): reason} from the review file, if there is one."""
    if not path.is_file():
        return {}
    rejected = {}
    for line in path.open():
        if line.strip():
            r = json.loads(line)
            rejected[(r["search_id"], r["path"])] = r.get("reason", "")
    return rejected


def is_agent_context(path):
    return any(path == p or (p.endswith("/") and path.startswith(p)) for p in AGENT_CONTEXT)


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def match_log_id(cand, log_rows):
    if cand.get("log_id"):
        return cand["log_id"]
    query = (cand.get("query") or "").strip()
    if not query or not cand.get("timestamp"):
        return None
    when = ts(cand["timestamp"])
    near = [(abs((ts(t) - when).total_seconds()), lid)
            for lid, t, q in log_rows
            if q.strip() == query and abs((ts(t) - when).total_seconds()) < MATCH_SECONDS]
    return min(near)[1] if near else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("candidates", nargs="?", type=Path,
                    help="candidates JSONL (default: <index dir>/candidates.jsonl)")
    ap.add_argument("--exclude-session", action="append", default=[], metavar="PREFIX",
                    help="skip searches from sessions whose id starts with PREFIX; repeatable")
    ap.add_argument("--dry-run", action="store_true", help="report without writing")
    args = ap.parse_args()

    config = Config()
    vault = Path(config.vault_path).expanduser().resolve()
    log_path = search_log_path(config.storage_dir)
    cand_path = args.candidates or Path(config.storage_dir) / "candidates.jsonl"
    rejected = load_rejected(Path(config.storage_dir) / "harvest-rejected.jsonl")

    db = sqlite3.connect(log_path)
    log_rows = db.execute("SELECT id, timestamp, query FROM searches").fetchall()
    results_of = {lid: {r.get("path") for r in json.loads(res or "[]")}
                  for lid, res in db.execute("SELECT id, results FROM searches")}
    db.close()

    log = SearchLog(log_path)
    asyncio.run(log.init())

    imported = unmatched = 0
    skipped = []
    for line in cand_path.open():
        cand = json.loads(line)
        if any(cand.get("session", "").startswith(p) for p in args.exclude_session):
            continue
        wanted = [c for c in cand.get("candidates", []) if c.get("suggested") in ("used", "missed")]
        if not wanted:
            continue
        log_id = match_log_id(cand, log_rows)
        if log_id is None:
            unmatched += 1
            print(f"no log row: {cand.get('timestamp', '')[:16]} {cand.get('query')!r}", file=sys.stderr)
            continue
        returned = results_of.get(log_id, set())
        judgments = []
        for c in wanted:
            path, verdict = c["path"], c["suggested"]
            if (log_id, path) in rejected:
                skipped.append((log_id, path, f"rejected in review: {rejected[(log_id, path)]}"))
            elif is_agent_context(path):
                skipped.append((log_id, path, "agent context file, not a search answer"))
            elif not (vault / path).is_file():
                skipped.append((log_id, path, "not a file in the vault"))
            elif verdict == "used" and path not in returned:
                skipped.append((log_id, path, "used but not in the logged results"))
            else:
                if verdict == "missed" and path in returned:
                    # opened or cited, and the log shows Temoa returned it: the
                    # transcript output was filtered, so the harvester missed it
                    verdict = "used"
                judgments.append({"path": path, "verdict": verdict,
                                  "found_by": "temoa" if verdict == "used" else
                                  ("grep" if c.get("grep") else "other")})
        if judgments and not args.dry_run:
            asyncio.run(log.judge(log_id, judgments, judge="harvest", session=cand.get("session")))
        if judgments:
            imported += 1
            n_used = sum(j["verdict"] == "used" for j in judgments)
            print(f"search {log_id:>4}: {n_used} used, {len(judgments) - n_used} missed  {cand.get('query', '')[:50]}")

    removed = 0
    if rejected and not args.dry_run:
        db = sqlite3.connect(log_path)
        for search_id, path in rejected:
            removed += db.execute("DELETE FROM judgments WHERE judge = 'harvest' AND search_id = ? AND path = ?",
                                  (search_id, path)).rowcount
        db.commit()
        db.close()

    for log_id, path, why in skipped:
        print(f"skipped search {log_id}: {path} ({why})", file=sys.stderr)
    verb = "would import" if args.dry_run else "imported"
    print(f"{verb} judgments for {imported} searches; {unmatched} unmatched, {len(skipped)} paths skipped"
          + (f"; removed {removed} rejected judgments" if removed else ""), file=sys.stderr)


if __name__ == "__main__":
    main()
