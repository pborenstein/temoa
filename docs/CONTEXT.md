---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-11-28
last_commit: a837f2d
branch: main
---

# Current Context

## Current Focus

Phase 3: `temoa eval`. 25 searches are judged (23 harvested, 2 agent), so
the ranking-order and candidate-pool changes can now be measured.

## Active Tasks

- [x] MODERNIZATION steps 1-7 (Entries 107-112)
- [x] Search-quality Phase 1: caller, session, served_by, log id
- [x] Ranking: final order = cross-encoder + time boost (`8256bd2`)
- [x] Candidate pool: at least 100 (`search.candidate_pool`, `6128178`)
- [x] Phase 2: `judgments` table, `temoa judge <id>`, skill step
- [x] Phase 3: `temoa eval` built; first run in SEARCH-QUALITY-PLAN.md (pool 100 not better; semantic > hybrid)
- [ ] Step 8: `--type` (and `--tag`/`--prop`) as pre-filters; lower priority now
- [x] Harvest re-run: 122 searches; 23 imported as judgments under `harvest` (`scripts/import_harvest.py`)

## Blockers

None

## Context

- Restart the server after any `.py` change, or the CLI falls back to ~4.5 s:
  `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`. It runs this checkout
- Served search ~0.5 s with the 100-candidate pool; server on `0.0.0.0` for LAN/Tailscale
- Tests: `TEMOA_SEARCH_LOG` and `TEMOA_NO_SERVER` set in conftest; `test_cli.py`
  holds parity and server-path tests (`via_server` fixture)
- Daily notes are included by default (documented; skill corrected)
- Real log: 507 rows; `judgments` holds 25 searches (judge `harvest` 23, `agent` 2)
- Unpushed: temoa main (since `733db08`), tlatecpana `f989fa5`

## Next Session

25 searches are judged (23 imported under judge `harvest`, 2 by the agent).
Build Phase 3: `temoa eval` replaying judged queries, reporting recall@10,
MRR and flood rate per configuration and per judge.
