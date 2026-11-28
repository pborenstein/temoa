# Modernization: from web app to CLI

Temoa began as a phone-first search app: a FastAPI server with a web UI, reached over Tailscale. Its users are now LLM agents calling `temoa search` from Claude Code sessions in the vault. The code and docs still describe the first shape. This note lists what it would take to bring them up to the second. Written 2026-11-27, after `--path` was added to the CLI.

## Where things stand

| Area | Built for | Used for now |
|:-----|:----------|:-------------|
| Entry point | `temoa server` + web UI | `temoa search` from agents, `temoa reindex` from cron |
| Filters | Server query params: props, tags, paths, files | CLI flags: `--type`, `--exclude-type`, `--path` |
| Service | launchd plist `dev.pborenstein.temoa`, still running | No real callers since 2026-04-17 |
| Model loading | Once per server process | Once per CLI call, about 4.7 s each |
| Docs | README opens with "search over HTTP, from mobile via Tailscale" | CLAUDE.md says agents are the only users |

## Gaps

### Filtering

| Gap | Effect | Fix |
|:----|:-------|:----|
| `--type` and `--exclude-type` filter after retrieval, from a pool of `limit * 3` | A type with few notes (such as `formulation`) comes back empty, even with `-n 200` | Pre-filter by type before search, the way `--path` does; needs `type` readable from the index metadata, not from each file |
| Props, tags and files filters exist only on the server | Agents can't use them | Done 2026-11-28: `--tag`, `--exclude-tag`, `--prop`, `--exclude-prop`, `--file`, `--exclude-file`, `--exclude-path`. Tag and prop filters still run after retrieval, so they share `--type`'s small-pool problem |
| Pre-filter lives in `server_filters.py` | The CLI imports a module named for the server | Rename to `filters.py` once both use it |

### One search path, not two

`cli.py` and `server.py` each assemble the search: build the pipeline, parse filters, call `synthesis.search()`. They have drifted. `--path` existed on the server for months before the CLI had it. The fix is one function, something like `run_search(query, options) -> results`, that both call, so a filter added once works everywhere.

### Startup cost

Each `temoa search` loads the embedding and cross-encoder models, about 4.7 s. A pickup that runs five searches spends about 25 s loading models. Options:

1. The CLI asks the running server first and falls back to in-process search when no server answers. This keeps the server as a warm cache, not a UI.
2. Drop the server and accept the load time.
3. Lazy-load the cross-encoder only when `--rerank` is in effect.

Option 1 is the only one that removes the cost. It also gives the launchd service a job again. **Decided 2026-11-27 (DEC-105): option 1.**

### The server and web UI

Decided 2026-11-27 (DEC-105): the server is a warm cache for the CLI.

- Remove what is left of the UI; keep `/search`, `/reindex` and `/health`, and document the server as the CLI's backend.
- Stale index: cron reindexes in-process, so a running server keeps old embeddings in memory. The server reloads when the index files on disk change.
- Log each search once, on whichever side ran it. The server returns the log id so the CLI can print it (Phase 1).

### Tests

- No CLI tests. `click.testing.CliRunner` against `test-vault/` would cover `search`, its filters and `--json`.
- `pytest` writes about 10 junk rows per run into the vault's `search_log.db` (open since Entry 106). Point tests at a temporary log path.

### Docs

| File | Change |
|:-----|:-------|
| `README.md` | Lead with the CLI and `--json` for agents; move HTTP API, Tailscale and launchd to a "Server" section, or remove them with the server |
| `CLAUDE.md` | Project Overview still says "FastAPI server → engine"; describe the CLI as the entry point |
| `docs/ARCHITECTURE.md`, `docs/DEPLOYMENT.md` | Match whichever server decision is made |
| `config.example.json` | The `server` block matters only if the server stays |

## Order

Revised 2026-11-27 after DEC-105.

1. Fix test isolation. Done (Entry 107).
2. Add CLI tests for `search` as it is now. They become the parity check between server and in-process results. Done (Entry 108).
3. Extract one search function used by both CLI and server; the server's `/search` accepts every CLI option. Done: `search_core.py`.
4. Server reloads its index when the files on disk change. Done: semantic search already re-reads embeddings each query (~30 ms on amoxtli); only the in-memory BM25 index went stale, and it now reloads when its files change.
5. CLI client: try the server, fall back to in-process. Done: one `/search` request with an `X-Temoa-Fingerprint` header; a server running other code answers 409 and the CLI searches locally. Live: 0.4-0.7 s served vs 4.5 s local.
6. Search-quality Phase 1 (`caller`, `session`, log id) on top of the client; fix CLI-path vs server-name vault logging. Done (Entry 110).
7. Remove UI leftovers; rewrite README, ARCHITECTURE.md, DEPLOYMENT.md. Done (Entry 111): also new `docs/CLI.md`, rewritten SEARCH-MECHANISMS.md, docs index, launchd README.
8. Make `--type` a pre-filter.

These sit alongside the search-quality plan (`SEARCH-QUALITY-PLAN.md`), not in place of it. Step 1 is also that plan's first step.
