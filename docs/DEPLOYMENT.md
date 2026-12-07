# Deployment

Setting Temoa up on a Mac so agents can search a vault: install the CLI, write the config, build the index, run the server under launchd, and keep the index current with cron.

## Requirements

| Component | Version |
|:----------|:--------|
| macOS | launchd runs the server; any Unix runs the CLI alone |
| Python | 3.11 or later |
| uv | Any recent release |

The first run downloads the embedding model and the cross-encoder from Hugging Face (about 80 MB for the default model, 420 MB for `all-mpnet-base-v2`). After that, nothing leaves the machine.

## Install

```bash
git clone https://github.com/pborenstein/temoa ~/projects/nahuatl-PROJECTS/temoa
cd ~/projects/nahuatl-PROJECTS/temoa
uv sync
scripts/install-tool.sh
```

`uv sync` builds `.venv/`, which the launchd server runs from. `scripts/install-tool.sh` puts `temoa` on the PATH (in `~/.local/bin`) for agents and cron, as an editable uv tool pinned to `uv.lock`. A plain `uv tool install --editable .` resolves dependencies fresh and can install newer torch and transformers than the server and tests use; rerun the script after `uv.lock` changes. Both run the code in the checkout, so a `git pull` or a branch switch changes what they run; restart the server afterwards (see [After a code change](#after-a-code-change)).

## Configure

Temoa reads the first config it finds: `$TEMOA_CONFIG_PATH`, `~/.config/temoa/config.json`, `~/.temoa.json`, `./config.json`.

```json
{
  "vault_path": "~/Obsidian/amoxtli",
  "index_path": null,
  "default_model": "all-mpnet-base-v2",
  "server": {"host": "0.0.0.0", "port": 8080},
  "search": {"default_limit": 10, "hybrid_enabled": true, "rerank_text": "content"},
  "index": {"enable_chunking": true, "chunk_strategy": "headings"}
}
```

### Required keys

| Key | Meaning |
|:----|:--------|
| `vault_path` | The vault the server and CLI search (one per config, DEC-114) |
| `default_model` | The vault's embedding model |
| `server.host` | Address the server listens on; the CLI connects here (`0.0.0.0` is reached at `127.0.0.1`) |
| `server.port` | Port, for both the server and the CLI |
| `search.default_limit` | Results per search when `limit` isn't given to the HTTP API |

### Optional keys

| Key | Default | Meaning |
|:----|:--------|:--------|
| `index_path` | `<vault>/.temoa` | Where the vault's index and search log live |
| `search.hybrid_enabled` | `true` | Hybrid is the default mode; `false` makes semantic the default |
| `search.rerank_text` | `title` | What the cross-encoder reads: `title`, or `content` (title, description, start of the note) |
| `search.rerank_text_chars` | 1000 | Characters of note text for `rerank_text: content` |
| `search.rerank_model` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Cross-encoder for reranking (Hugging Face name); compare candidates with `temoa eval --rerank-model` first |
| `index.enable_chunking` | `false` | Chunk long notes in `temoa index`, `temoa reindex` and `POST /reindex`; flags override |
| `index.chunk_strategy` | `window` | `headings` cuts long notes at headings and labels later chunks with title and heading (DEC-121); changing it needs a full `temoa index` |
| `index.exclude` | `[]` | Vault-relative globs left out of the index, on top of dot folders, `Utilities/` and `node_modules/`. `*` stays within a folder, `**` spans folders: `["log/**", "clauding/*.md"]`. `temoa reindex` drops newly excluded notes (DEC-123) |
| `search.hybrid_semantic_floor` | 15 | Semantic retrieval's top notes that always stay in hybrid's candidate pool; 0 lets fused rank alone decide |
| `search.rank_blend` | 0.25 | Weight of fused rank when ordering hybrid's top results after reranking; 0 keeps the cross-encoder order |
| `search.candidate_pool` | 0 | Minimum candidates retrieved for filtering and reranking; the pool is the larger of this and 3 × `--limit` |
| `search.time_decay` | `{enabled: true, half_life_days: 90, max_boost: 0.2}` | Recency boost |
| `rate_limits.search_per_hour` | 1000 | Per client address |
| `rate_limits.reindex_per_hour` | 5 | Per client address, for `POST /reindex` |
| `search.max_limit`, `search.timeout` | none | Shown by `temoa config`; nothing enforces them |

The server listens on `0.0.0.0` so other machines on the local network and on Tailscale can reach it, for example `curl http://<tailscale-name>:8080/search?q=...`. It has no authentication, so it relies on the network to keep strangers out. The launchd template passes `--host 0.0.0.0` on its own command line, which overrides `server.host` in the config.

## Build the index

```bash
temoa index
```

This reads every note, embeds it, and writes the index to `.temoa/` in the vault. With `index.enable_chunking` on, long notes are embedded in full as chunks; for amoxtli (8,100 notes, `all-mpnet-base-v2`) that takes about 36 minutes and makes about 32,000 entries. See [ARCHITECTURE.md](ARCHITECTURE.md#chunking).

## Run the server

```bash
cd launchd && ./install.sh
```

`install.sh` writes `~/Library/LaunchAgents/dev.pborenstein.temoa.plist` from the template and loads it. The service runs `.venv/bin/temoa server` from the checkout, starts at login, and restarts if it exits.

| Task | Command |
|:-----|:--------|
| Check status | `launchctl list \| grep temoa` (a PID in the first column means running) |
| Restart | `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa` |
| Stop until next login | `launchctl bootout gui/$(id -u)/dev.pborenstein.temoa` |
| Remove | `cd launchd && ./uninstall.sh` |
| Follow the logs | `./view-logs.sh` (stdout and stderr: `~/Library/Logs/temoa.log`, `temoa.error.log`) |
| Develop with auto-reload | `./dev.sh` stops the service and runs the server with `--reload`; `./dev.sh start` brings the service back |

The server is ready about 6 s after it starts.

## After a code change

Restart the server after anything that changes a `.py` file in `src/temoa/`: a pull, a branch switch, an edit.

```bash
launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa
```

Until then the server's code fingerprint differs from the CLI's, and every search falls back to the CLI process with `temoa: searching locally (server is running different code; restart it)` on stderr. Results are correct, only slower.

A reindex does not need a restart: the server picks up new index files on its next search.

## Keep the index current

cahuitl's cron job runs `temoa reindex --log-format` every hour at :45 (`cron-temoa-reindex.sh`). `reindex` embeds new and modified notes, chunking long ones when `index.enable_chunking` is on, and drops every entry of deleted ones. A typical run takes seconds; catching up a day of changes took 23 s.

```
45 */1 * * * ~/projects/nahuatl-PROJECTS/cahuitl/cron-temoa-reindex.sh
```

## Verify

| Check | Command | Expected |
|:------|:--------|:---------|
| Server answers | `curl -s localhost:8080/health` | `"status": "healthy"` and a `code_fingerprint` |
| Searches go through the server | `temoa search "test" --json \| jq .served_by` | `"server"`, and nothing on stderr |
| Search is logged | `temoa log -n 1` | The search, ending in `cli/server` |

## Troubleshooting

| Symptom | Cause | Fix |
|:--------|:------|:--------|
| `searching locally (server not running)` | Service stopped or crashed | `launchctl list \| grep temoa`; read `~/Library/Logs/temoa.error.log`; restart |
| `searching locally (server is running different code; restart it)` | Code changed since the server started | Restart the server |
| `searching locally (server returned 429 ...)` | Rate limit reached | Raise `rate_limits.search_per_hour` |
| New notes missing from results | Not reindexed yet | `temoa reindex` |
| No results with `--type`, `--tag` or `--prop` | Matching notes score below `min_score` (0.3) | `--min-score 0` |
| `Address already in use` in the error log | Another process holds the port, often `./dev.sh` | `lsof -i :8080`, stop it, restart the service |
| Index refuses to build: storage mismatch | `index_path` points at another vault's index | Fix `index_path`; `--force` overwrites |
