# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [3.0.0] - 2026-12-07

A search-quality and footprint release. It is a major version because the server now serves one vault: `temoa vaults`, `/vaults` and the `vault` parameter are gone. Every change was measured against judged searches with `temoa eval`, and Claude grades new results in batches to grow that set. Long notes are now cut at headings, hybrid is the default mode, and query filters run before retrieval. Newer embedding models and rerankers were tested and the current ones kept. Keyword search moved from a pickled rank_bm25 index to SQLite FTS5, and `metadata.json` stores each note's fields once: the server's memory went from 2.1 GB to 1.7 GB.

### Added

- `index.chunk_strategy: headings` cuts long notes at headings, with title and heading on later chunks. On amoxtli, hybrid recall@10 went from 0.765 to 0.812 and floods from 2 to 0 (DEC-121) ([858d9df](https://github.com/pborenstein/temoa/commit/858d9df))
- `index.exclude`: vault-relative globs left out of the index (`log/**`, `clauding/*.md`); `temoa reindex` drops newly excluded notes, and `temoa eval` leaves out judgments on them (DEC-123) ([7934555](https://github.com/pborenstein/temoa/commit/7934555))
- `search.rerank_model` and `temoa eval --rerank-model`: choose and compare cross-encoders (DEC-120) ([ab9d587](https://github.com/pborenstein/temoa/commit/ab9d587))
- `search.rerank_text` (`title` or `content`) and `search.rerank_text_chars`: let the cross-encoder read the note instead of its title; `temoa eval --rerank-text` compares them ([2386c7f](https://github.com/pborenstein/temoa/commit/2386c7f))
- `index.enable_chunking`: default for chunking in `temoa index`, `temoa reindex` and `POST /reindex`; `--enable-chunking`/`--no-chunking` override ([2386c7f](https://github.com/pborenstein/temoa/commit/2386c7f))
- Embedding models can carry query and document prompts and a token cap; arctic-embed-m-v1.5, bge-base-en-v1.5 and granite-embedding-english-r2 are registered. Measured against all-mpnet-base-v2, none did better (DEC-122) ([3e53649](https://github.com/pborenstein/temoa/commit/3e53649))
- `temoa review sheet` / `temoa review record`: grade judged searches in an Obsidian note ([f68e827](https://github.com/pborenstein/temoa/commit/f68e827))
- `scripts/judge_batch.py`: Claude grades logged searches in batches, to grow the eval set ([8cde8c9](https://github.com/pborenstein/temoa/commit/8cde8c9)) ([ea1bef1](https://github.com/pborenstein/temoa/commit/ea1bef1))
- `scripts/pool_indexes.py`: compare two indexes by pooled, blind grading
- Search output says how to record a judgment ([67356f8](https://github.com/pborenstein/temoa/commit/67356f8))
- Harvest review rejections; 23 noisy missed judgments removed ([e66ec7e](https://github.com/pborenstein/temoa/commit/e66ec7e))

### Changed

- Hybrid is the default search mode (`search.hybrid_enabled: true`; `--semantic` for semantic only). Filtered searches keep weak matches, and hidden and inactive notes leave the pool before retrieval (DEC-117, DEC-118, DEC-119) ([4b11ae1](https://github.com/pborenstein/temoa/commit/4b11ae1))
- Query filters (`--type`, `--tag`, `--prop`, `--path`, `--file`) select notes from the index metadata before retrieval, so a rare type or tag no longer has to rank into the candidate pool (DEC-116) ([6e0bc6f](https://github.com/pborenstein/temoa/commit/6e0bc6f))
- Keyword search runs on SQLite FTS5 (`.temoa/keyword_index.db`) instead of a pickled rank_bm25 index: 423 MB less memory, ranking within noise, and incremental reindex updates only changed notes (DEC-124) ([1ef207b](https://github.com/pborenstein/temoa/commit/1ef207b))
- `metadata.json` stores each note's fields once: 32 MB to 8.8 MB on disk, about 100 MB less memory. Old files still load (DEC-125) ([9874031](https://github.com/pborenstein/temoa/commit/9874031))
- One vault per server; `--vault FOLDER` searches any folder in-process (DEC-114) ([10b8733](https://github.com/pborenstein/temoa/commit/10b8733))
- The server keeps the embedding index in memory and rereads it only when its files change ([9536b69](https://github.com/pborenstein/temoa/commit/9536b69))
- Server handlers run on worker threads, with shared caches locked ([7c37a61](https://github.com/pborenstein/temoa/commit/7c37a61))
- Description snippets are read only for returned notes, and hybrid embeds the query once (DEC-115) ([e25f914](https://github.com/pborenstein/temoa/commit/e25f914)) ([75d7079](https://github.com/pborenstein/temoa/commit/75d7079))
- BM25 ranks on its own, without the post-hoc tag boost; tokens split on word boundaries; the semantic pool counts notes, not chunks ([e154961](https://github.com/pborenstein/temoa/commit/e154961))
- Every cross-encoder scores in logits, so the time boost means the same for each ([6f97ae0](https://github.com/pborenstein/temoa/commit/6f97ae0))
- The cross-encoder runs on CPU: on MPS memory grew about 0.3 GB per search ([404aa97](https://github.com/pborenstein/temoa/commit/404aa97))
- Notes with no body embed their title with their description ([37dcdab](https://github.com/pborenstein/temoa/commit/37dcdab))
- `SynthesisClient` builds the embedding engine, reader and store itself; `engine/pipeline.py` is gone ([9d332bd](https://github.com/pborenstein/temoa/commit/9d332bd))
- `SearchLog` uses stdlib `sqlite3` ([6280c25](https://github.com/pborenstein/temoa/commit/6280c25))

### Removed

- **BREAKING**: `temoa vaults`, the `/vaults` endpoint and the `vault` query parameter; a `vaults` key in config is ignored (DEC-114) ([10b8733](https://github.com/pborenstein/temoa/commit/10b8733))
- Notes with no body and no description are no longer indexed ([7934555](https://github.com/pborenstein/temoa/commit/7934555))
- About 270 lines of dead code, including the pickled BM25 index, an `IndexError` class that shadowed the builtin and the unused `tag_boost` option ([e3bef29](https://github.com/pborenstein/temoa/commit/e3bef29)) ([1ef207b](https://github.com/pborenstein/temoa/commit/1ef207b))
- Dependencies `rank-bm25`, `aiosqlite`, `pyyaml`, `beautifulsoup4`, `python-frontmatter`, `obsidiantools` ([8f24f62](https://github.com/pborenstein/temoa/commit/8f24f62)) ([6280c25](https://github.com/pborenstein/temoa/commit/6280c25))

### Fixed

- Index builds on MPS ran out of memory: each padded batch length kept its own driver memory. Batches now pad to multiples of 64 tokens ([83c9d59](https://github.com/pborenstein/temoa/commit/83c9d59)) ([fdaeabc](https://github.com/pborenstein/temoa/commit/fdaeabc)) ([01616a7](https://github.com/pborenstein/temoa/commit/01616a7))
- An unreadable note's modification time made the time boost raise `NameError` and fail the search ([ccc829c](https://github.com/pborenstein/temoa/commit/ccc829c))
- Incremental reindex never chunked changed notes, and left stale chunks behind when a chunked note changed or was deleted ([f7ad169](https://github.com/pborenstein/temoa/commit/f7ad169))
- Time boost followed neither symlinked notes nor future modification times correctly ([3a04f64](https://github.com/pborenstein/temoa/commit/3a04f64)) ([5316e12](https://github.com/pborenstein/temoa/commit/5316e12))
- A snippet whose only period came early was emptied instead of cut at a word ([34b43bb](https://github.com/pborenstein/temoa/commit/34b43bb))
- `temoa stats` and `/health` counted index entries as files ([7054864](https://github.com/pborenstein/temoa/commit/7054864))
- `--vault` took only an existing path, and some paths used `default_model` instead of the vault's model ([39252c1](https://github.com/pborenstein/temoa/commit/39252c1))
- `temoa vaults` read a Config attribute that doesn't exist ([d2cb171](https://github.com/pborenstein/temoa/commit/d2cb171))
- The uv tool install resolved newer libraries than `uv.lock` ([ecec575](https://github.com/pborenstein/temoa/commit/ecec575))
- `--json` results no longer include `content` or `rerank_text`; hybrid output for 10 results went from 59 KB to 20 KB
- Harvest and judge-batch: agent context files were imported as judgments, unrelated grep output counted, and development probes were picked ([8ed2808](https://github.com/pborenstein/temoa/commit/8ed2808)) ([9c880df](https://github.com/pborenstein/temoa/commit/9c880df)) ([7e579de](https://github.com/pborenstein/temoa/commit/7e579de))

## [2.3.0] - 2026-11-28

`temoa search` now goes through the warm server: about 0.3 s per search instead of 4.5 s, with the same results. Every search is logged with an id, the agent's session, and which side answered. Agents record which results helped with `temoa judge`, and `temoa eval` replays judged searches to measure ranking changes. The final order now follows the cross-encoder. The documentation is rewritten for agents using the CLI.

### Added

- `temoa search` asks the launchd server first and searches in-process when the server is down or running different code, printing the reason on stderr. A code fingerprint sent with each request keeps a stale server from answering. `--local` and `TEMOA_NO_SERVER=1` skip the server; `--json` output has `served_by` ([9e6c162](https://github.com/pborenstein/temoa/commit/9e6c162))
- Search log columns `caller`, `session` and `served_by`, added to existing logs on startup. The CLI prints `[search N]` and returns `log_id`; `--session` defaults to `TEMOA_SESSION`, then `CLAUDE_CODE_SESSION_ID`; `TEMOA_CALLER` names scripts. `temoa log` shows ids and filters by `--session` ([9fcddd0](https://github.com/pborenstein/temoa/commit/9fcddd0))
- `temoa eval`: replays judged searches under one or more configurations (mode, candidate pool, rerank, time boost) and reports recall@10, MRR and flood rate; `--pool N` compares candidate pools ([5a66ac7](https://github.com/pborenstein/temoa/commit/5a66ac7))
- `temoa judge ID --used/--irrelevant/--missed PATH`: records which results of a search helped, in a `judgments` table beside the search log; `temoa log` shows judged counts ([d19df25](https://github.com/pborenstein/temoa/commit/d19df25))
- `scripts/import_harvest.py`: imports harvested transcript candidates as judgments under judge `harvest` ([a837f2d](https://github.com/pborenstein/temoa/commit/a837f2d))
- Filter options `--tag`, `--exclude-tag`, `--prop KEY=VALUE`, `--exclude-prop`, `--file`, `--exclude-file`, `--exclude-path` ([291342b](https://github.com/pborenstein/temoa/commit/291342b))
- `temoa search --path TEXT` (repeatable): searches only files whose vault-relative path contains TEXT, filtering before retrieval ([4c18fd0](https://github.com/pborenstein/temoa/commit/4c18fd0))
- `/search` accepts `bm25_only`, `caller` and `session`, and returns `served_by` and `log_id`; `/health` reports `code_fingerprint` ([a97d96b](https://github.com/pborenstein/temoa/commit/a97d96b)) ([9e6c162](https://github.com/pborenstein/temoa/commit/9e6c162)) ([9fcddd0](https://github.com/pborenstein/temoa/commit/9fcddd0))
- `docs/CLI.md`, a full command reference; `docs/MODERNIZATION.md` ([408eaee](https://github.com/pborenstein/temoa/commit/408eaee))

### Changed

- CLI and server build searches through one function, `search_core.run_search()`. The server now over-fetches `limit × 3` (was 2) and seeds query expansion from 5 results (was 20), matching the CLI; the CLI gains the server's semantic fallback when hybrid fails ([a97d96b](https://github.com/pborenstein/temoa/commit/a97d96b))
- Both front ends log the vault name; the CLI logged the full path. The CLI now logs timings ([a97d96b](https://github.com/pborenstein/temoa/commit/a97d96b))
- A running server reloads the BM25 index when its files change, so cron reindexes reach it without a restart. BM25 saves are atomic ([462c4a1](https://github.com/pborenstein/temoa/commit/462c4a1))
- `search.candidate_pool` sets a minimum candidate pool (default 0: `limit × 3`, as before). A floor of 100 was tried and measured with `temoa eval`; it showed no gain ([6128178](https://github.com/pborenstein/temoa/commit/6128178)) ([d351fda](https://github.com/pborenstein/temoa/commit/d351fda))
- `/search` accepts `limit` up to 1000 (was 100) ([9e6c162](https://github.com/pborenstein/temoa/commit/9e6c162))
- README, ARCHITECTURE, DEPLOYMENT, SEARCH-MECHANISMS and the launchd README rewritten for CLI plus warm server; Tailscale and phone material removed

### Fixed

- Final order follows the cross-encoder. Time boost ran after reranking and re-sorted by boosted similarity or RRF, so the cross-encoder chose which results were returned but not their order. Time boost now adds up to 0.2 to the cross-encoder score, and the limit is applied after it ([8256bd2](https://github.com/pborenstein/temoa/commit/8256bd2))
- With reranking, `--limit` above 100 returned at most 100 results ([8256bd2](https://github.com/pborenstein/temoa/commit/8256bd2))
- Tag filter crashed on notes whose `tags` is null ([291342b](https://github.com/pborenstein/temoa/commit/291342b))
- Path filters matched the absolute path, so excluding a pattern that named a folder above the vault dropped every result ([291342b](https://github.com/pborenstein/temoa/commit/291342b))
- `--prop` never matched list properties such as `author` ([291342b](https://github.com/pborenstein/temoa/commit/291342b))
- Semantic `--json` output lacked `search_mode` ([caa72e7](https://github.com/pborenstein/temoa/commit/caa72e7))
- Transcript harvester read the new `[search N]` header as part of the query ([787093a](https://github.com/pborenstein/temoa/commit/787093a))
- Frontmatter parsed as empty whenever stderr was replaced (pytest, click's CliRunner); fixed in nahuatl-frontmatter `6580f88`
- Tests wrote about 10 rows per run to the vault's real search log ([6c07f22](https://github.com/pborenstein/temoa/commit/6c07f22))

### Removed

- `temoa archaeology` and `engine/temporal_archaeology.py` ([dd38322](https://github.com/pborenstein/temoa/commit/dd38322))
- CORS middleware, used only by the former web UI ([29f8791](https://github.com/pborenstein/temoa/commit/29f8791))
- Dead config keys `search.default_query_filter`, `server.cors_origins`, `rate_limits.archaeology_per_hour`. Daily notes were never excluded by default in v2 ([29f8791](https://github.com/pborenstein/temoa/commit/29f8791))

## [2.2.0] - 2026-10-22

First step of the search-quality plan: mining Claude Code transcripts for
what agents did after each `temoa search`, as candidate relevance judgments.

### Added

- Transcript harvester `scripts/harvest_transcripts.py`: finds each `temoa search` in Claude Code transcripts and labels returned, opened, cited, and grep-found paths as candidate judgments; `scripts/show_candidates.py` prints them; how-to in `scripts/README.md` ([5c0c9fb](https://github.com/pborenstein/temoa/commit/5c0c9fb))
- Search-quality plan `docs/SEARCH-QUALITY-PLAN.md`: outcome logging, judged test set, eval ([42bb792](https://github.com/pborenstein/temoa/commit/42bb792))
- txtai research notes in `docs/RESEARCH-NOTES.md` ([38100b0](https://github.com/pborenstein/temoa/commit/38100b0))

### Changed

- Users are now LLM agents only: "mobile-first" principle replaced with "agent-first", web UI instrumentation dropped from the plan ([27b4d43](https://github.com/pborenstein/temoa/commit/27b4d43)) ([2d3a9f9](https://github.com/pborenstein/temoa/commit/2d3a9f9)) ([30ea5e3](https://github.com/pborenstein/temoa/commit/30ea5e3))

## [2.1.0] - 2026-07-04

The embedding engine is now a first-class temoa package. The vendored
`synthesis/` directory (a snapshot of the pre-temoa standalone Synthesis
project) has been removed; the modules temoa actually uses live in
`src/temoa/engine/`.

### Added

- Persistent search query log: SQLite `search_log.db`, `temoa log` command with `--detail` and `--stats` ([d2dbaba](https://github.com/pborenstein/temoa/commit/d2dbaba)) ([e604677](https://github.com/pborenstein/temoa/commit/e604677))

### Changed

- Synthesis engine extracted into `src/temoa/engine/`; sys.path hack removed, `synthesis_path` config key now optional and ignored (old configs keep working) ([6cb546a](https://github.com/pborenstein/temoa/commit/6cb546a))
- v1-era chronicles and gleaning docs archived to `docs/archive/chronicles-v1/`; tracking docs reframed around the pure search engine ([d9ed540](https://github.com/pborenstein/temoa/commit/d9ed540))

### Removed

- Vendored `synthesis/` directory (~40 files: standalone CLI, visualizer, docs, pyproject, uv.lock) ([6cb546a](https://github.com/pborenstein/temoa/commit/6cb546a))
- Dead `src/temoa/ui/` directory and unused `GleaningError` left over from the v2.0 rebuild ([d9ed540](https://github.com/pborenstein/temoa/commit/d9ed540))

### Fixed

- `temoa archaeology` crashed with a nonexistent `top_k` argument, and its display read response fields the client never returned ([6cb546a](https://github.com/pborenstein/temoa/commit/6cb546a))

## [2.0.0] - 2026-06-07

Complete rebuild as a pure search engine. UI, gleanings extraction, and knowledge
graph have been removed from this repo — gleaning functionality lives in
[pixquitl](https://github.com/pborenstein/pixquitl).

### Added

- Composable pipeline abstraction (`pipeline.py` + `server_filters.py`) ([1eb65a0](https://github.com/pborenstein/temoa/commit/1eb65a0)) ([f127f68](https://github.com/pborenstein/temoa/commit/f127f68))
- `--type` / `--exclude-type` filtering via `normalize_type()` from `nahuatl_frontmatter` ([a826237](https://github.com/pborenstein/temoa/commit/a826237))

### Removed

- ⚠️ **BREAKING**: Web UI (search, management, harness, inspector views) removed
- ⚠️ **BREAKING**: Gleaning extraction removed — use pixquitl instead
- ⚠️ **BREAKING**: Knowledge graph build/serve removed
- server.py reduced from 2671 to 430 lines ([c83bfde](https://github.com/pborenstein/temoa/commit/c83bfde)) ([1ef34ca](https://github.com/pborenstein/temoa/commit/1ef34ca))

## [1.1.0] - 2026-06-07

Last version with web UI, gleanings extraction, and knowledge graph.
Tag `v1.1.0` to restore this version.

## [1.0.0] - 2026-03-28

First stable release. Local semantic search server for Obsidian vaults with
multi-stage search pipeline (semantic + BM25 + frontmatter), web UI, and
macOS launchd service management.

### Added

- Semantic search via Synthesis engine with configurable embedding models (all-MiniLM-L6-v2, all-mpnet-base-v2, all-MiniLM-L12-v2)
- BM25 keyword search with hybrid score blending (live slider)
- Cross-encoder reranking for result quality
- TF-IDF query expansion
- Time-aware scoring for recency weighting
- Frontmatter-aware search with tag boosting and description indexing
- Adaptive chunking for large documents ([ebbc70b](https://github.com/pborenstein/temoa/commit/ebbc70b))
- Obsidian-compatible filter syntax for search results ([4ba9053](https://github.com/pborenstein/temoa/commit/4ba9053))
- Query Filter pre-filtering with 15-20x speedup ([876ff8d](https://github.com/pborenstein/temoa/commit/876ff8d))
- Multi-vault support with per-vault model configuration ([94978f7](https://github.com/pborenstein/temoa/commit/94978f7))
- Incremental reindexing ([3b2c54e](https://github.com/pborenstein/temoa/commit/3b2c54e))
- Gleaning extraction from daily notes with URL normalization ([a5585da](https://github.com/pborenstein/temoa/commit/a5585da))
- GitHub API enrichment for gleaning metadata ([1a7dbd2](https://github.com/pborenstein/temoa/commit/1a7dbd2))
- YouTube oEmbed API for video title extraction ([a665aad](https://github.com/pborenstein/temoa/commit/a665aad))
- Mobile-first web UI with search, management, and harness views
- Search harness and Inspector for parameter tuning ([73289ac](https://github.com/pborenstein/temoa/commit/73289ac))
- PWA support ([ebf18fa](https://github.com/pborenstein/temoa/commit/ebf18fa))
- CLI with search, index, extract, config, and vaults commands
- macOS launchd service with modern bootstrap/bootout API ([309e608](https://github.com/pborenstein/temoa/commit/309e608))
- Configuration via config.json with environment variable support

### Fixed

- Unicode surrogate sanitization in JSON responses ([03d3468](https://github.com/pborenstein/temoa/commit/03d3468))
- Vault model selection honoring per-vault config ([219313c](https://github.com/pborenstein/temoa/commit/219313c))
- Reindex metadata loss and YAML surrogate escapes ([90c5e2e](https://github.com/pborenstein/temoa/commit/90c5e2e))
- Filter results displaying correctly ([48e8bdf](https://github.com/pborenstein/temoa/commit/48e8bdf))
- Port conflict detection in dev mode ([9e9bfe6](https://github.com/pborenstein/temoa/commit/9e9bfe6))

### Changed

- Eliminated double vault scan in incremental reindex ([584bd7f](https://github.com/pborenstein/temoa/commit/584bd7f))
- Per-vault filter state management ([2b6a36a](https://github.com/pborenstein/temoa/commit/2b6a36a))
- Query expansion disabled by default based on production usage ([79aa611](https://github.com/pborenstein/temoa/commit/79aa611))

[Unreleased]: https://github.com/pborenstein/temoa/compare/v3.0.0...HEAD
[3.0.0]: https://github.com/pborenstein/temoa/compare/v2.3.0...v3.0.0
[2.3.0]: https://github.com/pborenstein/temoa/compare/v2.2.0...v2.3.0
[2.2.0]: https://github.com/pborenstein/temoa/compare/v2.1.0...v2.2.0
[2.1.0]: https://github.com/pborenstein/temoa/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/pborenstein/temoa/compare/v1.1.0...v2.0.0
[1.1.0]: https://github.com/pborenstein/temoa/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/pborenstein/temoa/releases/tag/v1.0.0
