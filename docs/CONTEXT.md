---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-05
last_commit: a75549c
branch: main
---

# Current Context

## Current Focus

Session 2026-12-05, committed on main (68663a4..a75549c), not pushed:

- Reranker on CPU: on MPS the process grew ~0.3 GB per search (eval died at 20 GB, server 1.8 to 8.2 GB in 20 searches); on CPU flat at the same speed
- DEC-117 hybrid is the default (Philip's call); `--hybrid/--semantic`
- DEC-118 filtered searches skip the default `min_score`
- DEC-119 status filter before retrieval (no rank changes on 54 searches)
- Time boost follows symlinked notes (`L/character-based-ai-agent-systems.md` links into tequitl); it is not a garbled judged path

## Active Tasks

- [ ] Chronicle entry for the 2026-12-05 session
- [ ] Review Priority 3+ (`ARCHITECTURAL-REVIEW-2026-12.md`): models and chunking, storage and structure

## Blockers

None.

## Context

- Eval on 54 judged searches: right note first in 42 of 53 in both modes; recall@10 hybrid 0.815, semantic 0.765; floods hybrid 0, semantic 4. One `--mode` per process; ±1 is noise
- 1002 (`~/Obsidian/1002`, 1,004 books, 140k chunks, MiniLM) is the scale test bed: `temoa search --vault ~/Obsidian/1002` runs in-process
- The `:45` cron reindexes amoxtli from the working tree: test before `:45`, don't restart during it. After any `.py` change: `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`
- `~/.local/bin/temoa` is an editable uv tool install of this repo
- Probe searches: `TEMOA_CALLER=probe` keeps them out of judge-batch
- Don't ask Philip to grade results; report in plain words, not MRR (memory: feedback-no-manual-grading)

## Next Session

Write the 2026-12-05 chronicle entry, then Review Priority 3: models and chunking.
