# IMPLEMENTATION.md - Temoa Development Plan

> This document is the durable milestone record for temoa as a **pure search
> engine** (v2.0+). For current session state and day-to-day active tasks,
> [CONTEXT.md](CONTEXT.md) is the live source — it is updated every session and
> may be ahead of this file.
>
> The v1 era (UI-centric search tool with gleaning extraction, web UI, and
> graph features) is history: see [History: v1 Era](#history-v1-era-2025-11--2026-05)
> below and `docs/archive/chronicles-v1/`.

**Project**: Temoa - Local Semantic Search Server for Obsidian Vault
**Created**: 2025-11-18
**Status**: Search Quality Experimentation 🔵 ACTIVE
**Last Updated**: 2026-12-07
**Current Version**: 3.0.0
**Current Branch**: `main`

---

## Core Documentation

| Document | Purpose |
|----------|---------|
| [ARCHITECTURE.md](ARCHITECTURE.md) | System architecture, embeddings explanation, data flow |
| [SEARCH-MECHANISMS.md](SEARCH-MECHANISMS.md) | Search algorithms, ranking, score interpretation |
| [chronicles/](chronicles/) | Design discussions and decision history (v2 era) |
| [RESEARCH-NOTES.md](RESEARCH-NOTES.md) | External research, tool comparisons, actionable ideas |
| [CLAUDE.md](../CLAUDE.md) | Development guide for AI sessions |
| This file | Implementation progress tracking |

---

## History: v1 Era (2025-11 – 2026-05)

Temoa started as a UI-centric search tool with a mobile web UI, gleaning
extraction from daily notes, and vault graph features. Phases 0–3.5 plus
production hardening built and polished that tool. In 2026-05 it was rebuilt
as a pure search engine (server.py 2671 → 430 lines): the web UI, graph code,
and gleaning lifecycle were removed. Gleanings now live in
[pixquitl](../../pixquitl).

Condensed milestones (details in `docs/archive/chronicles-v1/`):

| Milestone | Completed | Highlights |
|-----------|-----------|------------|
| Phase 0–1: Foundation | 2025-11-18 | FastAPI + direct Synthesis imports, 400ms search |
| Phase 2: Gleanings + CLI | 2025-11-19 | Extraction system, Click CLI |
| Phase 2.5: Mobile + UI | 2025-11-24 | Tailscale deploy, incremental reindex (30x) |
| Phase 3: Enhanced Features | 2025-12-01 | Multi-vault, cross-encoder reranking, query expansion, time scoring, PWA |
| Production Hardening | 2025-12 – 2026-03 | Security, launchd service, BM25 tag boosting, test hygiene (0 failures), GitHub enrichment |
| Phase 3.5: Adaptive Chunking | 2025-12-30 | Sliding-window chunking, per-vault models |
| Search Harness UI | 2026-01 – 2026-02 | Score mixer, pipeline viewer, query filters (removed in v2) |
| **v2.0 Rebuild: Pure Search Engine** | 2026-05-30 | UI/gleanings/graph removed, composable pipeline, 8-command CLI |

---

## Current Era: Search Quality Experimentation 🔵

**Status**: ACTIVE (since v2.0 rebuild, 2026-05-30)
**Goal**: Use real search-log data to measure and improve search quality

### Done

- [x] v2.0 rebuild: composable pipeline (`pipeline.py`), `server_filters.py`, stripped CLI
- [x] Restore type filtering (`--type`/`--exclude-type`, `include_types`/`exclude_types`) — Entry 97
- [x] Versioned releases v1.1.0 / v2.0.0 — Entry 98
- [x] Documentation overhaul for v2.0.0 — Entry 99
- [x] Zeitgeist integration design notes ([ZEITGEIST-INTEGRATION.md](ZEITGEIST-INTEGRATION.md)) — Entry 100
- [x] Search query logging: SQLite `search_log.db`, `temoa log` / `--detail` / `--stats` — Entry 101
- [x] SEARCH-MECHANISMS.md: cross-encoder score explanation + log reading guide
- [x] Repo cleanup: v1 chronicles archived, tracking reframed — Entry 102, DEC-103
- [x] Synthesis extraction: engine folded into `src/temoa/engine/`, vendored dir deleted — Entry 103, DEC-104
- [x] Fix `temoa archaeology` (nonexistent `top_k` arg, wrong response schema in CLI display); command removed 2026-11-28
- [x] Release v2.1.0; launchd service restarted on new code

### Open

- [ ] Build up search log data from real usage; review with `temoa log --stats`
- [x] Search-quality plan: outcome logging, judged test set, eval — [SEARCH-QUALITY-PLAN.md](SEARCH-QUALITY-PLAN.md), Entry 104
- [x] Plan Phase 0: transcript harvester (`scripts/harvest_transcripts.py`, `scripts/show_candidates.py`) — Entry 105
- [x] Harvested candidates into judgments: 23 searches under judge `harvest` (`scripts/import_harvest.py`) — Entry 115
- [x] Search-quality Phase 1: `caller`, `session`, `served_by` columns (migration), log id printed and in `--json`, `--session`, `temoa log --session` — Entry 110
- [x] MODERNIZATION step 7: UI leftovers removed, user docs rewritten, `docs/CLI.md` — Entry 111
- [x] Rank by cross-encoder score: time boost adds to the cross-encoder logit; limit applied last — Entry 112
- [x] Daily notes: included by default, documented; skill corrected (tlatecpana `29b9d8a`)
- [x] Remove `temoa archaeology` — Entry 112
- [x] Search-quality Phase 2: `judgments` table + `temoa judge <id>`; skill step (tlatecpana) — Entry 114
- [x] Search-quality Phase 3: `temoa eval` (recall@10, MRR, flood rate) — Entry 116; first results in SEARCH-QUALITY-PLAN.md
- [ ] Known-miss list: queries where temoa returned nothing but the answer was in the vault — collect as regression set (plan Phases 1–2)
- [x] Miss analysis: cross-encoder scored titles only; incremental reindex drops chunking — Entry 118, MISS-ANALYSIS.md
- [x] Content reranking and chunking on for amoxtli; reindex merge fixed — DEC-107, Entry 119
- [x] New eval baseline on the live chunked index; harvest "missed" review (23 rejected), harvester grep fix — Entry 120
- [x] Install pinned to `uv.lock` (`scripts/install-tool.sh`); `temoa vaults` fixed — Entry 120
- [x] Search output prints the `temoa judge` command (agents never load the skill) — Entry 121
- [x] `temoa review sheet` / `record`: grade judged searches in Obsidian; Philip graded all 21 — Entry 121
- [x] Pooled review: Claude graded 320 unjudged top-10 notes; content reranking confirmed (DEC-107) — Entry 122
- [x] Agents don't judge (filtered output); batch judging by Claude: `scripts/judge_batch.py`, `/judge-batch` skill (tlatecpana) — Entry 123
- [x] Grow the test set to ~50 judged searches (54), then choose the default: hybrid (recall@10 0.815 vs 0.765, 0 floods vs 4) — DEC-117, Entry 129
- [x] Architecture review of v2.3.0: defects, where search time goes, cleanup, directions — `ARCHITECTURAL-REVIEW-2026-12.md`, Entry 124
- [x] Philip chose what to act on: Priority 1 in order, then B1 — Entry 125
- [x] Review Priority 1: BM25 tag boost and tokenizer; one BM25 granularity; candidate pool counts notes, similarity by one matrix product — DEC-108, DEC-109, Entry 125
- [x] Review A3 (aligned rerank slice) and A5 (titles in embeddings): built, measured, reverted — DEC-111
- [x] Review B1: atomic embedding saves; a rebuild keeps the old index — DEC-110
- [x] Review Priority 2: the server keeps the embedding index in memory and rereads it when its files change; retrieval median 424 ms to 152 ms — DEC-112, Entry 126
- [x] Review Priority 2: `TimeAwareScorer` fixes; `--vault` by name, each vault's model, one storage-dir rule — Entry 127
- [x] Review Priority 2: handlers on worker threads, caches locked — DEC-113, Entry 127
- [x] Scale test on 1002 (140k chunks): description reads dominate; BM25 keeps up — Entry 127
- [x] Drop multi-vault: one vault per server, `--vault PATH` on local CLI commands — DEC-114
- [x] Description snippets only for returned notes; 1002 hybrid median 1.93 s to 0.81 s, ranks unchanged — DEC-115
- [x] Empty description when the snippet's only period falls in its first half: now cut at the last word; 3 notes moved within ranks 7-10
- [x] Hybrid embeds the query once and finds BM25-only notes in one metadata pass; 1002 hybrid median 0.85 s to 0.51 s, ranks unchanged
- [x] Search log on stdlib `sqlite3` (WAL, busy timeout, a connection per call); `aiosqlite` dropped; every server handler is plain `def`
- [x] Query filters run on index metadata before retrieval (MODERNIZATION step 8) — DEC-116
- [x] Status filter (`inactive`, `hidden`) before retrieval; 54 judged searches rank identically — DEC-119
- [x] Filtered searches skip the default `min_score` (poems for "memories of childhood": 0 to 6) — DEC-118
- [x] Cross-encoder on CPU: on MPS memory grew ~0.3 GB per search (eval out of memory at 20 GB); flat on CPU at the same speed — Entry 129
- [x] Time boost follows symlinked notes — Entry 129
- [x] Review Priority 3, rerankers: configurable cross-encoder, eval `--rerank-model`; L-12, mxbai, bge no better than L-6 and 2-4x slower — DEC-120, Entry 130
- [x] Review Priority 3, heading chunks: test index, pooled grading of 246 notes; hybrid recall@10 0.765 to 0.812, floods 2 to 0; live for amoxtli — DEC-121, Entry 131
- [x] Review Priority 3, newer embedder: arctic-embed-m-v1.5 and granite-r2 within noise of all-mpnet-base-v2 after pooled grading of 333 notes; mpnet stays. Query/document prompts per model; MPS builds pad to 64 tokens — DEC-122, Entry 132
- [x] Cross-encoder back on MPS? Padding to 128 tokens stops the growth, but the server holds 3.9 GB instead of 2.2 GB for about 15% faster reranking; stays on CPU — Entry 140
- [x] `index.exclude` globs; amoxtli drops `log/`, transcripts, agent memory and `clauding/` working files (113 files); empty notes skipped; eval leaves out excluded judgments — DEC-123
- [x] Notes with no body embed "title. description" (18 notes); probes and eval unchanged, the reranker already reads titles — DEC-123, Entry 133
- [x] Review Priority 3, storage and structure: `SynthesisClient` owns engine, reader and store (`engine/pipeline.py` gone); 273 lines of dead code; one metadata builder; 4 unused dependencies dropped; time boost NameError fixed — Entry 134
- [x] SQLite FTS5 measured: ranking within noise of rank_bm25, 423 MB less memory, incremental updates — DEC-124 (Proposed), Entry 135
- [x] FTS5 replaces rank_bm25 in `BM25Index`; incremental keyword updates; server footprint 2.12 to 1.80 GB — DEC-124, Entry 136
- [x] `metadata.json` measured: 142 MB; per-note file 44 MB, SQLite 3 MB — DEC-125 (Proposed), Entry 137
- [x] `metadata.json` stores note fields once; 32 MB to 8.8 MB, server 1.80 to 1.70 GB — DEC-125, Entry 138
- [x] Released v3.0.0 (major: one vault per server removed `temoa vaults`, `/vaults`, the `vault` parameter) — Entry 139
- [x] embeddings.npy as float16: eval unchanged, 97 to 48 MB, similarity computed in float32 chunks — DEC-126, Entry 140
- [x] Review Priority 3 item 12, agents: every result has the matched `excerpt`, `section` and `line`; `--json` compact by default (`--full` for all fields); MCP server left until needed — DEC-127, Entry 141
- [x] Judged set grown to 73 searches (20 graded blind by Claude, 282 notes); hybrid recall@10 0.729, right first 61 of 73 — Entry 142
- [x] `temoa index`, `temoa stats` and `/health` count notes as files, not index entries
- [ ] Score baseline: calibrate what a "good" cross-encoder score looks like with known-good queries (plan Phase 3)
- [x] Hybrid burying semantic results: the pool cut did it, not the rerank. Semantic top 15 reserved in hybrid's pool; fused rank blended into the top order (whole-list positional blend cost recall). Hybrid recall@10 0.739, MRR 0.947, right first 66 of 73 — DEC-128, Entry 143
- [ ] Zeitgeist snapshot chunking (see ZEITGEIST-INTEGRATION.md)
- [ ] Config-driven pipeline profiles (`search.profiles` in config.json, `profile` query param)
- [x] Fix vault logging inconsistency: both log the vault name
- [x] Tests write to the real `search_log.db`: isolated via `TEMOA_SEARCH_LOG`; 71 test rows + 10 cron junk rows deleted — Entry 107
- [x] Thin HTTP client vs. in-process CLI: server is a warm cache, CLI falls back — DEC-105; work order in MODERNIZATION.md
- [x] CLI tests for `search` (`tests/test_cli.py`, temp vault) — Entry 108
- [x] One search function for CLI and server: `search_core.run_search()` (MODERNIZATION step 3)
- [x] Server reloads index when files on disk change (step 4): BM25 first (`BM25Index.reload_if_changed()`), embeddings too since 2026-12-04 (DEC-112)
- [x] CLI tries server first, falls back in-process (step 5): ~0.5 s vs ~4.5 s; code fingerprint guards stale servers
- [x] Release v2.2.0 (Phase 0 harvester)

### Tunable Parameters

| Parameter | Location | Current Value | Range |
|-----------|----------|---------------|-------|
| Hybrid weight | `synthesis.py` | 0.5 | 0.0-1.0 (0=BM25, 1=semantic) |
| Tag boost multiplier | `bm25_index.py` | 1x (off, DEC-108) | 1x-10x |
| RRF k parameter | `synthesis.py` | 60 | 1-100 |
| Time decay half-life | `time_scoring.py` | 90 days | 7-365 days |
| Query expansion threshold | `query_expansion.py` | <3 words | 1-5 words |
| Cross-encoder re-rank | `server.py` | enabled | on/off |
| Score threshold | `server.py` | 0.3 | 0.1-0.8 |
| Top-k retrieval | `server.py` | 50 | 10-200 |

### Methodology

1. **Baseline**: Record current performance on standard queries
2. **Isolate**: Change one parameter at a time
3. **Measure**: Compare relevance (top-3 hit rate) and latency
4. **Document**: Record what works and why

---

## Phase 4: Vault-First LLM ⚪

**Status**: Backburner
**Goal**: LLMs check vault before internet

See [archive/backburner/phase-4-llm.md](archive/backburner/phase-4-llm.md) for full plan.

---

**Last Updated**: 2026-12-04
**Current Phase**: Search Quality Experimentation
**Next**: See [CONTEXT.md](CONTEXT.md) for current session state and active tasks (live source of truth)
