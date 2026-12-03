# Temoa Documentation

Every document in `docs/`, grouped by what a reader is trying to do. The project front page is [../README.md](../README.md).

## Using Temoa

| Document | Covers |
|:---------|:-------|
| [CLI.md](CLI.md) | Commands, every `temoa search` option, JSON output, stderr messages, environment variables |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Install, config keys, launchd service, cron reindex, verification, troubleshooting |

## How it works

| Document | Covers |
|:---------|:-------|
| [ARCHITECTURE.md](ARCHITECTURE.md) | CLI and warm server, `run_search()`, modules, what is cached, code fingerprint, search log schema, HTTP API, storage |
| [SEARCH-MECHANISMS.md](SEARCH-MECHANISMS.md) | Retrieval, hybrid fusion, filters, reranking, time boost, chunking, reading scores |
| [TESTING.md](TESTING.md) | Test baseline, test files, isolation from the real log and server |

## Plans

| Document | Covers |
|:---------|:-------|
| [SEARCH-QUALITY-PLAN.md](SEARCH-QUALITY-PLAN.md) | Recording whether results helped: search identity, judgments, eval |
| [MODERNIZATION.md](MODERNIZATION.md) | Moving from the phone-era web app to CLI plus warm server, in order |
| [MISS-ANALYSIS.md](MISS-ANALYSIS.md) | Why relevant notes miss the top 10; the two defects found and the recommended settings |
| [ARCHITECTURAL-REVIEW-2026-12.md](ARCHITECTURAL-REVIEW-2026-12.md) | Architecture review (v2.3.0): bugs, performance bottlenecks, cleanup, and improvement directions |
| [ZEITGEIST-INTEGRATION.md](ZEITGEIST-INTEGRATION.md) | Design notes: zeitgeist snapshots as search signal |
| [RESEARCH-NOTES.md](RESEARCH-NOTES.md) | External tools and papers, with ideas worth trying |

## Project tracking

| Document | Covers |
|:---------|:-------|
| [CONTEXT.md](CONTEXT.md) | Current focus, open tasks, where the next session starts |
| [IMPLEMENTATION.md](IMPLEMENTATION.md) | Task status by era |
| [DECISIONS.md](DECISIONS.md) | Decision records, DEC-001 onward |
| [chronicles/](chronicles/) | Session entries for the v2 era |

## History

| Document | Covers |
|:---------|:-------|
| [TEMOA-ORIGINS.md](TEMOA-ORIGINS.md) | How Temoa grew from gleanings search to whole-vault search |
| [KNOWLEDGE-ARCHAEOLOGY.md](KNOWLEDGE-ARCHAEOLOGY.md) | The resurfacing idea behind the project |
| [archive/](archive/) | Finished plans, superseded docs, v1 chronicles |

The transcript harvester's how-to is [../scripts/README.md](../scripts/README.md); the launchd files are described in [../launchd/README.md](../launchd/README.md).
