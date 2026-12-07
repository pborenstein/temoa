# Architecture

Temoa has two front ends over one search path. The CLI is what agents call. The server is a warm cache for it: a long-running process that keeps the models loaded, so a search takes under a second instead of 4.5 s. Both build every search through the same function, `run_search()`, so their results match (DEC-105).

## Search flow

```
temoa search "query"
    │
    │  one HTTP request, X-Temoa-Fingerprint header
    ▼
server /search ──── 409, refused, timeout, error ────┐
    │ fingerprint matches                             │
    ▼                                                 ▼
run_search()  (server process,                 run_search()  (CLI process,
models already loaded)                          loads models, ~4.5 s)
    │                                                 │
    └──────────── logs the search, returns ───────────┘
                  results + log_id
```

`run_search()` (`search_core.py`) does the same work in either process:

1. Expands short queries, if asked.
2. Narrows the file set with `--path` and `--file`.
3. Retrieves the candidate pool, `limit × 3` notes (or `search.candidate_pool` if set higher): semantic, hybrid, or BM25.
4. Runs the post-retrieval pipeline (below), except in BM25 mode.

The side that ran the search writes one row to the search log and returns its id.

## Modules

### Front ends

| Module | Role |
|:-------|:-----|
| `cli.py` | Click commands; option parsing and output for `temoa search` |
| `server_client.py` | CLI side of the server: builds the request, decides when to fall back |
| `fingerprint.py` | Hash of the package source, computed once per process |
| `server.py` | FastAPI app, lifespan (loads models and the cache), endpoints |

### Search

| Module | Role |
|:-------|:-----|
| `search_core.py` | `SearchOptions`, `run_search()`, `SearchOutcome` |
| `pipeline.py` | Post-retrieval stages over a mutable `SearchContext` |
| `server_filters.py` | Type, tag, property, path and file filters; the pre-retrieval file filter |
| `synthesis.py` | `SynthesisClient`: owns one vault's embedding engine, reader, store and BM25 index; semantic, BM25 and hybrid retrieval; full and incremental indexing |
| `snippets.py` | Descriptions for notes without a frontmatter one: the start of the body |
| `excerpts.py` | The passage of each returned note that matched: excerpt, heading path, line |
| `bm25_index.py` | BM25 keyword index on SQLite FTS5 (`keyword_index.db`), read from disk per search (DEC-124); reciprocal rank fusion |
| `reranker.py` | Cross-encoder (`ms-marco-MiniLM-L-6-v2`) |
| `query_expansion.py` | TF-IDF expansion for queries under three words |
| `time_scoring.py` | Exponential recency boost |

### Index and storage

| Module | Role |
|:-------|:-----|
| `engine/` | Building blocks `SynthesisClient` uses: embedding engine and model registry, vault reader, chunking, vector store |
| `storage.py` | Where a vault's index lives; refuses to overwrite another vault's index |
| `search_log.py` | SQLite search log and judgments, schema migration, `search_log_path()` |
| `evaluation.py` | `temoa eval` metrics: recall@10, reciprocal rank, flood |

### Support

| Module | Role |
|:-------|:-----|
| `config.py` | Config discovery and accessors |
| `rate_limiter.py` | Per-IP sliding-window limits on `/search` and `/reindex` |
| `exceptions.py` | `TemoaError` and subclasses |

## Post-retrieval pipeline

Each stage has an `applies()` gate; stages that don't apply are skipped.

| Stage | Applies when | Does |
|:------|:-------------|:-----|
| `ScoreFilterStage` | Semantic mode | Drops results below `min_score` |
| `StatusFilterStage` | Always | Drops notes with `status: inactive` or `hidden`; after the pre-filter (DEC-119) it removes nothing |
| `QueryFilterStage` | Any type, tag, property, path or file filter is set | Applies the filters |
| `RerankStage` | `rerank` | Reorders with the cross-encoder |
| `TimeBoostStage` | `time_boost` | Raises recent notes |
| `LimitStage` | Always | Truncates to `limit` |

Because retrieval returns a fixed-size candidate pool, filters in `QueryFilterStage` can leave fewer than `limit` results. `--path` and `--file` avoid this by narrowing the file set before retrieval.

## What the server keeps in memory

| Held in memory | Loaded | Refreshed |
|:---------------|:-------|:----------|
| Embedding model | At startup, per cached vault | Never; restart to change models |
| Cross-encoder | At startup | Never |
| Embeddings and metadata | On the first search | When `embeddings.npy`, `metadata.json` or `index.json` changes (checked by three `stat` calls per search) |

A reindex by any process, including cron's `temoa reindex`, reaches the running server on its next search. The keyword index is not held in memory: each search queries `keyword_index.db`, so an incremental update is seen at once, and after a full build (a new file renamed into place) each server thread reopens its connection. A changed embedding index is swapped in only when its files load and agree, so a search during a reindex uses the old index. Saves write each file under a temporary name and rename it into place.

The server needs a restart only after a code change. Until then the fingerprint differs, and the CLI searches locally.

### Concurrency

Requests run on worker threads, not on the event loop. Every handler is plain `def`. The search log uses stdlib `sqlite3` with a connection per call, WAL, and a 5 s busy timeout, so threads and the CLI write it side by side. Searches run side by side, and `/health` answers while a search or `/reindex` runs.

| Shared state | Lock | Held while |
|:-------------|:-----|:-----------|
| `EmbeddingStore._index` | one per store | checking stamps, reloading, clearing on save; a search keeps the arrays it got |
| `BM25Index` | one per index | loading, swapping scores and documents together; a search takes one consistent pair |
| Lazy embedding model | one per engine | the first load |
| `RateLimiter` | one | each check |
| Server `/reindex` | `SynthesisClient.reindex_lock` | the reindex; a second one gets 409 |

The server builds its one `SynthesisClient` at startup (DEC-114). `/reindex` keeps it: the store and BM25 pick up the new files on their next search, so the model is not reloaded.

## Code fingerprint

`code_fingerprint()` hashes every `.py` file in the package, once per process. The server computes it at startup, so it describes the code the server loaded, not what is on disk later.

| Server response | CLI does |
|:----------------|:---------|
| 200 with `served_by: server` | Prints the server's results |
| 409 (fingerprint differs) | Searches locally; the server neither searched nor logged |
| 200 without `served_by` | Searches locally; the server predates the check |
| Any other status, refused, timeout | Searches locally |

DEC-106 records the alternatives considered.

## Search log

One SQLite table, `searches`, in `<index dir>/search_log.db`. `TEMOA_SEARCH_LOG` overrides the path; the test suite sets it.

| Column | Contents |
|:-------|:---------|
| `id` | Search id, printed by the CLI and returned as `log_id` |
| `timestamp` | UTC, ISO 8601 |
| `query`, `vault`, `mode`, `limit`, `rerank`, `expand_query` | The request; `vault` is the vault name |
| `retrieval_ms`, `total_ms` | Timing |
| `result_count`, `top_score`, `score_p50`, `results` | Outcome; `results` is JSON of path and score per result |
| `pipeline_stages`, `error` | Stage debug data, error text |
| `caller` | Who asked: `cli`, `http`, or `TEMOA_CALLER` |
| `session` | Agent session id; matches the Claude Code transcript name |
| `served_by` | `server` or `local` |

A second table, `judgments`, records what each search was worth (`temoa judge`):

| Column | Contents |
|:-------|:---------|
| `search_id` | The search judged |
| `path` | Vault-relative path |
| `verdict` | `used`, `irrelevant` or `missed` |
| `found_by` | `temoa` for used paths; `grep`, `web`, `memory` or `other` for missed ones |
| `judge` | `agent` or `philip`; one verdict per search, path and judge |
| `session`, `timestamp` | Who judged, and when |

`SearchLog.init()` creates `judgments` and adds columns missing from an older `searches` table, so existing logs keep their rows.

## HTTP endpoints

| Endpoint | Method | Returns |
|:---------|:-------|:--------|
| `/search` | GET | Search results; same fields as `temoa search --json` |
| `/health` | GET | Status, vault, model, file count, `code_fingerprint` |
| `/reindex` | POST | Rebuilds the index in the server process; full by default, `?force=false` for incremental; 409 if one is already running |
| `/stats` | GET | Index statistics |
| `/models` | GET | Available embedding models |
| `/config` | GET | Loaded configuration |

`/search` takes the same options as the CLI as query parameters: `q`, `limit` (1-1000), `min_score`, `hybrid`, `bm25_only`, `rerank`, `expand_query`, `time_boost`, `caller`, `session`, and the filter lists as JSON arrays (`include_types`, `exclude_types`, `include_tags`, `exclude_tags`, `include_paths`, `exclude_paths`, `include_files`, `exclude_files`, and `include_props`/`exclude_props` as `[{"prop": "author", "value": "..."}]`). `harness=true` adds a per-result score breakdown; `pipeline_debug=true` adds per-stage counts and timing.

## Storage layout

```
<vault>/.temoa/
├── keyword_index.db                       BM25 keyword index (SQLite FTS5)
├── search_log.db                          search log
├── embeddings.npy, metadata.json,         index for the default model
│   index.json                             (all-MiniLM-L6-v2)
└── <model-name>/                          index for any other model
    └── embeddings.npy, metadata.json, index.json
```

`index_path` in the config moves `.temoa/` elsewhere. Keep it out of Obsidian Sync: the files are large and rebuilt by `temoa index`.

## Models

| Model | Dimensions |
|:------|:-----------|
| `all-MiniLM-L6-v2` | 384 |
| `all-MiniLM-L12-v2` | 384 |
| `all-mpnet-base-v2` | 768 |
| `multi-qa-mpnet-base-cos-v1` | 768 |
| `paraphrase-albert-small-v2` | 768 |

`default_model` in the config applies to every vault; a vault entry's `model` overrides it. amoxtli uses `all-mpnet-base-v2`. Changing a vault's model needs `temoa index`.

## Chunking

With `--enable-chunking`, files of 4,000 characters or more are split into chunks of about 2,000 characters: at headings with `index.chunk_strategy: headings` (DEC-121), otherwise in windows overlapping by 400. Without it, text past the model's 512-token window (about 2,500 characters) is not embedded. At search time only the best-scoring chunk of each file is kept.

## Security

The server has no authentication. It trusts every client that can reach its port.

- The server listens on `0.0.0.0`, so machines on the local network and on Tailscale can reach it. The network is the access control.
- Rate limits: 1,000 searches and 5 reindexes per hour per client address (`rate_limits` in the config).
- Time scoring resolves each result's path and skips any that falls outside the vault root.

## Performance

Measured on amoxtli (8,987 notes, `all-mpnet-base-v2`), 2026-11-28:

| Operation | Time |
|:----------|:-----|
| Search through the server, semantic, content reranking | about 0.7 s |
| Search through the server, hybrid | about 1.5 s |
| First hybrid search after a server start (loads BM25) | about 1.2 s |
| Search in the CLI process (`--local`) | about 4.5 s |
| Server start until `/health` answers | about 6 s |

The server's resident memory with one vault loaded is about 470 MB.
