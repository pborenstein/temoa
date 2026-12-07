# scripts

One-off tools that are not part of the `temoa` CLI. Run them from the repo root.

## Install

| Script | What it does |
|:-------|:-------------|
| `install-tool.sh` | Installs `temoa` in `~/.local/bin` as an editable uv tool pinned to `uv.lock`, so agents and cron run the same library versions as the server and tests. Rerun after `uv.lock` changes |

## Batch judging

| Script | What it does |
|:-------|:-------------|
| `judge_batch.py prepare` | Picks real, unjudged searches from the log, reruns them in semantic and hybrid mode, and writes excerpt batches of every ungraded top-10 note to `<index dir>/judge-batch/` |
| `judge_batch.py record` | Stores Claude's `verdicts.txt` (`<id> R|N <reason>`) as judge `claude`; reasons go to `<index dir>/claude-judgments.jsonl` |
| `pool_indexes.py run OUT.json` | Replays every judged search on the index `TEMOA_CONFIG_PATH` names (semantic and hybrid, top 10); set `TEMOA_SEARCH_LOG` to the live log |
| `pool_indexes.py batch A.json B.json ...` | Writes the notes nobody graded for a search, from all runs, as a `judge_batch.py record` batch, without saying which index returned them (DEC-121, DEC-122) |

The procedure is the `judge-batch` skill in the tlatecpana plugin: `/tlatecpana:judge-batch` in any session, vault or repo. It runs this script with `uv run --project`.

## Search-quality harvest (Phase 0)

Phase 0 of `docs/SEARCH-QUALITY-PLAN.md`: mine Claude Code transcripts for `temoa search` calls and what the agent did next, as candidate judgments for review.

| Script | What it does |
|:-------|:-------------|
| `harvest_transcripts.py` | Walks `~/.claude/projects/**/*.jsonl` (read-only), writes one JSONL row per search |
| `show_candidates.py` | Prints the rows, one block per search |
| `import_harvest.py` | Imports `used`/`missed` suggestions as judgments under judge `harvest` |

### Regenerate candidates

Transcripts no longer expire (`cleanupPeriodDays: 36500`), so the file can be rebuilt any time:

```bash
uv run python scripts/harvest_transcripts.py -o ~/Obsidian/amoxtli/.temoa/candidates.jsonl
```

Options: `--window N` (tool calls inspected after each search, default 5), `--vault PATH`, `--projects-dir PATH`. Without `-o` it writes to stdout. A summary line goes to stderr.

The output lives in `.temoa/` beside `search_log.db`: it lists vault paths, so it stays out of git and Obsidian Sync.

### Look at them

```bash
uv run python scripts/show_candidates.py              # every search
uv run python scripts/show_candidates.py Josiah 1095  # queries starting with these
uv run python scripts/show_candidates.py --all        # include grep_only
uv run python scripts/show_candidates.py -f other.jsonl
```

Each line: `suggested  rank  o= c= g=  path`, where `o` = opened by a later tool call, `c` = cited in the agent's reply, `g` = surfaced by grep/find.

| Suggested | Meaning |
|:----------|:--------|
| `used` | Returned by Temoa, then opened or cited |
| `missed` | Not returned, but cited, or surfaced by grep and then opened |
| `unopened` | Returned, never opened or cited (the description may have sufficed) |
| `context` | Not returned, opened without grep finding it (likely task background) |
| `grep_only` | Not returned, surfaced by grep, never opened (hidden by default) |

Header tags: `full` means Temoa's output was parsed as printed. `loose` means the agent piped it through grep or python first, so paths are whatever survived the filter and ranks may not be Temoa's.

### Import as judgments

```bash
uv run python scripts/import_harvest.py --exclude-session <id-prefix> [--dry-run]
```

Turns `used` and `missed` suggestions into rows in the search log's `judgments` table, under judge `harvest`, so `temoa eval` can count them apart from agent and human judgments. Each candidate is matched to its search log row by exact query and a timestamp within 120 s (or its `log_id`). `unopened` suggestions are not imported: nothing is known about them. Used paths must be among the logged results; a `missed` path the log shows was returned becomes `used`. Rerunning replaces earlier `harvest` verdicts. Exclude sessions that were testing Temoa rather than using it.

First import, 2026-11-28: 23 searches, 25 used and 72 missed paths.

Review rejections live in `~/Obsidian/amoxtli/.temoa/harvest-rejected.jsonl` (in the index dir, out of git, since it names vault paths), one `{"search_id", "path", "reason"}` per line. The import never imports a rejected pair and deletes any already in the log. First review, 2026-11-28: 23 rejected (see `docs/MISS-ANALYSIS.md`, Judgment noise).

Which session prefixes the first import excluded wasn't recorded. A rerun without them imports this repo's own test searches, such as search 630; check `--dry-run` output first.

### Limits

- Paths are matched against the vault as it is now; notes renamed since a search are not found.
- Searches in a shell loop (`temoa search "$q"`) can't be paired with their queries and come out as error rows.
- Every row has `reviewed: false`. These are candidates, not judgments.

## Experiments

| Folder | What it measured |
|:-------|:-----------------|
| `experiments/fts5/` | rank_bm25 against a SQLite FTS5 prototype with the same text and tokens: build, size, load, memory, latency, agreement, judged-search recall (DEC-124). `results.json` is the 2026-12-07 run. Runs only at bfc13aa, before the switch |
| `experiments/metadata/` | Memory and load time of the vector index's metadata, against sharing frontmatter in memory, a per-note file and SQLite (DEC-125). `results.json` is the 2026-12-07 run |
