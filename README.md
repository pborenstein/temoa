# Temoa

> [Temoa](https://nahuatl.wired-humanities.org/content/temoa) (Nahuatl): to search for, to seek

Local semantic search for an Obsidian vault, built for LLM agents. An agent runs `temoa search "what I'm looking for" --json` and gets ranked notes with paths and descriptions, usually enough to decide what to read without opening files. Everything runs on the machine: no external APIs, no cloud.

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![uv](https://img.shields.io/badge/package%20manager-uv-orange.svg)](https://github.com/astral-sh/uv)

Temoa exists because saved links and notes pile up and never resurface. It makes the vault the first place an agent checks, before the web.

## How a search runs

```
agent ──► temoa search ──► warm server (models loaded) ──► results + search id
                │                  │
                │   not running, or running older code
                ▼                  │
          searches in its own process (slower, same results)
```

A server under launchd keeps the embedding model and the cross-encoder in memory, so a search takes under a second. When the server is down or running different code, the CLI searches by itself in about 4.5 s and says so on stderr. Every search is logged with an id, the agent's session, and which side answered.

## Install

```bash
git clone https://github.com/pborenstein/temoa
cd temoa
uv sync
scripts/install-tool.sh   # temoa on the PATH, pinned to uv.lock
```

Then write `~/.config/temoa/config.json`:

```json
{
  "vault_path": "~/Obsidian/myvault",
  "default_model": "all-MiniLM-L6-v2",
  "server": {"host": "0.0.0.0", "port": 8080},
  "search": {"default_limit": 10}
}
```

## First run

| Step | Command |
|:-----|:--------|
| Build the index | `temoa index` |
| Start the server under launchd | `cd launchd && ./install.sh` |
| Search | `temoa search "semantic search" --json` |
| Keep the index current (cron) | `temoa reindex` |

The first `temoa index` downloads the model and takes a few minutes on a vault of several thousand notes. [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) covers configuration, the service, cron and troubleshooting.

## Searching

| Task | Command |
|:-----|:--------|
| Find notes by meaning | `temoa search "notes about learning for its own sake"` |
| Names and exact terms | `temoa search "Karpathy LLM wiki" --hybrid` |
| One folder | `temoa search "prayer" --path L/Formulations/` |
| Leave out daily notes | `temoa search "workout" --exclude-type daily` |
| By tag or property | `temoa search "bread" --tag recipes`, `--prop author="[[Ed Conway]]"` |
| Keywords only | `temoa search "compost" --bm25-only` |
| Machine-readable output | `temoa search "topic" --json` |
| Record what helped | `temoa judge 642 --used "L/about learning.md"` |
| This session's searches | `temoa log --session "$CLAUDE_CODE_SESSION_ID"` |

Every option, the JSON fields, the stderr messages and the environment variables are in [docs/CLI.md](docs/CLI.md).

## Search methods

| Method | What it adds |
|:-------|:-------------|
| Semantic | Sentence-transformer embeddings match meaning, not words |
| Hybrid | BM25 keyword results fused with semantic by reciprocal rank |
| Reranking | A cross-encoder reorders the candidates (on by default) |
| Time boost | Recent notes rise slightly (90-day half-life) |
| Query expansion | TF-IDF terms added to queries under three words (opt-in) |
| Filters | Path and file name before retrieval; type, tag, property after |
| Chunking | Long notes embedded in overlapping pieces (opt-in at index time) |

[docs/SEARCH-MECHANISMS.md](docs/SEARCH-MECHANISMS.md) explains each one.

## Documentation

| Document | Covers |
|:---------|:-------|
| [docs/CLI.md](docs/CLI.md) | Commands, options, JSON output, environment variables |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Install, config, launchd, cron, troubleshooting |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Search flow, modules, caching, the search log, HTTP API |
| [docs/SEARCH-MECHANISMS.md](docs/SEARCH-MECHANISMS.md) | Retrieval, ranking and filtering in detail |
| [docs/SEARCH-QUALITY-PLAN.md](docs/SEARCH-QUALITY-PLAN.md) | Measuring whether results help: judgments and eval |
| [docs/README.md](docs/README.md) | Index of everything in `docs/`, including history |

## License

MIT
