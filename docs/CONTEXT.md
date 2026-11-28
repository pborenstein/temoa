---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-11-27
last_commit: 6c07f22
branch: test-log-isolation
---

# Current Context

## Current Focus

Two plans run together: `docs/MODERNIZATION.md` (web app → CLI) and
`docs/SEARCH-QUALITY-PLAN.md` (outcome signal). Step 1 of both, test
isolation from the search log, is done.

## Active Tasks

- [x] Test isolation: `TEMOA_SEARCH_LOG` + `search_log_path()`; junk rows deleted (Entry 107)
- [x] Resonance junk traced and fixed (tlatecpana `7642098`)
- [ ] Merge `test-log-isolation` into `main`; push (`main` has 2 unpushed commits)
- [ ] MODERNIZATION step 2: CLI tests for `search` with `CliRunner` + `test-vault/`
- [ ] Phase 1: `caller`/`session` columns, print log id with CLI results
- [ ] Review candidates (`scripts/show_candidates.py`); decide judgment storage (Philip)
- [ ] Phase 2: `judgments` table + `temoa judge`; Phase 3: `temoa eval`

## Blockers

None

## Context

- Log is clean: 505 rows. Any new code that opens it must use `search_log_path()` (see TESTING.md)
- Tests still read the real vault index via real config; only the log is isolated
- Resonance (cahuitl cron, Mondays 08:00 local) runs tlatecpana's checkout directly;
  first run with the JSON fix is 2026-12-01. Failures land in cahuitl `log/resonance-err.md`
- CLI logs vault as full path, server as name (open item in IMPLEMENTATION.md)
- CLI loads models in-process each call (~4.7 s); server has no real callers since 2026-04-17

## Next Session

Merge the branch, then MODERNIZATION step 2 (CLI tests) so Phase 1's CLI
output change lands with coverage. Then Phase 1.
