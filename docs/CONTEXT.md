---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-04
last_commit: 7c37a61
branch: main
---

# Current Context

## Current Focus

Acting on the v2.3.0 architecture review. Priority 2's vault/model fixes and threaded server handlers are done
(DEC-113, Entry 127). Next: drop multi-vault (DEC-114), then stop reading whole notes for descriptions.
Committed on main, not pushed.

## Active Tasks

- [ ] Drop multi-vault: server serves the configured vault only; `--vault PATH` stays on local CLI commands (DEC-114)
- [ ] Descriptions: read frontmatter only, for final results only. Time on 1002, check with `temoa eval` on amoxtli
- [ ] Review Priority 2, the rest: metadata-mask pre-filters; stdlib `sqlite3` for the log; hybrid's second query embedding and per-hit metadata scan
- [ ] Grow the judged set to about 50 with `/tlatecpana:judge-batch` (39 now), then decide hybrid vs semantic default

## Blockers

None.

## Context

- Eval baseline on 39 judged searches: right note first in 32 of 39 semantic (2 floods), 29 of 39 hybrid. One `--mode` per process; ±1 is noise
- 1002 (`~/Obsidian/1002`, 1,003 Gutenberg books, 140k chunks, MiniLM) is a scale test bed, not a quality one: warm search 0.9-1.6 s semantic, 1.7-2.5 s hybrid; ~40% is `_get_content_description`. Its duplicate `text-files/` lives at `~/Obsidian/1002-text-files/`. Benchmark script pattern: load `SynthesisClient` once, time `run_search()`
- The `:45` cron reindexes amoxtli from the working tree: test edits before `:45`, don't restart the server during it. After any `.py` change: `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`
- Don't ask Philip to grade results; report in plain words, not MRR (memory: feedback-no-manual-grading)
- Don't rebuild A3 or A5 without a new idea (DEC-111)

## Next Session

Remove multi-vault per DEC-114 (this reverses `--vault NAME` from 39252c1), then the description fix, timing it on 1002.
