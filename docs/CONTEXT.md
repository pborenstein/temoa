---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-04
last_commit: 34b43bb
branch: main
---

# Current Context

## Current Focus

Review Priority 2 is done (Entries 127-128; DEC-113 to DEC-116). Temoa is one vault per server, threaded, with
filters before retrieval. Committed on main, not pushed.

## Active Tasks

- [ ] Decide whether filtered searches should relax `min_score` (0.3 empties narrow filters: all 6 poems below it for "memories of childhood")
- [ ] Status filter (`inactive`, `hidden`) before retrieval; measure with `temoa eval`
- [ ] Grow the judged set to about 50 with `/tlatecpana:judge-batch` (39 now), then decide hybrid vs semantic default
- [ ] Review Priority 3+ (`ARCHITECTURAL-REVIEW-2026-12.md`): models and chunking, storage and structure

## Blockers

None.

## Context

- Eval baseline on 39 judged searches: right note first in 32 of 39 semantic (2 floods), 30 of 39 hybrid (0). One `--mode` per process; ±1 is noise. Compare per-search ranks on one index: stash, eval, pop, eval, between `:45` crons
- 1002 (`~/Obsidian/1002`, 1,004 books, 140k chunks, MiniLM) is the scale test bed: `temoa search --vault ~/Obsidian/1002` runs in-process. Warm medians 0.50 s semantic, 0.51 s hybrid. Benchmark: load `SynthesisClient` once, time `run_search()`
- `~/.config/temoa/config.json` still has a `vaults` list; it is ignored since DEC-114
- The `:45` cron reindexes amoxtli from the working tree: test before `:45`, don't restart during it. After any `.py` change: `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`
- Don't ask Philip to grade results; report in plain words, not MRR (memory: feedback-no-manual-grading)

## Next Session

Settle `min_score` for filtered searches and move the status filter before retrieval, each with an eval; then judge-batch
toward 50 and the hybrid-vs-semantic call.
