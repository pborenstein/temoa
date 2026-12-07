# CLAUDE.md - Development Guide for Temoa

> **Purpose**: Context and guidance for Claude AI across development sessions.

**Last Updated**: 2026-12-07
**Project Status**: Search Quality Experimentation — Pure Search Engine
**Current Version**: 3.0.0
**Current Branch**: `main`

---

## Project Overview

**Temoa** is local semantic search for Obsidian vaults. Agents call `temoa search`; it asks the warm server (launchd, models loaded, under 1 s) and falls back to searching in-process (~4.5 s) when the server is down or running other code. Both paths run `search_core.run_search()` (DEC-105, DEC-106).

**Problem Solved**: Saved links and notes accumulate but never resurface. Temoa makes the vault the first place to check before external search.

**Users**: LLM agents only, mostly Claude Code sessions in the vault running the `temoa-search` skill through the CLI. There is no web UI: Philip searches through Claude, and Claude checks whether the results were actually useful, which the UI can't do. A UI may come back later; for now the job is making Temoa better for the agent. Temoa began as a phone-first search app for a person; that era is archived (see `docs/archive/`).

**Vault**: `~/Obsidian/amoxtli`

---

## Key Principles

1. **uv shop** — always use `uv`. Never pip, poetry, or other tools.
2. **No hardcoded paths** — use `pathlib`, `~` expansion, relative paths. Never `/Users/`, `/home/`.
3. **Agent-first** — the user is an LLM agent. Output must be easy to act on: `--json`, vault-relative paths, descriptions that save a file read. Agents search often, so keep each call fast.
4. **Privacy & local** — no external APIs for search/embeddings. Everything runs locally.
5. **Avoid over-engineering** — no complex state, no premature abstraction.
6. **Plan like waterfall, implement in agile** — detailed upfront planning, iterative small commits.

---

## Architectural Constraints

- **Vault format agnostic**: optimized for Obsidian markdown/frontmatter, must also work with plain text files
- **Index location**: stored in `.temoa/` within vault (configurable); should NOT sync via Obsidian Sync
- **Network**: server listens on `0.0.0.0`, reachable over the local network and Tailscale; single user, no auth; the local CLI is the main client
- **Restart the server after any `.py` change** (`launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`), or every search falls back to the slow local path
- **Configuration over convention**: all paths/locations in `config.json`

---

## Project Structure

```
temoa/
├── CLAUDE.md             # This file
├── docs/                 # Documentation
│   ├── CLI.md            # Commands, options, JSON output, env vars
│   ├── ARCHITECTURE.md   # System architecture & data flow
│   ├── SEARCH-MECHANISMS.md  # Search algorithms & ranking
│   ├── IMPLEMENTATION.md # Progress tracking (source of truth for phase status)
│   ├── chronicles/       # Design discussions & decision log (v2 era; v1 in archive/chronicles-v1/)
│   ├── DECISIONS.md      # Architectural decision records
│   ├── TESTING.md        # Test baseline, known failures
│   └── DEPLOYMENT.md     # Launchd service setup
├── src/temoa/            # Temoa source code
│   ├── cli.py            # Click CLI
│   ├── server_client.py  # CLI side of the warm server; fallback rules
│   ├── fingerprint.py    # Code fingerprint shared by CLI and server
│   ├── server.py         # FastAPI app, endpoints, lifespan
│   ├── search_core.py    # run_search(): the one search path
│   ├── pipeline.py       # Composable post-retrieval pipeline
│   ├── review.py         # Review sheet: grade judged searches in Obsidian
│   ├── server_filters.py # Filter functions (type, tag, property, path, file)
│   ├── synthesis.py      # SynthesisClient: engine, reader, store; retrieval and indexing
│   ├── snippets.py       # Body-start descriptions for notes without one
│   ├── excerpts.py       # Matched passage per result: excerpt, section, line
│   ├── engine/           # Embedding engine, model registry, vault reader, store, chunking
│   ├── bm25_index.py     # BM25 keyword index (SQLite FTS5)
│   ├── reranker.py       # Cross-encoder re-ranking
│   ├── query_expansion.py # TF-IDF query expansion
│   ├── time_scoring.py   # Time-aware scoring
│   ├── search_log.py     # SQLite search log: caller, session, served_by
│   ├── config.py         # Configuration management
│   ├── rate_limiter.py   # Per-IP sliding-window rate limiter
│   └── storage.py        # Storage directory derivation, vault validation
├── tests/                # Test suite
├── launchd/              # macOS service management
├── config.json           # Local config (not committed)
├── config.example.json   # Config template
└── pyproject.toml        # uv dependencies
```

---

## Critical Context: Embedding Engine

**Location**: `src/temoa/engine/` — extracted from the standalone Synthesis project (2026-07), now a regular temoa package
**Role**: Sentence-transformer embeddings, model registry, vault reader, chunking. `SynthesisClient` (synthesis.py) builds the engine, reader and store, and keeps the model in memory.

**Embedding models** (`default_model` in config; an index is searched with the model it was built with):
- `all-mpnet-base-v2` (768d) — amoxtli
- `all-MiniLM-L6-v2` (384d, fast) — 1002, and the fallback when config names no model
- `all-MiniLM-L12-v2` (384d)

**Reranker**: `cross-encoder/ms-marco-MiniLM-L-6-v2`, on CPU (on MPS memory grew per search; Entry 129)

---

## Current State

**Pure search engine, CLI plus warm server.** UI, gleanings, and graph removed in v2.0; gleaning lifecycle lives in pixquitl (`~/projects/nahuatl-PROJECTS/pixquitl`).

See `docs/IMPLEMENTATION.md` and `docs/CONTEXT.md` for current status.

### Test Baseline

Run `uv run pytest`. Current: 393 passed, 0 failed, 0 skipped.

---

## Quick Reference Commands

```bash
# Dev server (auto-reload)
./dev.sh

# Run server
uv run temoa server

# Tests
uv run pytest

# Search
uv run temoa search "query" --limit 10 --hybrid

# Reindex (incremental)
uv run temoa reindex

# Full index rebuild
uv run temoa index --force

# Index stats
uv run temoa stats

# Config
uv run temoa config

# Another folder of notes (a test corpus): indexed and searched in-process
uv run temoa search "query" --vault ~/Obsidian/1002

# launchd service
cd launchd && ./install.sh
launchctl list | grep temoa
launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa   # restart after code changes

# `temoa search` uses the server when it runs the same code (fingerprint),
# otherwise searches in-process and says why on stderr; --local skips the server
```

---

## Documentation Index

| Doc | Purpose |
|-----|---------|
| `docs/CLI.md` | Every command and option, JSON fields, env vars |
| `docs/IMPLEMENTATION.md` | Phase progress, active tasks, what to work on next |
| `docs/ARCHITECTURE.md` | System architecture, data flow, security, performance |
| `docs/SEARCH-MECHANISMS.md` | All search algorithms, ranking, tag boosting, chunking |
| `docs/TESTING.md` | Test baseline, known failures, debugging |
| `docs/chronicles/` | Design discussions & decision history (v2 era; v1 in `docs/archive/chronicles-v1/`) |
| `docs/DECISIONS.md` | Architectural decision records |
| `docs/DEPLOYMENT.md` | Install, config, launchd, cron, troubleshooting |
| `docs/RESEARCH-NOTES.md` | External research, tool comparisons, actionable ideas |

---

**Owner**: pborenstein | **Created**: 2025-11-18 | **Last Updated**: 2026-11-28
