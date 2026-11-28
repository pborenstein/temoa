---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-11-28
last_commit: a837f2d
branch: main
---

# Current Context

## Current Focus

Miss analysis done (MISS-ANALYSIS.md): the cross-encoder scored titles only,
and incremental reindex drops chunking. Settings built, defaults unchanged,
waiting on Philip.

## Active Tasks

- [x] MODERNIZATION steps 1-7 (Entries 107-112)
- [x] Search-quality Phase 1: caller, session, served_by, log id
- [x] Ranking: final order = cross-encoder + time boost (`8256bd2`)
- [x] Candidate pool: 100 tried, measured, reverted to `limit × 3` (setting kept)
- [x] Phase 2: `judgments` table, `temoa judge <id>`, skill step
- [x] Phase 3: `temoa eval` built; first run in SEARCH-QUALITY-PLAN.md (pool 100 not better; semantic > hybrid)
- [ ] Hybrid advice in the skill: revisit when ~50 searches are judged
- [x] Misses analyzed: two defects, settings `search.rerank_text`, `index.enable_chunking` (Entry 118)
- [ ] Philip: turn on `search.rerank_text: content`? turn on `index.enable_chunking` and rebuild (36 min)?
- [ ] Step 8: `--type` (and `--tag`/`--prop`) as pre-filters; lower priority now
- [x] Harvest re-run: 122 searches; 23 imported as judgments under `harvest` (`scripts/import_harvest.py`)

## Blockers

None

## Context

- Restart the server after any `.py` change, or the CLI falls back to ~4.5 s:
  `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`. It runs this checkout
- Served search ~0.3 s; server on `0.0.0.0` for LAN/Tailscale
- Tests: `TEMOA_SEARCH_LOG` and `TEMOA_NO_SERVER` set in conftest; `test_cli.py`
  holds parity and server-path tests (`via_server` fixture)
- Daily notes are included by default (documented; skill corrected)
- Real log: 507 rows; `judgments` holds 25 searches (judge `harvest` 23, `agent` 2)
- Unpushed: temoa main (since `733db08`), tlatecpana `f989fa5`

## Next Session

Philip decides the two settings in MISS-ANALYSIS.md. If content reranking goes
on: set it in config, restart the server, update docs' default columns and the
timing (semantic ~0.6 s). A scratch chunked index is in this session's
scratchpad (`chunked-index/`, `config-chunked.json`) if more evals are wanted.
