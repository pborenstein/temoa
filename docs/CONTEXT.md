---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-11-28
last_commit: 41585b8
branch: main
---

# Current Context

## Current Focus

Content reranking and chunking are on for amoxtli (Entry 119); incremental
reindex corruption of chunked notes is fixed. Next: re-measure with eval and
let judgments accumulate.

## Active Tasks

- [x] MODERNIZATION steps 1-7 (Entries 107-112)
- [x] Search-quality Phase 1: caller, session, served_by, log id
- [x] Ranking: final order = cross-encoder + time boost (`8256bd2`)
- [x] Candidate pool: 100 tried, measured, reverted to `limit × 3` (setting kept)
- [x] Phase 2: `judgments` table, `temoa judge <id>`, skill step
- [x] Phase 3: `temoa eval` built; first run in SEARCH-QUALITY-PLAN.md (pool 100 not better; semantic > hybrid)
- [ ] Hybrid advice in the skill: revisit when ~50 searches are judged
- [x] Misses analyzed: two defects, settings `search.rerank_text`, `index.enable_chunking` (Entry 118)
- [x] Content reranking and chunking on; chunked index installed; reindex merge fixed (Entry 119)
- [ ] Step 8: `--type` (and `--tag`/`--prop`) as pre-filters; lower priority now
- [x] Harvest re-run: 122 searches; 23 imported as judgments under `harvest` (`scripts/import_harvest.py`)

## Blockers

None

## Context

- Restart the server after any `.py` change, or the CLI falls back to ~4.5 s:
  `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`. It runs this checkout
- Served search ~0.7 s semantic, ~1.5 s hybrid (content reranking); server on `0.0.0.0`
- Tests: `TEMOA_SEARCH_LOG` and `TEMOA_NO_SERVER` set in conftest; `test_cli.py`
  holds parity and server-path tests (`via_server` fixture)
- Daily notes are included by default (documented; skill corrected)
- Real log: 507 rows; `judgments` holds 25 searches (judge `harvest` 23, `agent` 2)
- Unpushed: temoa main (since `733db08`), tlatecpana `f989fa5`

## Next Session

Run `temoa eval` against the live index (one `--mode` at a time; MPS memory)
to confirm the new baseline. Watch cron's reindex log for timing. Backups of
the pre-chunking index and config are in this session's scratchpad.
