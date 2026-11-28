---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-11-28
last_commit: 29f8791
branch: test-log-isolation
---

# Current Context

## Current Focus

`temoa search` now goes through the warm server (DEC-105, DEC-106). Next:
search-quality Phase 1 on top of the server path, then cleanup.

## Active Tasks

- [x] MODERNIZATION steps 1-5 (Entries 107-109)
- [x] CLI flags for tag, prop, file, exclude-path filters
- [x] Step 6: Phase 1 identity columns; log id in output; `--session`, `temoa log --session`
- [ ] Phase 2: `judgments` table + `temoa judge <id>`; one step in temoa-search skill
- [x] Step 7: UI leftovers removed; README, CLI, ARCHITECTURE, DEPLOYMENT, SEARCH-MECHANISMS rewritten
- [ ] Ranking bug: time boost re-sorts by first-stage score after reranking
- [ ] Daily notes: default exclusion, or fix the skill's claim
- [ ] Step 8: `--type` (and `--tag`/`--prop`) as pre-filters
- [ ] Review candidates (`scripts/show_candidates.py`) (Philip)

## Blockers

None

## Context

- Restart the server after any `.py` change, or the CLI falls back to ~4.5 s:
  `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`. It runs this checkout
- Branch `test-log-isolation`, not merged or pushed. nahuatl-frontmatter and
  tlatecpana `main` each 1 ahead, unpushed
- Tests: `TEMOA_SEARCH_LOG` and `TEMOA_NO_SERVER` set in conftest; `test_cli.py`
  holds parity and server-path tests (`via_server` fixture)
- Only BM25 is cached in memory; embeddings are read per query (~30 ms)
- Real log: 505 rows, clean

## Next Session

Philip decides the two open questions (ranking order fix, daily-note
default). Then search-quality Phase 2: `judgments` table and `temoa judge`.
