# Pure Search Engine Era

Chronicle entries from the research and planning that led to the v2.0 rebuild (Entry 91+) through the current pure-search experimentation phase.

Earlier entries (search harness UI, Entries 50-90) are archived in `docs/archive/chronicles-v1/experimentation-harness.md`.

---

## Entry 91: Research — LLM Wiki Pattern & qmd Competitor Analysis (2026-04-04)

**What**: Research session reviewing Karpathy's "LLM Wiki" pattern and tobi/qmd (a TypeScript hybrid search tool). Wrote `docs/RESEARCH-NOTES.md` to capture findings with provenance.

**Why**: Orient the Experimentation phase around what peers are doing and identify gaps.

**Key findings**:
- Karpathy's LLM Wiki pattern: vault = persistent compounding wiki; Temoa is its search layer. Gleaning descriptions are the wiki page quality — 181 empty = 181 degraded results.
- qmd does the same BM25+semantic+reranker pipeline as Temoa in TypeScript/Node. 17k stars, created Dec 2025.
- qmd's notable technique: **position-aware score blending** — RRF/reranker ratio varies by rank (75/25 for top-3, 60/40 for 4-10, 40/60 for 11+). Temoa uses fixed ratio.

**Actionable ideas** (details in RESEARCH-NOTES.md Entry 001):
1. Position-aware score blending — testable with existing harness
2. Fill 181 gleaning descriptions (LLM-generated)
3. LLM-based query expansion (qmd uses fine-tuned 1.7B model)
4. MCP server for Claude Code integration
5. File synthesized answers back to vault (longer-term)

**Files**:
- `docs/RESEARCH-NOTES.md` (new)
- `docs/IMPLEMENTATION.md` (table updated)
- `CLAUDE.md` (doc index updated)

---

## Entry 92: Planning — Miyo Investigation, Two Improvement Plans, Synthesis Constraint Removed (2026-04-13)

**What**: Research and planning session. Investigated Obsidian Copilot's Miyo sidecar, scoped two phased improvement tracks, corrected a stale architectural constraint.

**Why**: User wanted to understand where to focus effort — semantic search tooling, vault skill elicitation on mobile, and what Temoa could learn from qmd.

**Key findings**:
- Miyo (Copilot Plus sidecar, port 8742) does hybrid search but requires a Copilot Plus license; on mobile needs a configured remote URL — exactly what Temoa already is. Temoa could speak the Miyo API dialect as a compatibility shim.
- Claude Code Remote Control (`claude remote-control` in tmux) is the immediate path to iOS vault access. User is on Pro/Max, CC v2.1.105. No coding required.
- `synthesis/` "do NOT modify" constraint (DEC-012) was scoped to Phase 1-2 only. Phase 3 complete. Constraint was stale; removed from CLAUDE.md.
- Zeitgeist snapshots contain synthesized connections not present in any individual note — Connections/Clusters sections are high-density signal that should be chunked separately from Inventory noise.

**Plans written**:
- `docs/plans/qmd-pipeline-improvements.md` — position-aware score blending (reranker.py), heading-aware chunking (synthesis/), zeitgeist-specific chunking
- `docs/plans/dashboard-zeitgeist-surface.md` — two new server endpoints + landing state with period links and cluster pills

**Files**:
- `CLAUDE.md` (synthesis constraint removed)
- `docs/plans/qmd-pipeline-improvements.md` (new)
- `docs/plans/dashboard-zeitgeist-surface.md` (new)
- `docs/CONTEXT.md` (updated)

---

## Entry 93: Cron-Friendly Log Format — `--log-format` Flag (2026-04-18)

**What**: Added `--log-format` flag to `temoa extract` and `temoa reindex` producing single-line markdown entries for cron log files.

**Why**: Cron output was verbose multi-block noise; needed scannable Obsidian markdown log at `~/Obsidian/amoxtli/log/temoa-log.md`.

**How**:
- Output format: `## YYYY-MM-DD HH:MM | command | +N new, N dupes, N found, N files | mode`
- Suppressed all tqdm progress bars and print() via `show_progress` param threaded through synthesis.py → vault_reader.py
- Graph rebuild skipped when no files changed (saves ~80s); rebuild triggered only when files actually differ
- `show_progress=False` passed from CLI → `client.reindex()` → `_find_changed_files()` → `read_vault()` → each `tqdm()` call

**Files**: `src/temoa/cli.py`, `src/temoa/synthesis.py`, `src/temoa/scripts/extract_gleanings.py`, `synthesis/src/embeddings/vault_reader.py`

---

## Entry 94: Decouple Graph Rebuild — `temoa build-graph` Command (2026-04-18)

**What**: Extracted vault graph rebuild into a standalone `temoa build-graph` command; `reindex --log-format` never rebuilds the graph.

**Why**: obsidiantools graph rebuild costs ~80s for 7897 nodes. `reindex` was triggering it on every cron run because "deleted" files (real clippings removals) counted as changes. Graph is only needed for similar-notes UI, not search — wrong tool for a fast cron job.

**How**:
- Deletions alone no longer trigger graph rebuild in `reindex` (only new/modified files do)
- `reindex --log-format` skips graph entirely, logs `graph skipped`
- `build-graph` command: standalone, supports `--log-format`, runs obsidiantools and caches to `vault_graph.pkl`
- Suggested cron: `0 8,20 * * *` (twice daily, independent of reindex schedule)

**Files**: `src/temoa/cli.py`

---

## Entry 95: Log Format — Split Stats to Second Line (2026-04-18)

**What**: Changed `--log-format` output from single long line to heading + detail line.

**Why**: User hand-edited existing log entries to split `## datetime | command` onto its own line with stats on the next line — makes the log more scannable as a Markdown document with real section headings.

**How**: Each `## {ts} | {command} | {stats}` becomes `## {ts} | {command}\n{stats}` in `cli.py` (reindex, build-graph) and `extract_gleanings.py` (extract).

**Files**: `src/temoa/cli.py`, `src/temoa/scripts/extract_gleanings.py`

---

## Entry 96: Temoa Rebuilt as Pure Search Engine (2026-05-30)

**What**: Stripped gleaning extraction, vault graph, and web UI from Temoa. Server rebuilt from 2671 → 430 lines as a pure JSON API. CLI reduced from 1242 → ~450 lines with 8 commands. Introduced composable pipeline abstraction.

**Why**: Temoa was doing too much — search engine + gleaning extractor + link maintainer + graph explorer + web UI. Gleanings are being offloaded to a separate tool. The rebuild clears the decks for swappable search behaviors.

**How**:
- `server.py` rewritten: kept `/search`, `/reindex`, `/health`, `/vaults`, `/config`, `/stats`, `/models`; dropped all gleaning/graph/UI routes
- New `pipeline.py`: `SearchContext` dataclass, `Stage` protocol, `Pipeline` runner, six concrete stages (ScoreFilter, StatusFilter, QueryFilter, Rerank, TimeBoost, Limit), `default_pipeline()` factory
- New `server_filters.py`: `filter_by_properties/tags/paths/files` and `build_file_filter` extracted from old server.py
- Deleted: `gleanings.py`, `normalizers.py`, `github_client.py`, `text_cleaner.py`, `vault_graph.py`, `scripts/` directory
- CLI: removed `extract`, `migrate`, `gleaning` group, `build-graph`; `search` now uses `default_pipeline()`
- Tests: 147 passing (69 gleaning/normalizer tests deleted with the code)

**Decisions**: Gleaning management → separate tool. UI → separate project. Temoa = search API only.

**Commits**: `d6dbe3a` through `1ef34ca` on branch `claude/docs-codebase-review-5YeTG`

---

## Entry 97: Restore Type Filtering (2026-05-30)

**What**: Restored `--type` / `--exclude-type` to the CLI and `include_types`/`exclude_types`
to the `/search` API after discovering they were load-bearing for the tlatecpana `temoa-search`
skill (`--type gleaning`, `--exclude-type daily`).

**Why**: The gleaning-related CLI commands were removed during the temoa rebuild, and type
filtering was accidentally dropped along with them. Type is a general frontmatter field,
not gleaning-specific.

**How**:
- `filter_by_type()` added to `server_filters.py` using `normalize_type()` from `nahuatl_frontmatter`
- `QueryFilterStage` wired to call it when `include_types`/`exclude_types` present
- `/search` endpoint gains `include_types`/`exclude_types` query params
- CLI `search` command gains `--type/-t` and `--exclude-type/-x` flags

**Files**: `server_filters.py`, `pipeline.py`, `server.py`, `cli.py` — commit `a826237`

---

## Entry 98: Versioned Releases — v1.1.0 and v2.0.0 (2026-06-07)

**What**: Tagged and released two versions on GitHub. `v1.1.0` marks the last
version with UI/gleanings/graph. `v2.0.0` marks the pure search engine rebuild.

**Why**: `origin/main` was stuck at `40e5bb6` (pre-rebuild). Needed releases to
make the history navigable and give users a way to run back to the UI version.

**How**:
- Annotated tag `v1.1.0` created at `40e5bb6` and pushed with GitHub release note
- `CHANGELOG.md` updated with v2.0.0 entry (Added, Removed/Breaking sections)
- `pyproject.toml` bumped to `2.0.0`
- Committed, tagged `v2.0.0`, pushed `origin/main` (now at `80e436e`)
- GitHub release created for both tags

**Files**: `CHANGELOG.md`, `pyproject.toml` — commits `e6d0967`, `80e436e`

---

## Entry 99: Documentation Overhaul for v2.0.0 (2026-06-07)

**What**: Scrapped and rewrote all documentation to match what temoa actually is after the v2.0 rebuild. Deleted 8 stale files, archived 2, rewrote 7.

**Why**: Docs still described v1.x — UI, gleanings, graph, harness, inspector, search profiles. None of it exists. A future session reading ARCHITECTURE.md would have been completely misled.

**How**:
- `ARCHITECTURE.md`: full rewrite, 2170 → ~300 lines
- `README.md`: full rewrite, accurate CLI/API surface
- `IMPLEMENTATION.md`: version bump, v2.0 rebuild phase added
- `DECISIONS.md`: DEC-092/093/094 marked superseded; DEC-098 added (v2.0 rationale)
- `DEPLOYMENT.md`: removed profiles, graph endpoints, `temoa extract`
- `SEARCH-MECHANISMS.md`: StatusFilterStage degleanified; pipeline viewer UI ref removed
- `CLAUDE.md`: commands updated, version corrected
- Deleted: GLEANINGS.md, TRACKING-SYSTEM.md, PRODUCTION-HARDENING-ROADMAP.md, OPUS-OPINES.md, SYNTHESIS_PREFILTER_PLAN.md, plans/dashboard-*.md, plans/qmd-pipeline-*.md
- Archived: MULTI-MODEL-PLAN.md, qmd-pipeline-improvements.md (pipeline improvements still applicable)

**Files**: commits `4ba0466`, `8516252`

---

## Entry 100: Zeitgeist Integration Design Notes (2026-06-07)

**What**: Moved `NOTE-FROM-ZEITGEIST.md` (root) → `docs/ZEITGEIST-INTEGRATION.md`. Added to docs index.

**Why**: The note (written during a vault zeitgeist session) articulates why zeitgeist snapshots are high-density signal for temoa search — cluster characterizations, cross-note connections, and gleaning annotations that only make sense in context of a period. Worth keeping where temoa development sessions will find it.

**Key ideas in the note**:
- Snapshots contain synthesized prose connections not expressed anywhere as wikilinks — "constructed meaning after defeat" type searches
- Zeitgeist chunking problem: sliding window destroys the connective structure (Connections section gets mixed with Inventory list items)
- `/archaeology` endpoint could return cluster characterizations from snapshots, not just individual note matches
- Ties directly to qmd pipeline improvements plan (zeitgeist-aware chunking is Improvement 3)

**Files**: `docs/ZEITGEIST-INTEGRATION.md`, `docs/README.md`

---

## Entry 101: Search Query Logging — Persistent Measurement Infrastructure (2026-06-08)

**What**: Every search (HTTP + CLI) now logs to `.temoa/search_log.db`: query, mode, timing, result count, top/median scores, per-result `{path, score}`, and pipeline stage breakdown. New `temoa log` CLI command shows recent searches and aggregate stats.

**Why**: Experimenting with algorithm changes (reranker blending, chunking, multi-model) without measurement is guesswork. The log enables before/after comparison of real queries. Modeled on apantli's SQLite cost tracking pattern.

**How**:
- `src/temoa/search_log.py`: `SearchLog` class, aiosqlite, schema with indexes on timestamp and vault
- Server lifespan initializes log at `{index_path}/search_log.db`; search handler awaits `log_search()` after response assembly
- CLI search command calls `asyncio.run()` to log synchronously after results returned
- Pipeline stage timing now always captured into `ctx.stages_debug` (previously gated on `pipeline_debug` param); HTTP response behavior unchanged
- Test suite overrides `app.state.search_log` with tmp_path instance to avoid polluting live vault
- Display converts UTC timestamps to local time

**Decisions**: Store UTC in DB, convert to local at display time (same as apantli). Store results as `{path, score}` only — no content or descriptions.

**Files**: `src/temoa/search_log.py` (new), `src/temoa/server.py`, `src/temoa/cli.py`, `src/temoa/pipeline.py`, `tests/test_search_log.py` (new) — commit `d2dbaba`

---

## Entry 102: Repo Cleanup — Archive v1 Era, Reframe Tracking (2026-07-04)

**What**: Archived 13 v1-era chronicle files to `docs/archive/chronicles-v1/`, split `experimentation-harness.md` at Entry 91 (this file carries Entries 91+), rewrote IMPLEMENTATION.md around the pure search engine, and deleted dead v1 code.

**Why**: Docs still described the UI-centric v1 tool — phase ladder in IMPLEMENTATION.md, gleaning/UI chronicles presented as live, `src/temoa/ui/` still tracked despite the server being a pure JSON API.

**How**:
- `git mv` v1 chronicles + `gleanings-history.md` to archive; new `chronicles/v2-pure-search.md`
- IMPLEMENTATION.md: v1 phases → one history table; active section now "Search Quality Experimentation"
- Deleted `src/temoa/ui/` (7 tracked files, ~250KB) and unused `GleaningError`
- Fixed stale cross-references (TEMOA-ORIGINS, SEARCH-MECHANISMS, READMEs); CLAUDE.md corrected (155 tests, 9 CLI commands, `search_log.py`)
- Removed empty `docs/plans/`, `docs/assets/`; kept `view-logs.sh` (still valid) and gleaning type-filter references in cli/server (legitimate — `gleaning` is still a note type in the vault)

**Decisions**: DEC-103

**Files**: docs/ reorganization, `src/temoa/exceptions.py`, `src/temoa/ui/` (deleted). 155 tests passing.

---

## Entry 103: Synthesis Extraction — Engine Folded into src/temoa/engine/ (2026-07-04)

**What**: Extracted the 8 modules temoa actually uses from the vendored `synthesis/` directory into `src/temoa/engine/` and deleted the rest (~40 files: standalone CLI, visualizer, doc/, pyproject/uv.lock, ConfigManager). Also fixed `temoa archaeology` (broken on main) and brought all docs into congruence.

**Why**: `synthesis/` was a vendored copy of the pre-temoa standalone project (still at `~/projects/obsidian-projects/synthesis`), carrying its own CLAUDE.md/README/deps and the graph/canvas code v2.0 was supposed to shed. Temoa imported only EmbeddingPipeline, ModelRegistry, and TemporalArchaeologist via a sys.path hack.

**How**:
- `git mv` embeddings modules + temporal_archaeology → `src/temoa/engine/` (flat package)
- Removed sys.path hack and `synthesis_path` from SynthesisClient, ClientCache, cli, server; `synthesis_path` is now an ignored legacy config key
- Deleted unused `ModelRegistry.get/set_default_model` (needed the standalone ConfigManager) and dead `main()` in temporal_archaeology
- Fixed `temoa archaeology`: CLI passed nonexistent `top_k` and read a response schema (`results`/`periods`/`title`) the client never returned
- Docs congruence pass: TESTING.md rebuilt against actual suite (156/0/0), config examples in README/ARCHITECTURE fixed (missing required `vault_path`, unused `default_vault` key), `temoa log` added to README, DEPLOYMENT version header reconciled, docs/README index completed

**Verified**: 156 tests pass; real CLI search, archaeology, and server boot (port 8091) against amoxtli all work.

**Decisions**: DEC-104

**Files**: `src/temoa/engine/` (new), `synthesis/` (deleted), `synthesis.py`, `client_cache.py`, `config.py`, `cli.py`, `server.py`, tests, docs.

---

## Entry 104: Search Quality Plan — Logging Outcomes (2026-10-22)

**What**: Wrote `docs/SEARCH-QUALITY-PLAN.md`. Session run from the amoxtli vault, not this repo.

**Why**: `search_log.db` records queries and results but not whether the search worked, so no pipeline change can be measured. Agents' next moves after a search (read a result, or grep and find what Temoa missed) are that signal, and it was being thrown away.

**How**:
- Surveyed the existing log (452 searches) and the Claude Code transcripts: of 24 agent searches in 10 transcripts, 18 were followed by grep/find within three tool calls
- Worked example from a TIMELINE session: a keyword-heavy hybrid query put three BM25 floods on top, ranked the two relevant semantic-only hits 7th and 8th, and missed four notes grep found
- Plan: Phase 0 harvest transcripts; Phase 1 caller/session columns and printed log id; Phase 2 `judgments` table and `temoa judge`; Phase 3 `temoa eval`; Phase 4 measure one change (position-aware blending first)
- Set `cleanupPeriodDays: 36500` in `~/.claude/settings.json` so transcripts stop expiring (oldest left: 2026-09-22)

**Decisions**: none yet; plan status is Proposed

**Files**: `docs/SEARCH-QUALITY-PLAN.md` (new), `docs/CONTEXT.md`, `docs/IMPLEMENTATION.md`

---

## Entry 105: Phase 0 Transcript Harvester (2026-10-22)

**What**: `scripts/harvest_transcripts.py` and `scripts/show_candidates.py`, plus `scripts/README.md`. 8 tests in `tests/test_harvest_transcripts.py` (baseline 164).

**Why**: Phase 0 of SEARCH-QUALITY-PLAN.md. Get candidate judgments out of the transcripts before building logging.

**How**:
- For each `temoa search` invoked through Bash, parse returned paths (text, `--json`, or `loose` when piped through grep/python), then look at the next 5 tool calls and the agent's reply up to the next prompt
- Paths matched against current vault files; labels `used`, `missed`, `unopened`, `context`, `grep_only`
- `missed` needs a citation or grep-then-open; opened-only files are `context` (first run had project files reported as misses)
- First run: 17 searches in 8 transcripts (the plan's 24-in-10 counted quoted mentions). Josiah and 1095-tax-form misses reproduced
- Output kept in `~/Obsidian/amoxtli/.temoa/candidates.jsonl`: lists vault paths, so out of git and sync

**Decisions**: none; where reviewed judgments live is still the plan's open question

**Files**: `5c0c9fb`

## Entry 106: v2.2.0 Release; Nobody Calls the Server (2026-10-22)

**What**: Released v2.2.0 (Phase 0 harvester). Checked whether anything uses the launchd server.

**Why**: Every agent search goes through the CLI, so the warm server may be dead weight.

**How**:
- `search_log.db`: 72 server-side rows, 71 of them test-suite queries from three `pytest` runs (2026-07-04 ×2, 2026-10-22); the other is a v2.1.0 smoke test
- `~/Library/Logs/temoa.log`: last remote `/search` over Tailscale 2026-04-17; since then only localhost smoke tests and 404s on the removed UI
- Bug found: server tests use `TestClient(app)` with the real config, so each `pytest` run adds ~10 rows to the vault's search log. Skews `temoa log --stats` and would skew Phase 3 eval
- Release: newer `uv` rewrote `uv.lock` (revision 3→5, CUDA marker simplification, no version changes); kept the bump to the version line only

**Decisions**: none; thin-client vs. retire-the-server stays open

**Files**: `c17676a`, tag `v2.2.0`

## Entry 107: Test Isolation from the Search Log; Resonance Junk (2026-11-27)

**What**: Tests no longer write to the vault's `search_log.db`. Deleted the junk already there. Traced a second junk source to tlatecpana's resonance job and fixed it.

**Why**: Junk rows skew `temoa log --stats` and would pollute Phase 1's `caller`/`session` columns and Phase 3 eval. MODERNIZATION.md step 1.

**How**:
- `search_log_path(storage_dir)` in `search_log.py`, honoring `TEMOA_SEARCH_LOG`; server and both CLI call sites use it. `tests/conftest.py` sets it session-wide. The old `test_server.py` fixture swapped the log only after lifespan opened the real one; `test_edge_cases.py` never swapped
- Deleted 71 test rows: 7 suite runs × 10 queries (2026-07-04 ×6, 2026-10-23), plus row 245, a manual server smoke test. Entry 106's "three runs" undercounted
- Deleted 10 cron rows: "Not logged in" ×5, "Failed to authenticate" ×3, `test` ×2, all Monday 12:00 UTC. Source: cahuitl `cron-resonance.sh` → tlatecpana `tools/resonance.py`, which searched each line of a failed `claude -p` as a theme. cahuitl fixed the token path 2026-10-28 (its DEC-016); runs since are clean
- tlatecpana `7642098`: resonance uses `--output-format json`, trusts `is_error`, drops the line-per-theme fallback. `claude -p` JSON output is a list of events on success, a single result object on login failure (exit 1)
- Real log: 586 → 505 rows; backups in that session's scratchpad only

**Decisions**: none

**Files**: `6c07f22` (branch `test-log-isolation`), tlatecpana `7642098`

## Entry 108: Warm-Cache Decision; CLI Tests; Frontmatter Lost Under CliRunner (2026-11-27)

**What**: Decided the server's role (DEC-105) and revised MODERNIZATION.md's order. Added 13 CLI tests. Fixed a nahuatl-frontmatter bug they exposed.

**Why**: The CLI pays ~4.7 s of model loading per call; a warm server removes it. CLI tests are the parity contract once the CLI asks the server first.

**How**:
- DEC-105: server is a warm cache; CLI tries it, falls back in-process; one shared search function; server reloads its index when files on disk change (cron reindex unchanged); each search logged once
- `tests/test_cli.py`: seven notes in a temp vault, `TEMOA_CONFIG_PATH` to a temp config, index once per module with MiniLM (~6 s total). Covers modes, `--json` shape, `--limit`, `--path`, `--type`, `--exclude-type`, rerank, text output, logging
- Found: semantic `--json` had no `search_mode` (only hybrid did); fixed in `cli.py`
- Found: under `CliRunner`, every note indexed with `frontmatter: {}`. `suppress_stderr()` called `sys.stderr.fileno()`, which raises when stderr is replaced; `parse_content()` swallowed it. Fixed in nahuatl-frontmatter `6580f88` (use fd 2). Production (terminal, cron, launchd) was unaffected
- `test_search_log.py` helper: `asyncio.run` instead of `get_event_loop`, which broke once another test closed the loop

**Decisions**: DEC-105

**Files**: `a7be5e3`, `caa72e7`; nahuatl-frontmatter `6580f88`

## Entry 109: One Search Path; Filter Flags; Index Reload; CLI Uses the Server (2026-11-28)

**What**: MODERNIZATION steps 3-5, plus CLI flags for the server-only filters. `temoa search` now goes through the warm server: 0.4-0.7 s instead of 4.5 s on amoxtli.

**Why**: DEC-105. Steps 3 and 4 make the server's answers match the CLI's and stay current, so step 5 can route searches to it.

**How**:
- Step 3: `search_core.run_search()` shared by CLI and server. Drift resolved toward the CLI (over-fetch `limit*3`, expansion seed 5); server's hybrid-to-semantic fallback kept; server gains `bm25_only`; both log the vault name. Parity tests run the same queries through CLI and a `TestClient` server
- Filter flags: `--tag`, `--exclude-tag`, `--prop K=V`, `--exclude-prop`, `--file`, `--exclude-file`, `--exclude-path`. Fixed: tag filter crashed on null tags; path filters matched the absolute path (a pattern naming a folder above the vault excluded everything); props now match list items
- Step 4: semantic search already re-read embeddings every query (~30 ms), so only BM25 went stale. `BM25Index` reloads when its pickles' mtime/size change, keeps the old index on a mismatched or mid-write pair, and saves atomically
- Step 5: one request with a code fingerprint header; 409 on mismatch; fallback with a stderr line; `served_by` in responses; `--local` / `TEMOA_NO_SERVER`. Restarted launchd; the uv-tool `temoa` agents use runs this checkout
- Live tests left 7 rows in the real log (one double-logged against the pre-fingerprint server); deleted
- temoa-search skill documents the new flags and the fallback (tlatecpana `7944019`)

**Decisions**: DEC-106

**Files**: `a97d96b`, `291342b`, `462c4a1`, `9e6c162`; tlatecpana `7944019`

## Entry 110: Search-Quality Phase 1, Search Identity (2026-11-28)

**What**: Every logged search records who asked, which session, and who answered, and the CLI prints the row id.

**Why**: Phase 2 judgments key on the search id, and the harvester needs to join log rows to transcripts.

**How**:
- `search_log.py`: `caller`, `session`, `served_by` columns plus `idx_session`; `init()` adds missing columns to an existing table. `log_search()` returns the row id
- Plan said `caller` = cli or server; with the warm server those are two questions, so `caller` (`cli`, `http`, `TEMOA_CALLER`) and `served_by` (`server`, `local`)
- `session`: `--session`, else `TEMOA_SESSION`, else `CLAUDE_CODE_SESSION_ID`, which is the transcript's file name
- Server takes `caller`/`session` params and returns `log_id`; CLI prints `[search N]` in the header and `log_id` in `--json`
- `temoa log` shows id and caller/served_by; `--session` filters
- Live: migration ran on restart (505 rows kept, backup taken); a search logged `cli`, this session's id, `server`; test row deleted

**Decisions**: none

**Files**: see commit

## Entry 111: Documentation Rewrite; UI Leftovers; Two Findings (2026-11-28)

**What**: MODERNIZATION step 7. User-facing docs rewritten for agents using the CLI and warm server; web-UI leftovers removed from the code.

**Why**: The docs still described the phone-era app: Tailscale, mobile, a `/archaeology` endpoint that no longer exists, a storage layout with files that are never written, "CORS restrictive", daily notes excluded by default.

**How**:
- New `docs/CLI.md` (commands, every option, JSON fields, stderr messages, env vars). Rewritten README, ARCHITECTURE (search flow, what is cached, fingerprint, log schema, HTTP API, real storage layout), DEPLOYMENT (791 to ~150 lines; config key tables, operations, troubleshooting), SEARCH-MECHANISMS (1,233 to ~250 lines), docs index, launchd README. Claims checked against code; numbers measured on amoxtli. Written to Philip's documentation principles (scannable-docs checker clean)
- Code: CORS middleware removed; dead `default_query_filter`, `cors_origins`, `archaeology_per_hour` removed; CLI group help describes the server role
- Finding: time boost runs after the reranker and re-sorts by boosted similarity or RRF, so the cross-encoder picks which results survive but not their order. Example: cross-encoder 0.44 ranked 8th behind notes at −11. Documented as "Final order"; fix is open
- Finding: daily notes are not excluded by default (the key that did it is dead), but the temoa-search skill says they are. Open decision
- Live: server start 6 s, 474 MB RSS, served search 0.3 s, first hybrid 1.2 s (BM25 lazy load), local 4.5 s

**Decisions**: none

**Files**: `29f8791`, see commit

## Entry 112: Ranking Fix; Archaeology Removed; Server Stays on the Network (2026-11-28)

**What**: Fixed the final-order bug found in Entry 111, removed `temoa archaeology`, documented daily notes as included and the server as reachable over LAN and Tailscale.

**Why**: Philip's calls on the open questions from Entry 111.

**How**:
- Time boost adds `boost` (at most 0.2) to `cross_encoder_score` when present; the cross-encoder score is a signed logit, so multiplying would push negative scores down. Raw value kept in `original_cross_encoder_score`. Without reranking, the multiplicative boost on RRF or similarity stays
- `RerankStage` no longer truncates; `LimitStage` always runs last, so recency can lift a borderline note into the results. Reranker scores `max(100, limit)` candidates (`-n` above 100 used to cap at 100)
- Live: "learning for its own sake" now ranks the 0.44 note second (was eighth)
- Archaeology: CLI command, `SynthesisClient.archaeology()`, `engine/temporal_archaeology.py` removed; no dependency was exclusive to it. `KNOWLEDGE-ARCHAEOLOGY.md` stays (it names the resurfacing idea)
- Server keeps `0.0.0.0`; docs no longer recommend `127.0.0.1`. temoa-search skill corrected on daily notes (tlatecpana `29b9d8a`)

**Decisions**: none

**Files**: `8256bd2`, see commit

## Entry 113: Candidate Pool of 100 (2026-11-28)

**What**: Retrieval returns `max(search.candidate_pool, limit × 3)` candidates, `candidate_pool` defaulting to 100.

**Why**: With `limit × 3` alone, `-n 4` gave the cross-encoder 12 notes; for "learning for its own sake" the note it scores 0.44 (second best) never reached it.

**How**: `search_core.candidate_pool()`; configurable so Phase 3 can compare 30 against 100. Served search went from about 0.3 s to 0.5 s. Post-retrieval filters see the larger pool too, which makes step 8 less urgent

**Decisions**: none

**Files**: `6128178`, `a80a5a7`

## Entry 114: Search-Quality Phase 2, Judgments (2026-11-28)

**What**: `temoa judge <id> --used/--irrelevant/--missed PATH` records what a search was worth, in a `judgments` table in the search log. The temoa-search skill tells agents to make one judge call per search they acted on.

**Why**: Ranking order and candidate pool changed today without measurement. Judgments are the test set Phase 3's eval replays.

**How**:
- `judgments(search_id, path, verdict, found_by, judge, session, timestamp)`, unique per search, path and judge; re-judging replaces. Created by `SearchLog.init()`
- Validation catches agent mistakes: used/irrelevant must be returned paths, missed must not be, every path must be a vault file; any problem records nothing and lists all problems
- `found_by`: `temoa` for used, `--found-by` (default grep) for missed. `--judge philip` keeps human verdicts separate
- Local write, no server round trip; needs no models
- `temoa log` shows "N judged"; skill step in tlatecpana

**Decisions**: none

**Files**: see commit; tlatecpana skill commit

## Entry 115: Harvest Re-run and Import (2026-11-28)

**What**: Re-harvested transcripts and imported the usable candidates as judgments under judge `harvest`. 25 searches are now judged.

**How**:
- Harvest: 122 searches in 22 transcripts (was 17 in 8). 49 from this session's testing excluded; of the other 73, 25 had a used or missed suggestion
- Fixed the harvester for Phase 1's `[search N]` header (it was read as part of the query) and the new filter options; it records `log_id`
- `scripts/import_harvest.py` matches candidates to log rows by query and time (24 of 25; the 25th is a shell loop), imports used/missed only, applies `temoa judge`'s path rules; a "missed" path the log shows was returned becomes "used" (output had been filtered)
- Result: harvest 23 searches (25 used, 72 missed paths); agent 2 searches

**Decisions**: harvested judgments kept under their own judge name, so eval can include or exclude them

**Files**: `787093a`, see commit

## Entry 116: Search-Quality Phase 3, temoa eval (2026-11-28)

**What**: `temoa eval` replays judged searches under configurations and reports recall@10, MRR and flood rate. First run on 25 judged searches.

**How**:
- `evaluation.py`: `score_query()` (per-search recall, reciprocal rank, flood), `ConfigScore` (averages over searches with relevant paths), `EvalConfig` (mode, pool, rerank, time boost)
- `SearchOptions.candidate_pool` overrides the configured pool, so eval compares pools without editing config; `--pool 0` is the old `limit × 3`
- `SearchLog.judged_searches()` joins judgments to queries; relevant = used + missed; judged paths no longer in the vault are dropped and counted
- Runs in-process with models loaded once; eval searches are not logged

**Results**: semantic 0.312/0.294 (pool 30) vs 0.288/0.302 (pool 100); hybrid 0.278/0.262 vs 0.239/0.249 (recall@10/MRR). Pool 100 trades notes rather than adding them; semantic beats hybrid; 7 searches score zero everywhere. The ranking-order fix can't be A/B tested: the old order is gone from the code

**Decisions**: none yet; candidate pool default is the open question

**Files**: see commit

## Entry 117: Candidate Pool Reverted (2026-11-28)

**What**: `search.candidate_pool` default back to 0 (`limit × 3`), from 100 (Entry 113).

**Why**: First `temoa eval` run showed no gain from 100: two searches gained relevant notes, three lost them; recall@10 0.312 → 0.288, MRR 0.294 → 0.302, plus ~0.2 s per search. The 100 floor rested on one example. Philip left the call to Claude.

**How**: `DEFAULT_CANDIDATE_POOL = 0`; the setting and `temoa eval --pool` stay for retesting. Docs, skill and timings (0.3 s served) updated. Skill's hybrid advice unchanged, by Philip's call, until more judgments

**Decisions**: none

**Files**: see commit

## Entry 118: Miss Analysis; Two Defects (2026-11-28)

**What**: Traced every judged-relevant note through the pipeline to see where it is lost. Found two defects, built a setting for each (defaults unchanged), measured both. Philip was asleep; nothing was pushed and no default changed.

**Findings**:
- The cross-encoder never read notes: semantic results carry no content, so `reranker.py` scored `title + path`. Hybrid mixed full text (BM25 hits) with titles. `search.rerank_text: content` reads title, description and the first `rerank_text_chars` (1,000) of the note. MRR 0.306 → 0.431 (semantic), hybrid recall@10 0.335 → 0.393. Cost about +0.4 s per semantic search; 500/1000/2000 chars measured
- Incremental reindex drops chunking: only the CLI flag enabled it and cron doesn't pass it; 177 of 2,929 long notes still chunked. `index.enable_chunking` now sets the default for index, reindex and POST /reindex. A fully chunked scratch index (31,820 entries, 36 min) helped only together with content reranking
- Harvested judgments included agent context files (`CLAUDE.md` ×5, `clauding/memory/` ×2); removed and excluded. 24 judged searches remain
- Long eval runs with content reranking can exhaust MPS memory; run modes separately

**Decisions**: none; recommendation in MISS-ANALYSIS.md waits on Philip

**Files**: `2386c7f`, `8ed2808`, see commit

## Entry 119: Content Reranking and Chunking On; Reindex Corruption Fixed (2026-11-28)

**What**: Philip approved both settings and the push. Turned on `search.rerank_text: content` and `index.enable_chunking` in amoxtli's config, installed the chunked index, and found two incremental-reindex defects while catching it up.

**How**:
- Installed last night's scratch chunked index (backup of the live one in the scratchpad) and ran cron's `temoa reindex --log-format` to catch up 19 h of changes
- Found: the incremental path never chunked; and `_merge_embeddings` mapped one index position per path, so chunked notes got stale chunks on modify and orphans on delete. The old live index had 79 notes with stale chunks. Rewrote the merge to drop every entry of each changed note and append the new ones; the incremental path chunks through `read_file_chunked`. 6 tests on a real index, 4 fail on the old code
- Restored the clean scratch index and re-ran the catch-up: 31,915 entries, 0 stale, all 14 long notes changed today chunked. Catch-up took 23 s (was 15 s unchunked)
- Search JSON leaked `rerank_text` (new) and `content` (hybrid, old); both stripped
- Served search now ~0.7 s semantic, ~1.5 s hybrid (was ~0.3 s)

**Cron**: still hourly at :45; each run embeds a few more entries per changed long note, so seconds longer

**Decisions**: none new

**Files**: see commit

## Entry 120: Live Baseline; Judgment Review; Install Pinned to the Lock (2026-11-28)

**What**: Eval baseline on the live chunked index, a review of harvested "missed" judgments, a harvester fix, and two unrelated defects found on the way. Also Part 2 of TEMOA-ORIGINS.md (the 2026 arc).

**How**:
- Baseline (24 searches, content reranking): semantic 0.389/0.422, hybrid 0.408/0.400 recall@10/MRR; hybrid now leads on recall
- Review: 23 of 65 harvested "missed" paths rejected (files read in the search's own command, grep on a common word, notes opened for other reasons); `.temoa/harvest-rejected.jsonl`, honored by `import_harvest.py`. After: semantic 0.505/0.458, hybrid 0.526/0.442
- Harvester: grep output counts toward a search only when the grep shares a term with its query
- The uv tool (agents, cron) had resolved torch 2.15 / transformers 5.24 while the server and tests ran the locked 2.9.1 / 4.57.1; the new versions also wrote to cron's log. `scripts/install-tool.sh` installs with the lock as constraints
- `temoa vaults` read a nonexistent `Config.vaults` since v2.0; test baseline in docs was stale (240 vs 290)

**Decisions**: none

**Files**: `293f3ca`, `d2cb171`, `ecec575`, `87d62d6`, `e66ec7e`, `9c880df`, `8938cd4`

## Entry 121: Judge Hint in Output; Review Sheet; Philip's Grades (2026-11-29)

**What**: Search output now carries the `temoa judge` command, and `temoa review` lets Philip grade judged searches in an Obsidian note. He graded all 21.

**Why**: Vault sessions run `temoa search` from Bash without loading the temoa-search skill, so 34 searches on 2026-11-28 got no judgments. Human grades were needed to check the agent and harvest judgments the eval rests on.

**How**:
- Text output prints `Once you know what helped, record it: temoa judge N ...` under the header; `--json` has `judge`. Harvester parser skips that line and `Expanded to:`
- `temoa review sheet` writes `Utilities/temoa-review.md` (not indexed): per search, top 5 results plus every judged note, titles as link text, verdicts hidden, a Missed list for wikilinks. `temoa review record` maps ticks to used/irrelevant/missed under `philip` and reports agreement
- Philip: 52 used, 59 irrelevant, 15 missed over 21 searches. Agreement: agent 4 of 4; harvest "used" 18 of 25; harvest "missed" 13 of 42
- `temoa eval --judge philip`: title reranking ahead of content (semantic MRR 0.704 vs 0.577, hybrid 0.686 vs 0.566). Not conclusive: the sheet listed only notes the old, title-reranked pipeline returned, so notes content reranking surfaces were never graded. Pooled review is next

**Decisions**: none; DEC-107 marked under review

**Files**: `67356f8`, `f68e827`

## Entry 122: Pooled Review; Content Reranking Confirmed; Claude as Judge (2026-11-29)

**What**: Graded every note in the top 10 of both reranking settings for the 21 judged searches, then re-ran the eval. Content reranking stays.

**Why**: On Philip's grades alone, title reranking looked better, but his sheet only listed notes the old title-reranked pipeline returned. Philip also said grading by hand asks more of him than he can sustain (it's easier to approve than to look), so Claude does the judging from here.

**How**:
- `scripts/pool_top_results.py`: top 10 per search under title and content reranking, semantic and hybrid; 421 notes, 101 already graded by Philip, 320 left
- Claude read each note's title, description and opening and recorded relevant or not with a one-line reason: judge `claude` (7 used, 69 missed, 244 irrelevant), reasons in `.temoa/claude-judgments.jsonl`. Blind calibration on 30 of Philip's notes: 25 agree; the 5 differences are Claude stricter on loosely related notes
- `temoa eval --judge philip --judge claude`: first result relevant 18 of 21 in three settings, 17 in hybrid+content; relevant notes in the top 10 (of 143): semantic 83 → 94, hybrid 80 → 99 with content reranking
- Harvest judgments retired for decisions (Philip agreed with 13 of 42 harvested misses)

**Decisions**: DEC-107 confirmed (status updated)

**Files**: see commit

## Entry 123: Batch Judging Set Up (2026-11-29)

**What**: `scripts/judge_batch.py` and the `judge-batch` skill (moved the same evening to the tlatecpana plugin, which is private and runs in vault sessions): Claude grades logged searches in batches, as judge `claude`, to grow the test set.

**Why**: The two real agent searches since the judge hint shipped got no judgments. The transcript shows why: the agent ran `temoa search --json 2>/dev/null | python3 -c ...`, which keeps only the results, so the hint never reached it.

**How**:
- `prepare`: picks searches newest first, skipping this repo's sessions, errors, empty results, limits outside 5-20 (probes, tools, tests), queries over 100 characters and queries already judged; pools the top 10 of semantic and hybrid; writes excerpt batches to `<index dir>/judge-batch/`
- `record`: refuses unless every note has a verdict; stores `used`/`missed`/`irrelevant` under `claude`, appends reasons to `claude-judgments.jsonl`, clears the batch
- First run, 3 searches, 39 notes (11 relevant). 24 searches now judged by philip or claude; 375 qualify
- `scripts/pool_top_results.py` removed (folded in); 2 tests

**Decisions**: none

**Files**: see commit

## Entry 124: Architecture Review; Tag Boost Is the BM25 Flood (2026-12-03)

**What**: A review of the whole codebase at v2.3.0, `docs/ARCHITECTURAL-REVIEW-2026-12.md`: defects, where search time goes, cleanup, directions in three priorities. No code changed.

**How**:
- Read all of `src/temoa/`, `scripts/`, the config and the design docs; then checked what could be checked against the live index and search log, read-only
- Replayed the flood query from SEARCH-QUALITY-PLAN (Josiah, 622 BCE) on the live BM25 index. With the tag boost, as temoa runs it, the top 8 are timeline and reference notes at 160-310, and they include the three floods in the worked example (204.9 then, 202.9 now). With `tag_boost=1` the top 4 are "Josiah's reform", "Deuteronomy (core)", "when did Jews start sacrificing..." and "Has the Name of King Josiah's Trusted Official". The boost fires through the substring fallback: the query's "in" matches `data-modeling`, `project-tracking`, `timeline-project`
- Tokenizer: 218,533 of 439,724 distinct BM25 tokens (50%) keep punctuation glued on (`josiah`, `josiah.`, `josiah's`, `josiah’s`)
- Live BM25 index is whole-file, 8,453 documents beside 32,478 semantic entries: cron's incremental reindex replaces the chunked BM25 a full index builds
- Candidate pool: the top 30 entries were a median of 22 files (13 at the least) over 12 queries; one note has 351 chunks
- Time, served searches since 2026-11-27 (medians): semantic at limit 5, retrieval 434 ms, rerank 252 ms, total 704 ms; hybrid at limit 30, total 5,980 ms. Retrieval is mostly loading the index files on every search (214 ms), then the Python similarity loop (90 ms); the same top 30 by matrix product takes 3 ms
- From reading only: `chunk_start` applied to raw markdown, titles not embedded, embedding saves not atomic, `--vault` rejects vault names, the vault's `model` ignored in several places, handlers blocking the event loop

**Decisions**: none. The review asks for BM25 and the chunk/rerank defects to be fixed before hybrid is compared with semantic; Philip decides

**Files**: `docs/ARCHITECTURAL-REVIEW-2026-12.md`, see commit

## Entry 125: Priority 1 Fixes; Two Reverted on the Judged Set (2026-12-03)

**What**: Fixed three Priority 1 items from the architecture review and B1; built the other two Priority 1 items, measured them and reverted both. Search runs on the result.

**Why**: Philip chose to start with the BM25 tag boost and go from there. The project's rule is to confirm each fix with `temoa eval` before and after, and that rule is what separated the fixes that earned their place from the ones that did not.

**How**:
- Tag boost: compared five variants on the 24 judged searches before touching code. The broken boost had the most judged-relevant notes in the top 10 (107 of 154) and the only flood; exact-only matching tied it on first result (19 of 24) with no flood; no boost gave BM25's own ranking back. Removed it (DEC-108)
- Tokenizer: prototyped in memory on the live corpus (vocabulary 439,726 to 154,428) before writing it, then rebuilt BM25 from whole files. `index` now builds BM25 the way `reindex` does
- Candidate pool: one matrix product over every entry, best entry per file kept (DEC-109)
- The first full rebuild, for the title change, emptied search for 37 minutes. B1 went in next, so the rebuild that reverted titles served search throughout (DEC-110)
- `search.rerank_text` is `content`, so eval covers reranking and the rerank slice (A3) and titles (A5) had to be separated on the rebuilt index: titles cost 70% to 65% and a flood; the aligned slice cost 101 to 97 of 154. Both reverted (DEC-111)
- 319 tests. Final eval on 24 judged searches: right note first in 20 of 24 (semantic) and 18 of 24 (hybrid), no floods in either mode

**Decisions**: DEC-108, DEC-109, DEC-110, DEC-111

**Files**: `src/temoa/bm25_index.py`, `synthesis.py`, `engine/engine.py`, `engine/pipeline.py`, `engine/store.py`, `engine/vault_reader.py`, `pipeline.py`, `search_core.py`, `SEARCH-MECHANISMS.md`, see commit

## Entry 126: The Server Keeps the Embedding Index in Memory (2026-12-04)

**What**: `EmbeddingStore` serves the embedding index from memory and rereads it only when its files change. A semantic search's retrieval fell from a median of 424 ms to 152 ms with ranks unchanged.

**Why**: Priority 2 item 6 of the architecture review. Every search read 133 MB of index files from disk, twice in hybrid, the largest avoidable cost the review measured.

**How**:
- The reload check `BM25Index` already has, on all three index files. A save or clear drops the copy; a read that fails or overlaps a reindex keeps the last index that loaded (DEC-112)
- `pipeline.py` and `synthesis.py` are untouched: hybrid's second load is a cache hit
- Checked three ways: 326 tests (7 new); after 15 full-pipeline searches on the live index the cache was byte-identical to a fresh read; eval ranks identical on 39 of 39 semantic searches and 38 of 39 hybrid, the one move coming from the index growing at the 14:45 cron between runs
- The server was restarted at 14:51 with `launchctl kickstart -k`
- Also this session: hybrid vs semantic on 39 judged searches stays open. On the 15 graded on the current pipeline, right note first in 12 of 15 (semantic) and 11 of 15 (hybrid); semantic has both floods
- `temoa eval` with both modes in one process died on GPU memory beside the live server; one `--mode` per process ran every time

**Decisions**: DEC-112

**Files**: `src/temoa/engine/store.py`, `tests/test_index_reload.py`, `ARCHITECTURE.md`, `TESTING.md`, `SEARCH-QUALITY-PLAN.md`, see commit

## Entry 127: Vault Fixes, Threaded Server, a 140k-Chunk Corpus (2026-12-04)

**What**: Review Priority 2's small fixes and item 8, then a scale test on the 1002 corpus, then the call to drop multi-vault.

**Why**: Priority 2 was next. 1002 (1,003 Gutenberg books) is nine times amoxtli's size and tests what amoxtli can't.

**How**:
- `TimeAwareScorer`: `is_relative_to()` for the vault check; ages floored at zero (5316e12)
- `--vault` by name or path through one `resolve_vault()`; `model_storage_dir()` for where a model's index lives; the server uses each vault's model; `index.json` records `vault_path` on every save, so `/vaults` shows amoxtli indexed (39252c1)
- Handlers on worker threads, caches locked, BM25 build swaps atomically, 409 on a second reindex, `/reindex` keeps the cached client (7c37a61, DEC-113)
- Semantic eval unchanged at right note first in 32 of 39. The 21:45 cron reindex reached the server without a restart
- 1002: `text-files/` (a duplicate of every book) moved to `~/Obsidian/1002-text-files/`. Full rebuild 20 min 50 s, almost all embedding; BM25 build under a minute; 140,092 chunks; peak 2.8 GB. Warm search 0.9-1.6 s semantic, 1.7-2.5 s hybrid. About 40% of a search is `_get_content_description` reading whole 550 KB files for each candidate; BM25 scoring does not show in the profile
- Multi-vault has no user since the web UI went: drop it (DEC-114)

**Decisions**: DEC-113, DEC-114

**Files**: `storage.py`, `cli.py`, `server.py`, `client_cache.py`, `engine/store.py`, `bm25_index.py`, `tests/test_concurrency.py`, `ARCHITECTURE.md`

## Entry 128: One Vault, Cheaper Searches, Filters Before Retrieval (2026-12-04)

**What**: The rest of review Priority 2 after Entry 127: multi-vault removed, description reads cut to returned notes, hybrid's duplicate work removed, the log on stdlib `sqlite3`, query filters before retrieval.

**Why**: 1002 showed description reads were 40% of a search; the review listed the rest.

**How**:
- One vault per server; `--vault FOLDER` searches any folder in-process with the model its index was built with (10b8733, DEC-114)
- Snippets only for returned notes without a frontmatter description; content reranking makes them from its own read (e25f914, DEC-115)
- Hybrid embeds the query once; one metadata pass for BM25-only hits (75d7079)
- `SearchLog` synchronous on `sqlite3`, WAL, busy timeout; `aiosqlite` gone; every handler plain `def` (6280c25)
- `files` counts notes, not index entries (7054864)
- Query filters on index metadata before retrieval; BM25-only filters too (6e0bc6f, DEC-116)
- Snippet with an early period cut at a word instead of emptied (34b43bb)
- Every change checked with `temoa eval` on one index before and after: ranks identical except the snippet fix (3 notes moved within ranks 7-10)
- 1002 warm medians: semantic 0.85 to 0.50 s, hybrid 1.93 to 0.51 s. amoxtli through the server: semantic 0.65 to 0.59 s, hybrid 1.09 to 0.94 s

**Decisions**: DEC-114, DEC-115, DEC-116

**Files**: `server.py`, `cli.py`, `storage.py`, `search_core.py`, `server_filters.py`, `search_log.py`, `synthesis.py`, `engine/pipeline.py`, see commits

## Entry 129: Reranker Memory Leak, Hybrid Default, Filters Before the Cutoff (2026-12-05)

**What**: Fixed the memory growth that killed `temoa eval`; hybrid became the default; filtered searches keep weak matches; the status filter moved before retrieval; time boost follows symlinks.

**Why**: The amoxtli session grew the judged set to 54 and found `eval --mode semantic` dying with "MPS backend out of memory". With 54 searches the default-mode question could be answered.

**How**:
- Measured MPS driver memory per search: `empty_cache` (the peer's proposal) saved only ~1 GB; with rerank off memory was flat, so the cross-encoder was the cause (new pad length per query, MPS keeps memory per shape). Server: 1.8 to 8.2 GB in 20 searches. Cross-encoder on CPU: flat, same speed (404aa97)
- Philip chose hybrid on: right note first 42 of 53 in both modes, recall@10 0.815 vs 0.765, floods 0 vs 4 (DEC-117)
- `min_score` resolved per search: 0.3, or 0 with a query filter (DEC-118)
- `inactive`/`hidden` (51 of 8,501 notes) pre-filtered for every search; ranks identical, 0.671 vs 0.677 s (DEC-119) (4b11ae1)
- The "path traversal" warning in eval was a symlink into tequitl, not a bad judged path; the vault check now reads the path text (3a04f64)

**Decisions**: DEC-117, DEC-118, DEC-119

**Files**: `reranker.py`, `search_core.py`, `server_filters.py`, `config.py`, `cli.py`, `time_scoring.py`, see commits

## Entry 130: Reranker Comparison (2026-12-06)

**What**: Review Priority 3 step 1-2: the cross-encoder became configurable, and three alternatives were measured against the current one. The current one stays.

**Why**: Item 10 of the architecture review; the reranker sets the final order and can be swapped without a reindex.

**How**:
- `search.rerank_model`; `temoa eval --rerank-model NAME`, repeatable, one load per model; eval prints median search time (ab9d587)
- bge and mxbai return sigmoid scores by default; every reranker now returns logits so the time boost means the same for each
- Hybrid, 54 judged searches, with and without time boost: L-12, mxbai-xsmall and bge-base all within noise of L-6 or worse, at 2-4x the time
- `CLAUDE.md`: amoxtli runs all-mpnet-base-v2

**Decisions**: DEC-120

**Files**: `reranker.py`, `cli.py`, `evaluation.py`, `server.py`, `search_core.py`, see commits

## Entry 131: Heading Chunks Go Live (2026-12-07)

**What**: Long notes are now chunked at headings, with title and heading on later chunks. Built as an option, tested on a separate index, then made live for amoxtli.

**Why**: Review Priority 3 item 10. The reranker comparison (Entry 130) showed the misses come from what the reranker reads, not which model reads it.

**How**:
- `index.chunk_strategy: headings`; raw-body offsets for the reranker; whole words at window edges (858d9df)
- Test index via `TEMOA_CONFIG_PATH` with its own `index_path`: 37-minute build, 33,322 entries
- First eval at noise; the losers were ungraded new results. Pooled the top 10 of both indexes for the 54 judged searches, Claude graded the 246 ungraded notes blind to the index (52 relevant), recorded with `judge_batch.py record`
- After grading: hybrid recall@10 0.765 to 0.812, floods 2 to 0; semantic right-first 45 to 47
- Installed by copying the test embeddings into `.temoa/all-mpnet-base-v2/`, `temoa reindex` to catch up (18 notes, 86 entries); live eval matched the test

**Decisions**: DEC-121

**Files**: `engine/chunking.py`, `engine/vault_reader.py`, `config.py`, `cli.py`, `server.py`, `synthesis.py`, `~/.config/temoa/config.json`


## Entry 132: Newer Embedders Measured; MPS Padding Fix (2026-12-07)

**What**: Arctic-embed-m-v1.5 and granite-embedding-english-r2 tested against all-mpnet-base-v2 on test indexes with pooled grading. Neither beat it; all-mpnet-base-v2 stays. Index builds on MPS now pad batches to multiples of 64 tokens.

**Why**: Review Priority 3 item 10, the last open part. Philip asked Claude to work through it alone, with a wrapup between steps.

**How**:
- Query and document prompts per model in `ModelRegistry` (3e53649)
- Three failed builds: out of MPS memory at batch 803 of 1042, then early. Slicing with `empty_cache` did not help (fdaeabc, then removed); a test showed driver memory growing per padded shape; padding to 64 fixed it (83c9d59)
- Granite at 1024 tokens: 26 s per batch; capped at 512 (01616a7), 92-minute build
- `scripts/pool_indexes.py` replays the judged searches on each index and writes a `judge_batch.py` batch without saying which index returned a note. Claude graded 188 + 145 notes
- After grading, hybrid recall@10: live 0.696, arctic 0.693, granite 0.686

**Decisions**: DEC-122

**Files**: `engine/models.py`, `engine/engine.py`, `engine/pipeline.py`, `tests/test_embedding_prompts.py`, see commits

## Entry 133: Excluded Paths and Body-less Notes (2026-12-07)

**What**: `index.exclude` takes vault-relative globs; amoxtli drops `log/`, session transcripts, agent memory and Claude's working files in `clauding/`. Empty notes are skipped, and notes with no body embed their title with the description.

**Why**: Granite (Entry 132) ranked empty files, mostly logs, into top 10s. Philip: log files have no value; history, memoranda, zeitgeist and resonance in `clauding/` do.

**How**:
- Skip list was hardcoded from Synthesis; `index.exclude` adds to it. `glob_match` because `Path.match` on 3.11 treats `**` like `*` (7934555)
- Incremental reindex already treats a file the reader stops returning as deleted: 113 files dropped without a rebuild
- `temoa eval` leaves out relevant judgments on excluded paths (8, mostly zeitgeist logs); hybrid recall@10 0.696 to 0.697
- Title for body-less notes (37dcdab): test index, 11 probe searches and the eval identical to live; installed by copying the embeddings after the `:45` cron, then `temoa reindex`

**Decisions**: DEC-123

**Files**: `engine/vault_reader.py`, `config.py`, `cli.py`, `server.py`, `tests/test_index_exclude.py`, `docs/DEPLOYMENT.md`, `~/.config/temoa/config.json`

## Entry 134: One Index Layer, Dead Code Out (2026-12-07)

**What**: Review Priority 3 item 11, structure part. `SynthesisClient` builds the embedding engine, vault reader and store itself and carries `find_similar`; `engine/pipeline.py` is gone. Dead code, duplicate metadata builders and unused dependencies removed. pyflakes found a time-boost bug.

**Why**: Two layers did one job: `EmbeddingPipeline` only constructed three objects and held two methods, and every caller reached through `client.pipeline`. Philip asked for the merge and the dead code.

**How**:
- Merge (9d332bd): snippet helpers to `snippets.py`; `process_vault` and `clean_stale_entries` went with the module (nothing called them)
- Dead code (e3bef29), found with vulture and checked by hand: 273 lines, including an `IndexError` class that shadowed the builtin and the `set_score`/`score_view` envelope nothing wrote through
- Bug (ccc829c): the time-boost `except` logged an undefined name, so an unreadable note raised `NameError` and failed the search; regression test fails on the old code
- `_entry_metadata` replaces two copies; pyyaml, beautifulsoup4, python-frontmatter, obsidiantools dropped; `install-tool.sh` rerun (8f24f62)
- Eval identical before and after (hybrid recall@10 0.697); live search, stats and reindex checked. The class keeps its historical name
- Not done: SQLite FTS5 (item 11, last part). Two 2025 BM25 files in `.temoa/all-mpnet-base-v2/` that nothing read were deleted (Philip)

**Decisions**: none

**Files**: `synthesis.py`, `snippets.py`, `engine/`, `pipeline.py`, `time_scoring.py`, `pyproject.toml`, `uv.lock`, see commits

## Entry 135: FTS5 Measured Against rank_bm25 (2026-12-07)

**What**: Item 11's last question. An FTS5 prototype with `BM25Index`'s interface, built from the same text and tokens, compared on build, size, load, memory, speed, agreement and judged-search recall. Stale 2025 BM25 files deleted first (Philip).

**Why**: The review named FTS5 as a home for keyword search, metadata and chunk text. Philip asked to evaluate it.

**How**:
- `scripts/experiments/fts5/`: prototype, `compare.py`, `results.json`
- Ranking is a match: within noise in hybrid (0.680 vs 0.697, 3 better, 5 worse), 90% shared top 10
- Memory is the difference: rank_bm25 adds 423 MB to a process, FTS5 5 MB; the server's footprint is 2.1 GB (RSS shows 88 MB because macOS compresses)
- Incremental update of 20 notes: 0.02 s, against today's full BM25 rebuild on every reindex

**Decisions**: DEC-124 (Proposed)

**Files**: `scripts/experiments/fts5/`, `scripts/README.md`

## Entry 136: Keyword Search Moves to SQLite FTS5 (2026-12-07)

**What**: DEC-124 implemented. `BM25Index` keeps its interface and runs on `.temoa/keyword_index.db`; incremental reindex updates only the notes that changed.

**Why**: Philip accepted DEC-124: same ranking within noise, about 420 MB less memory on a 16 GB machine.

**How**:
- Contentless FTS5 table plus a notes table (text stored once: 86 MB, not the prototype's 133 MB)
- Per-thread connections, reopened when a full build has renamed a new file into place; incremental updates need no reopen
- `_ensure_bm25`: a reindex with no note changes builds a missing index, so the first cron run after the switch migrates; old pickles deleted on build
- Tests ported: reload by inode, incremental update seen by another reader, failed build keeps the old index, migration from pickles
- Live: server footprint 2.12 to 1.80 GB; hybrid recall@10 0.680, right first 47 of 54
- `rank-bm25` dropped; `install-tool.sh` rerun

**Decisions**: DEC-124

**Files**: `bm25_index.py`, `synthesis.py`, `tests/test_index_reload.py`, `tests/test_edge_cases.py`, `tests/test_reindex.py`, `pyproject.toml`, `uv.lock`, docs

## Entry 137: Vector Metadata Measured (2026-12-07)

**What**: The memory cost of `metadata.json` and three ways to cut it, measured in separate processes.

**Why**: After FTS5 (Entry 136) the vector metadata was the next memory item; Philip asked to measure it.

**How**:
- `scripts/experiments/metadata/compare.py` and `results.json`
- tracemalloc said 72 MB, but macOS charges 142 MB: the JSON parse peak stays with the process. Sharing frontmatter after loading therefore saves nothing; only a format that never builds the duplicates does
- Per-note file 44 MB, SQLite 3 MB. Per-search metadata work is milliseconds in every variant

**Decisions**: DEC-125 (Proposed)

**Files**: `scripts/experiments/metadata/`, `scripts/README.md`

## Entry 138: metadata.json Stores Note Fields Once (2026-12-07)

**What**: DEC-125 implemented. `EmbeddingStore` writes each note's fields once and rebuilds the same entry dicts on load.

**Why**: Philip accepted DEC-125: about 100 MB less memory, with the change confined to the store.

**How**:
- `pack_metadata` / `unpack_metadata` / `read_metadata` in `engine/store.py`; old list-format files still load (9874031)
- Tests read the file through `read_metadata`; new tests for round trip, shared objects and the old format
- Live file converted once by loading and saving through the store, after a backup; entries and file tracking compared before and after. 32 MB to 8.8 MB
- Server footprint 1.80 to 1.70 GB. Since this morning: 2.12 GB (rank_bm25, old metadata) to 1.70 GB

**Decisions**: DEC-125

**Files**: `engine/store.py`, `tests/test_metadata_format.py`, `tests/test_reindex.py`

## Entry 139: Release v3.0.0 (2026-12-07)

**What**: v3.0.0 tagged, pushed and published on GitHub: 80 commits since v2.3.0, the search-quality work of Entries 120-138.

**Why**: Philip asked for a release at the end of a long session. A major version because DEC-114 removed `temoa vaults`, `/vaults` and the `vault` parameter (Philip chose 3.0 over 2.4).

**How**:
- CHANGELOG 3.0.0 entry: summary, then Added, Changed, Removed (the removal marked BREAKING), Fixed, with commit links; the old `[Unreleased]` items folded in
- 26 of the session's commits carried `Claude-Session:` lines against Philip's CLAUDE.md. Before the push they were reworded with `git filter-branch --msg-filter` over the unpushed range (trees unchanged, backup branch kept until the push), and the hashes cited in DECISIONS, the chronicle, CONTEXT and `scripts/` were remapped (f1927d8). The project memory that allowed system-supplied attribution was corrected
- `install-tool.sh` rerun; server restarted

**Decisions**: none

**Files**: `CHANGELOG.md`, `pyproject.toml`, `uv.lock`, CLAUDE.md, `docs/IMPLEMENTATION.md`

## Entry 140: Cross-Encoder Stays on CPU; Embeddings Stored as float16 (2026-12-07)

**What**: The two remaining footprint tasks from CONTEXT. The cross-encoder was tried again on MPS and kept on CPU. `embeddings.npy` is now float16 (DEC-126).

**Why**: Entry 129's growth on MPS looked like the per-shape cause DEC-122 fixed for index builds, and float16 embeddings would halve the 97 MB array.

**How**:
- Captured the 30 (query, text) pairs the reranker sees for 80 recent logged queries (always 30, so one batch; only the padded length varies) and replayed them per device in fresh processes:

| Cross-encoder | MPS driver memory after 80 | Median / p90 per query |
|:--|--:|--:|
| CPU | none (RSS 1.18 GB) | 575 / 862 ms |
| MPS, pad to longest | 18.3 GB after 40, then out of memory | |
| MPS, pad to multiple of 64 | 4.7 GB, flat | 471 / 735 ms |
| MPS, pad to multiple of 128 | 2.6 GB, flat | 458 / 700 ms |
| MPS, pad to 512 | 2.1 GB, flat | 697 / 702 ms |

- MPS scores matched CPU within 1e-5, top 10 order identical for all 80
- Live server, 40 probe searches: CPU 2,202 MB footprint, 42 s; MPS pad-128 3,876 MB, then 3,878 MB after 40 more, 37 s. Padding fixes the growth, but 1.7 GB for about 5 s per 40 searches is the wrong trade on a 16 GB machine. Reverted; the reason is in `reranker.py`
- float16: eval unchanged in both modes (semantic recall@10 0.626, MRR 0.919; hybrid 0.680, 0.929, right first 47 of 54). Cast on load with a float16 matrix product, the median search went 0.69 to 1.01 s: numpy has no BLAS path for float16
- `similarities()` now upcasts 4,096 rows at a time: 3.8 ms against 12.5 ms for the old float32 product plus full-matrix norms. Scores within 5e-4 of float32
- Live file converted after a backup (scratchpad only); 97 to 48 MB. Server footprint 2,202 to 2,079 MB over the same 40 searches; eval medians 0.64 / 0.70 s. `temoa reindex` afterwards kept float16

**Decisions**: DEC-126

**Files**: `engine/store.py`, `engine/engine.py`, `reranker.py` (comment), `tests/test_reindex.py`

## Entry 141: Matched Excerpt and Compact --json for Agents (2026-12-07)

**What**: Review Priority 3 item 12, first half. Every result carries `excerpt`, `section` and `line`; `temoa search --json` prints a compact payload, `--json --full` the old one (DEC-127).

**Why**: Agents are the users, and the `temoa-search` skill tells them to use `--json` and read descriptions before files. The description says what a note is about, not what it says about the query; the JSON was 19-22 KB per 10 results, most of it frontmatter (one note's `not_members` list alone was 12 links) and six scores.

**How**:
- `excerpts.py`: the region is the matched heading chunk (`chunk_start`/`chunk_end` index the raw body since DEC-121), widened to whole lines because sliding-window offsets inside long sections are approximate; a whole note or a keyword-only hit uses the body. The paragraph with the most distinct query words wins, then 80+ characters over shorter (bylines, dates), then most occurrences. HTML blocks and heading-only paragraphs are skipped. Trimmed to 300 characters around the first query word
- Added in `search_core.finish()`, so the server and local paths match; 0.5 ms per result, about 6 ms per 10-result search (30 logged queries, 300 results, 5 without an excerpt)
- Compact result: `path`, `title`, `type`, `description`, `excerpt`, `section`, `line`, `tags`, `created`, `score` (the score that set the order). Excerpt dropped when it repeats the description (gleanings). 7-8 KB against 19-22 KB for the same three searches
- Text output gains a `Match (section, line N):` line
- `temoa-search` skill (tlatecpana) updated: read `excerpt`, then `Read` at `line` instead of the whole note
- Tests: `test_excerpts.py`; CLI tests use `--full` where they check search fields, two new for compact and full. 393 passed

**Decisions**: DEC-127

**Files**: `excerpts.py`, `search_core.py`, `cli.py`, `tests/test_excerpts.py`, `tests/test_cli.py`, `docs/CLI.md`

## Entry 142: Judged Set Grown to 73 Searches (2026-12-07)

**What**: 20 more real searches graded blind by Claude with `scripts/judge_batch.py`: 282 pooled notes, 129 relevant. The eval now runs on 73 searches with a relevant note (74 judged).

**Why**: Every eval number rested on 54 searches, and 244 real searches from the last two weeks had no judgment. The backlog items (reranker blending, score calibration) need a larger set to show whether they matter.

**How**:
- `prepare --searches 20` picked the 20 newest eligible searches (Q682-Q1037): resonance and zeitgeist themes, Medicare, pre-Code film, research fraud, Rachel Dolezal, the Sabbateans, TOLTECAYOTL
- Graded batch by batch, query wording taken literally ("Westenberg two kinds of bosses": her second-brain notes are N, so that search has no relevant note and counts as hybrid's one flood). Reasons in `.temoa/claude-judgments.jsonl`
- Eval, hybrid then semantic: recall@10 0.729 / 0.662, MRR 0.913 / 0.920, floods 1 / 3 of 74, right note first in hybrid 61 of 73. On the new searches alone (judge claude): 0.756 / 0.679. Hybrid stays ahead. Compare only with numbers from here on

**Decisions**: none

**Files**: none in the repo (judgments are in the search log)

## Entry 143: Hybrid Buried Semantic Finds at the Pool, Not the Rerank (2026-12-07)

**What**: The backlog's "hybrid buries good semantic results", checked on the 73-search set. Hybrid now keeps semantic's top 15 notes in its candidate pool and blends fused rank into the order of its top results (DEC-128).

**Why**: CONTEXT after Entry 142: check whether the problem still exists before building position-aware blending.

**How**:
- Per relevant note, semantic against hybrid: hybrid found 68 that semantic missed and dropped 47 that semantic had in its top 10; where both found a note, hybrid ranked it 3+ lower 23 times and never 3+ higher
- Each dropped note traced through the pipeline: 22 never reached hybrid's pool of 30 (fused rank cut them), 25 were in it and lost the rerank. 16 of the 22 scored above hybrid's 10th result on the cross-encoder: lost only to the pool cut
- Bigger pools: 45 gave recall@10 0.730, 60 gave 0.721, search time 1.0 and 1.4 s. No
- Semantic reserve in the pool (`keep_semantic_floor`): 10, 15, 20 gave 0.734, 0.739, 0.726. 15: +7 relevant notes into the top 10, -3; right first 61 to 62
- Blending simulated offline on captured pools (fused rank, cross-encoder score, judgments): a full blend at 0.25 put a relevant note first in 67 of 73 (62 without) but cost recall (0.734 to 0.698); min-max scaling of the cross-encoder changed nothing; reordering only within the top 10 kept recall and gave 66. The 5 fixed searches had a resonance or zeitgeist list, or a near-duplicate, first; 1 got worse (rejection sensitive dysphoria: a session history beat the memo)
- Live pipeline with recency on: hybrid recall@10 0.739, MRR 0.947, right first 66 of 73 (was 0.729, 0.913, 61). Semantic unchanged. Search time unchanged (0.70 s)
- The archived qmd plan's positional weights (75/60/40 by fused position, whole list) scored 0.681 recall in the simulation

**Decisions**: DEC-128

**Files**: `synthesis.py`, `pipeline.py`, `search_core.py`, `cli.py`, `tests/test_pipeline.py`, `tests/test_search_core.py`, `docs/SEARCH-MECHANISMS.md`, `docs/DEPLOYMENT.md`, `docs/CLI.md`
