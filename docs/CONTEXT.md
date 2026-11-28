---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-11-27
last_commit: caa72e7
branch: test-log-isolation
---

# Current Context

## Current Focus

Making the server a warm cache for the CLI (DEC-105), following
`docs/MODERNIZATION.md`'s order. Steps 1-2 done: log isolation, CLI tests.

## Active Tasks

- [x] Test isolation from the search log (Entry 107)
- [x] DEC-105: server is a warm cache; MODERNIZATION order revised
- [x] CLI tests, `tests/test_cli.py` (Entry 108)
- [ ] Step 3: one `run_search(query, options)` for CLI and server; `/search` accepts every CLI option
- [ ] Step 4: server reloads its index when files on disk change
- [ ] Step 5: CLI tries the server, falls back in-process
- [ ] Step 6: Phase 1 (`caller`, `session`, log id returned by server) + vault-name logging fix
- [ ] Review candidates (`scripts/show_candidates.py`) (Philip)

## Blockers

None

## Context

- Staying on branch `test-log-isolation`; not merged or pushed. nahuatl-frontmatter `main` is 1 ahead (unpushed)
- `test_cli.py` is the parity contract: same tests must pass with and without a server
- Code that opens the search log must use `search_log_path()`; tests set `TEMOA_SEARCH_LOG`
- nahuatl-frontmatter `6580f88` fixes empty frontmatter when stderr is replaced; other consumers get it on `uv sync --reinstall-package nahuatl-frontmatter`
- `--type` still filters after retrieval from `limit * 3` (step 8 makes it a pre-filter)

## Next Session

Step 3: compare how `cli.py` `search()` and `server.py` `/search` build a
search, extract the shared function, and keep `test_cli.py` and
`test_server.py` green.
