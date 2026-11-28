# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `temoa search --path TEXT` (repeatable): searches only files whose vault-relative path contains TEXT. Filters before retrieval, unlike `--type`, so a small set such as `L/Formulations/` returns results. Works with semantic, hybrid and `--bm25-only`
- `docs/MODERNIZATION.md`: what it takes to move Temoa from web app to CLI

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

[Unreleased]: https://github.com/pborenstein/temoa/compare/v2.2.0...HEAD
[2.2.0]: https://github.com/pborenstein/temoa/compare/v2.1.0...v2.2.0
[2.1.0]: https://github.com/pborenstein/temoa/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/pborenstein/temoa/compare/v1.1.0...v2.0.0
[1.1.0]: https://github.com/pborenstein/temoa/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/pborenstein/temoa/releases/tag/v1.0.0
