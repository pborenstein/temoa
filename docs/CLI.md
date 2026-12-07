# CLI Reference

`temoa` is the interface agents use. `temoa search` answers through the warm server when it can and searches in its own process when it can't; the results are the same either way. The other commands build and inspect the index and the search log.

## Commands

| Command | What it does |
|:--------|:-------------|
| `temoa search QUERY` | Search the vault by meaning |
| `temoa judge ID` | Record which results of a search helped |
| `temoa review sheet` / `record` | Grade judged searches in Obsidian, as judge `philip` |
| `temoa eval` | Replay judged searches and score the ranking |
| `temoa log` | Show logged searches, or aggregate stats with `--stats` |
| `temoa reindex` | Index new and modified files, drop deleted ones |
| `temoa index` | Rebuild the whole index (first run, model change) |
| `temoa server` | Run the warm server (normally launchd runs it) |
| `temoa stats` | Show index statistics |
| `temoa config` | Show the loaded configuration |

Every command works on the vault in the config (`vault_path`). Every command that reads a vault, except `temoa review`, also takes `--vault FOLDER` to work on another folder of notes, such as a test corpus. That folder keeps its index in `<folder>/.temoa/`, uses the model its index was built with (`default_model` when it has none yet), and is searched in-process: the server serves only the configured vault (DEC-114).

## temoa search

```bash
temoa search "query" [OPTIONS]
```

### Results and ranking

| Option | Default | Effect |
|:-------|:--------|:-------|
| `-n`, `--limit N` | 10 | Return at most N results |
| `-s`, `--min-score F` | 0.3, or 0 with a filter | Drop semantic results below similarity F. Ignored in hybrid and BM25 modes |
| `--rerank` / `--no-rerank` | rerank | Reorder with the cross-encoder |
| `--time-boost` / `--no-time-boost` | boost | Nudge recent notes up: at most +0.2 on the cross-encoder score, or +20% without reranking; halves every 90 days |
| `--expand` / `--no-expand` | no expand | Add TF-IDF terms to queries under three words |

### Search mode

| Option | Effect |
|:-------|:-------|
| (none) or `--hybrid` | Hybrid: semantic and BM25 keyword results merged by reciprocal rank fusion. The default (DEC-117); set `search.hybrid_enabled: false` to change it |
| `--semantic` | Semantic results only |
| `--bm25-only` | Keyword search only. Applies the query filters and the status filter, and skips `min_score`, reranking and time boost |

### Filters

Every option below runs before retrieval, on the index metadata, so only notes that pass are searched and a rare type or tag still fills the page (DEC-116). A filtered search skips the default `min_score` cutoff, so a narrow filter returns its notes ranked even when they all score low (DEC-118); an explicit `--min-score` still applies.

| Option | Runs | Keeps or drops |
|:-------|:-----|:---------------|
| `-p`, `--path TEXT` | Before | Keeps notes whose vault-relative path contains TEXT |
| `--file TEXT` | Before | Keeps notes whose name contains TEXT |
| `--exclude-path TEXT` | Before | Drops notes whose vault-relative path contains TEXT |
| `--exclude-file TEXT` | Before | Drops notes whose file name contains TEXT |
| `-t`, `--type T1,T2` | Before | Keeps notes whose frontmatter `type` is one of these |
| `-x`, `--exclude-type T1,T2` | Before | Drops notes with any of these types |
| `--tag TAG` | Before | Keeps notes with any of these frontmatter tags |
| `--exclude-tag TAG` | Before | Drops notes with any of these tags |
| `--prop KEY=VALUE` | Before | Keeps notes whose frontmatter KEY equals VALUE |
| `--exclude-prop KEY=VALUE` | Before | Drops notes whose KEY equals VALUE |

Path, file, tag and prop options repeat; `--type`, `--exclude-type`, `--tag` and `--exclude-tag` also accept comma-separated lists. Repeated include options keep a result that matches any of them. Tag matching ignores case and a leading `#`. Property matching ignores case, and a list property such as `author` matches if any item equals VALUE.

Daily notes are included unless excluded with `--exclude-type daily` or `--exclude-path Daily/`.

### Output and routing

| Option | Effect |
|:-------|:-------|
| `--json` | Print the results as compact JSON for agents (see below) |
| `--full` | With `--json`: every field the server returns, including full frontmatter and each score |
| `--local` | Search in this process; do not contact the server |
| `--session ID` | Session id to record in the search log |
| `--vault FOLDER` | Search another folder of notes, in-process |

Text output starts with a header line that names the query, the mode and the search id, and a line with the `temoa judge` command for this search, then lists each result's title, vault-relative path, score, description, the matched passage (`Match (section, line N): ...`) and tags. The judge line is there because agents run `temoa search` directly, without the skill that asks for judgments:

```
Search results for: torah lishmah (semantic) [search 635]
Once you know what helped, record it: temoa judge 635 --used PATH --irrelevant PATH --missed PATH

1. Torah lishmah — or cover?
   L/Formulations/Torah lishmah — or cover.md
   Similarity: 0.788
   Philip named it first: torah lishmah. Learning for its own sake, not for any product.
```

### JSON output

`--json` prints what an agent acts on. Each result says where the note is, what it is, and which passage matched:

```json
{
  "query": "what did Karpathy say about LLM wikis",
  "total": 10,
  "search_mode": "hybrid",
  "served_by": "server",
  "log_id": 1254,
  "judge": "temoa judge 1254 --used PATH --irrelevant PATH --missed PATH",
  "results": [
    {
      "path": "Reference/Why Your Second Brain is Dead Weight.md",
      "title": "Why Your Second Brain is Dead Weight",
      "type": "article",
      "description": "Argues Karpathy's llm-wiki pattern and PKM tools broadly get the ratio wrong...",
      "excerpt": "On April 2, 2026, Andrej Karpathy published a GitHub gist called llm-wiki...",
      "section": "Your Notes Aren't the Bottleneck",
      "line": 16,
      "created": "2026-04-21",
      "score": 2.794
    }
  ]
}
```

| Field | Contents |
|:------|:---------|
| `query` | The query as given |
| `expanded_query` | The expanded query, present only when `--expand` changed it |
| `total` | Number of results returned |
| `search_mode` | `semantic`, `hybrid`, `bm25`, or `semantic (hybrid fallback)` |
| `served_by` | `server` or `local` |
| `log_id` | Row id in the search log; `temoa judge` takes it |
| `judge` | The `temoa judge` command for this search, with PATH placeholders |

Each result carries these fields; a field with no value is left out:

| Field | Contents |
|:------|:---------|
| `path` | Path from the vault root; use it to read the note |
| `title` | Frontmatter `title`, or the file name |
| `type` | Frontmatter `type` |
| `description` | Frontmatter `description`; without one, the start of the note (about 150 characters) |
| `excerpt` | The passage that matched, up to 300 characters: the paragraph of the matched chunk (or, for a short note or a keyword hit, of the whole note) holding the most query words. Left out when it repeats the description |
| `section` | Headings above the excerpt, joined with ` > ` |
| `line` | Line in the file where the excerpt's paragraph starts; `Read` with this offset to see the context |
| `tags` | Frontmatter tags |
| `created` | Frontmatter `created` (date only) |
| `score` | The score that set the order: in hybrid with reranking the blend of cross-encoder and fused rank (0 to 1), else cross-encoder plus recency, fused rank, similarity, or BM25. Compare within one search only |

The description says what a note is about; the excerpt shows what it says about the query. Together they usually answer whether a note is relevant, and often the question itself, without reading the file.

`--json --full` prints the whole response instead, with `relative_path` for `path`, the full `frontmatter`, `similarity_score`, `bm25_score`, `rrf_score`, `cross_encoder_score` (and the raw `original_cross_encoder_score`), `blend_score`, `time_boost`, `obsidian_uri`, chunk fields, and at the top level `model`, `vault`, `min_score` and `filtered_count`. The HTTP API returns this full form.

### Server or local

`temoa search` sends one request to the server named in the config (`server.host`, `server.port`; a host of `0.0.0.0` is reached at `127.0.0.1`). It searches locally when the server can't be used and prints one line to stderr saying why:

| Stderr message | Cause |
|:---------------|:------|
| `temoa: searching locally (server not running)` | Nothing listening on the port |
| `temoa: searching locally (server is running different code; restart it)` | The server started before the last code change |
| `temoa: searching locally (server timed out)` | No response within 60 s |
| `temoa: searching locally (server returned N: ...)` | Any other error, such as an unknown vault (404) or rate limiting (429) |

A served search takes about 0.7 s with content reranking (about 1.5 s hybrid); a local one about 4.5 s, most of it loading models. The server and the CLI compare a fingerprint of the package source on every request, so a server running older code is never used.

### Environment variables

| Variable | Effect |
|:---------|:-------|
| `TEMOA_CONFIG_PATH` | Config file to load, ahead of the standard locations |
| `TEMOA_NO_SERVER` | Any value except empty or `0` acts like `--local` |
| `TEMOA_SESSION` | Session id for the search log, when `--session` is not given |
| `CLAUDE_CODE_SESSION_ID` | Session id used when neither of the above is set. Claude Code sets it to the session's transcript id |
| `TEMOA_CALLER` | Caller recorded in the search log (default `cli`), for scripts such as resonance |
| `TEMOA_SEARCH_LOG` | Search log file to use instead of the vault's `.temoa/search_log.db` |

## temoa judge

```bash
temoa judge ID [--used PATH]... [--irrelevant PATH]... [--missed PATH]... [--found-by grep|web|memory|other]
```

Records what a search was worth, for measuring ranking changes (see [SEARCH-QUALITY-PLAN.md](SEARCH-QUALITY-PLAN.md)). ID is the number in the `[search N]` header, or `log_id` in `--json`. Repeat an option for each path.

| Option | Meaning | Rule |
|:-------|:--------|:-----|
| `--used PATH` | Returned and useful | Must be among the search's results |
| `--irrelevant PATH` | Returned and not useful | Must be among the search's results |
| `--missed PATH` | Relevant and not returned | Must not be among the results |
| `--found-by` | How the missed paths were found | `grep` (default), `web`, `memory`, `other` |
| `--judge NAME` | Who is judging | `agent` (default); `philip` for human judgments |
| `--session ID` | Session to record | Same default as `temoa search` |

Paths are vault-relative; an absolute path inside the vault, or one starting with `./`, is converted. Every path must be a file in the vault. If any path breaks a rule, nothing is recorded and every problem is listed. Judging a path again with the same judge replaces the earlier verdict; different judges keep separate verdicts.

```
$ temoa judge 642 --used "L/about learning.md" --missed "Daily/2026/06-June/2026-06-13-Sa.md"
search 642 (learning for its own sake): recorded 1 used, 1 missed
```

## temoa review

For a person checking the agents' judgments. No paths to type: grading happens in a note in Obsidian.

| Step | What happens |
|:-----|:-------------|
| `temoa review sheet` | Writes `Utilities/temoa-review.md` in the vault (`Utilities/` is not indexed). One section per search other judges marked and you haven't: the query, then a checkbox per note, its top 5 results plus every note another judge marked, with no verdicts shown |
| Grade in Obsidian | Tick relevant notes. Under **Missed**, link relevant notes that aren't listed (`[[` autocompletes). Tick **None of these** if nothing listed is relevant. A section with nothing ticked and no links is skipped |
| `temoa review record` | Records the marks under judge `philip`, then prints agreement with the agent and harvest verdicts and lists each disagreement |

How marks become verdicts:

| Mark | Note returned by the search | Note not returned |
|:-----|:----------------------------|:------------------|
| Ticked, or linked under Missed | `used` | `missed` (found by `other`) |
| Left empty | `irrelevant` | Nothing recorded; counted as a disagreement if another judge called it relevant |

| Option | Effect |
|:-------|:-------|
| `sheet --all` | Include searches you've already graded |
| `sheet --force` | Replace an existing sheet |
| `record --dry-run` | Report without recording |

`record` checks every link first; a link that names no note, or a name several notes share, stops it before anything is written. Recording again replaces your earlier verdicts on the same notes.

## temoa eval

```bash
temoa eval [--mode semantic|hybrid|both] [--pool N]... [--no-rerank] [--no-time-boost] [--judge NAME]... [--detail] [--json]
```

Runs every judged search's query again, in this process, against the current index, once per configuration, and scores where the judged notes land. Eval searches are not logged. Filters from the original search (`--path`, `--type`) are not stored, so replays search the whole vault.

| Metric | Meaning |
|:-------|:--------|
| recall@10 | Share of a search's relevant notes (judged used or missed) in the top 10, averaged over searches |
| MRR | 1 / rank of the first relevant note in the top 10, averaged (0 when none) |
| Flood | Searches whose top 3 are all judged irrelevant, over searches that have irrelevant judgments |
| Median | Median time of one search in the run (the first search of each row loads its models) |

| Option | Effect |
|:-------|:-------|
| `--mode` | `semantic`, `hybrid`, or `both` (default); each is a row |
| `--pool N` | Candidate pool to test; repeat to compare. `0` means `limit × 3` (the default); `100` was the floor tried on 2026-11-28. Default: the config |
| `--rerank-text title\|content` | What the cross-encoder reads; repeat to compare. Default: the config |
| `--rerank-model NAME` | Cross-encoder (Hugging Face name) to rerank with; repeat to compare. A new name downloads once. Default: `search.rerank_model` |
| `--rerank` / `--no-rerank`, `--time-boost` / `--no-time-boost` | Apply to every row |
| `--judge NAME` | Count only this judge's verdicts (`agent`, `harvest`, `philip`, `claude`); repeatable. Reference baseline: `--judge philip --judge claude` |
| `--detail` | Per search: recall, reciprocal rank, and the rank of each relevant note (`-` when outside the top 10) |

A run over 25 searches and four configurations takes about two minutes. Treat differences smaller than a few relevant notes as noise until there are more judged searches. The cross-encoder runs on CPU, so long runs no longer exhaust GPU memory (Entry 129).

To evaluate a different index without touching the live one, point `TEMOA_CONFIG_PATH` at a config whose `index_path` is elsewhere, and `TEMOA_SEARCH_LOG` at the real search log, which holds the judgments.

## temoa log

```bash
temoa log [-n 20] [--detail] [--session ID] [--stats] [--json]
```

Each line shows the search id, local time, query, mode, result count, top score, retrieval time, who asked and who answered (`cli/server`, `cli/local`, `http/server`), and how many paths are judged. `--detail` adds each ranked path and score. `--session` limits the list to one session; `--session "$CLAUDE_CODE_SESSION_ID"` lists the current agent's searches.

```
  628  2026-11-28 00:47:02  torah lishmah  [semantic, 2 results  top=7.244  735ms]  cli/server
```

## temoa reindex and temoa index

| Command | Files read | Time on amoxtli (9,000 notes) |
|:--------|:-----------|:------------------------------|
| `temoa reindex` | New, modified and deleted since the last run | Seconds |
| `temoa index` | All | Minutes |

`reindex` falls back to a full build when no index exists. `--log-format` prints one timestamped line, for cron logs. A running server picks up either command's output on its next search; it does not need a restart.

Both take `--model`, `--enable-chunking`/`--no-chunking` (default: `index.enable_chunking` in the config, else off), `--chunk-size` (2000), `--chunk-overlap` (400) and `--chunk-threshold` (4000). `--force` overwrites an index that belongs to a different vault; it exists to recover from a misconfigured `index_path`.
