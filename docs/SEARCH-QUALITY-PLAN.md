# Search Quality Plan: Logging Outcomes

**Status**: Proposed (2026-10-22)
**Implements**: the "Known-miss list" and "Score baseline" items under Open in [IMPLEMENTATION.md](IMPLEMENTATION.md)

## Problem

`search_log.db` records what Temoa returned. It doesn't record whether that was what the searcher wanted. Without that, no change to the pipeline can be measured: there is nothing to compare before and after against.

LLM agents are Temoa's only users. Philip doesn't use the web UI (noted 2026-10-22); searches come from Claude Code sessions running the `temoa-search` skill in the vault. He searches through Claude because Claude checks whether the results were useful. That checking is the judgment this plan wants to record. The agent's next moves after a search show whether it worked: it reads a result, or it falls back to grep and finds the answer somewhere Temoa didn't point. That signal exists today and is thrown away.

## What exists

| Source | Holds | Missing |
|:-------|:------|:--------|
| `search_log.db` | 452 searches, 2026-06-08 to 2026-10-23 (357 hybrid, 94 semantic, 1 BM25); query, params, ranked paths and scores, timing | Who searched, what was used, what was missed |
| Claude Code transcripts (`~/.claude/projects/*/*.jsonl`) | Every `temoa search` call by an agent, and every tool call after it | Expire: the oldest left is 2026-09-22. Not linked to log rows |
| Web UI (server) | Not used: LLMs are the only users | Nothing to instrument |

## First look at the transcripts

A rough pass over the 10 transcripts that contain `temoa search`: 24 searches. In the three tool calls that followed each one:

| Next move | Searches |
|:----------|---------:|
| grep or find | 18 |
| web search | 1 |
| nothing classifiable | 5 |
| Read of a result, with no grep | 0 |

This overstates failure. Grep after a search is sometimes a follow-up for an exact string, not a miss, and reads done with `cat` weren't counted. But 18 of 24 is enough to say that agents usually don't stop at Temoa.

## Worked example: 2026-10-22

Query, hybrid: `Josiah scroll reform 622 BCE Deuteronomy book of the law found in the Temple`. The agent wanted every vault note that dates Josiah's reform.

| Note | Temoa rank | Found by |
|:-----|:-----------|:---------|
| The Jewish diaspora at the time of the Great Revolt | 1 | Temoa (irrelevant; BM25 204.9, semantic 0.275) |
| TIMELINE event schema | 2 | Temoa (irrelevant) |
| The Parthians and the Jewish revolt | 3 | Temoa (irrelevant) |
| Has the Name of King Josiah's Trusted Official Been Found on an Ancient Sealing | 7 | Temoa (relevant; semantic 0.509, BM25 0) |
| The Bible Unearthed (Review) | 8 | Temoa (relevant; semantic 0.509, BM25 0) |
| when did Jews start sacrificing exclusively art the Temple | not returned | grep. The only source for the 621 BCE date |
| It's Tradition! How Deuteronomy's Reform Permits Non-Sacrificial Slaughter | not returned | grep |
| Becoming a Religion of the Book Konrad Schmid and Jens Schröter | not returned | grep |
| sacrifice judaism christianity | not returned | grep. Philip's own comment, with his ~650 date |

The two relevant results Temoa found were semantic-only and ranked below three BM25 floods. Four relevant notes weren't returned at all. This matches the observation in CONTEXT.md that hybrid hurts conceptual queries. It also shows the agent's query was keyword-stuffed, which feeds BM25.

Each grep-found note is a labeled pair: (query, path that should have been returned). That is the known-miss list, produced as a side effect of normal work.

## Plan

```
   agent searches (temoa search)
              │
              ▼
   search_log.db row  ──  id printed with results
              │
              ▼
   agent reads results, maybe greps
              │
              ▼
   temoa judge <id> --used ... --missed ...
              │
              ▼
   judgments table  ──►  temoa eval  ──►  recall@10, MRR by mode
```

### Phase 0: harvest the transcripts now

Transcripts expire. Before building anything, write a read-only script that walks the transcripts and, for each `temoa search`, records the query, the session, and the paths the agent read or grepped up in the next few calls. Output is a JSONL of candidate judgments, reviewed by hand before it counts.

**Done 2026-10-22**: `scripts/harvest_transcripts.py` writes `~/Obsidian/amoxtli/.temoa/candidates.jsonl`; `scripts/show_candidates.py` prints it. See `scripts/README.md`. First run: 17 searches in 8 transcripts.

`cleanupPeriodDays` in `~/.claude/settings.json` was set to 36500 on 2026-10-22, so the transcripts still on disk (back to 2026-09-22) and every later one are kept. Anything older was already deleted.

### Phase 1: identify searches

Done 2026-11-28 (Entry 110). Searches now go through the warm server (DEC-105), so "who asked" and "who answered" became two columns: `caller` (`cli`, `http`, or `TEMOA_CALLER`) and `served_by` (`server`, `local`). `session` defaults to `CLAUDE_CODE_SESSION_ID`, the same id as the transcript file, so harvested transcripts and log rows join on it.

| Change | Where |
|:-------|:------|
| Add `caller` (`cli` or `server`) and `session` columns | `search_log.py` schema, with a migration |
| Print the log row id with CLI results, and include it in `--json` output | `cli.py` |
| Take `--session` / `TEMOA_SESSION` so an agent can tag its searches | `cli.py` |
| Fix the vault inconsistency (CLI logs path, server logs name) | already an open item |

### Phase 2: record outcomes

Done 2026-11-28 (Entry 114), as planned: `judgments` table, `temoa judge`, one step in the temoa-search skill. Additions: `--used` and `--irrelevant` must name returned paths and `--missed` must not; every path must exist; a bad call records nothing; `found_by` other than grep comes from `--found-by`; `temoa log` shows judged counts.

A `judgments` table keyed on the search id: `path`, `verdict` (`used`, `irrelevant`, `missed`), `found_by` (`temoa`, `grep`, `web`, `memory`), `judge` (`agent`, `philip`), timestamp.

`temoa judge <id> --used PATH... --missed PATH... --irrelevant PATH...` writes rows.

The `temoa-search` skill (in tlatecpana) gets one step: after a search, if you read results or grep for the same thing, run `temoa judge` with what was used and what grep found that Temoa didn't. One call, at the point where the agent already knows the answer.

The web UI gets no click logging: nobody uses it.

### Phase 3: eval

Built 2026-11-28 (Entry 116) as `temoa eval`; see `docs/CLI.md`. Configurations are rows: mode, candidate pool, rerank, time boost; `--judge` selects whose verdicts count. Searches without relevant judgments count only toward flood.

First run, 25 judged searches (23 harvest, 2 agent), reranking and time boost on:

| Configuration | recall@10 | MRR |
|:--------------|:----------|:----|
| semantic, pool `limit × 3` (30) | 0.312 | 0.294 |
| semantic, pool 100 | 0.288 | 0.302 |
| hybrid, pool 30 | 0.278 | 0.262 |
| hybrid, pool 100 | 0.239 | 0.249 |

The pool difference is about two relevant notes either way: pool 100 gains notes for two searches and loses them for three. Semantic leads hybrid at both pool sizes. Seven searches find no relevant note in the top 10 under any configuration.

Decisions: the candidate pool default went back to `limit × 3`. The skill's advice to use `--hybrid` for names stays until more searches are judged.

`temoa eval` replays every judged query against the current index and config and reports, per mode:

| Metric | Meaning |
|:-------|:--------|
| recall@10 | share of `used` + `missed` paths that appear in the top 10 |
| MRR | how high the first relevant path ranks |
| flood rate | share of queries where the top 3 are all `irrelevant` |

Run it before and after one change. This is the methodology already in IMPLEMENTATION.md, with a real test set in place of "standard queries".

### Phase 4: first measured change

2026-11-28: the miss analysis ([MISS-ANALYSIS.md](MISS-ANALYSIS.md)) found that the cross-encoder scored titles only and that incremental reindex drops chunking. Both were turned on for amoxtli the same day (DEC-107, Entry 119): `search.rerank_text: content`, `index.enable_chunking: true`.

**Baseline, live chunked index, 2026-11-28 23:00.** 24 judged searches (22 harvest, 2 agent); pool `limit × 3`, reranking and time boost on. Run with `--rerank-text title --rerank-text content`, one mode per run:

| Mode | Cross-encoder reads | recall@10 | MRR | Searches with nothing found |
|:-----|:--------------------|:----------|:----|:----------------------------|
| semantic | title | 0.301 | 0.344 | 6 |
| semantic | content (live setting) | 0.389 | 0.422 | 5 |
| hybrid | title | 0.298 | 0.328 | 9 |
| hybrid | content (live setting) | 0.408 | 0.400 | 5 |

- Semantic matches the scratch chunked index in MISS-ANALYSIS.md exactly. Hybrid is higher than on the scratch index (content 0.380 / 0.366 there); the vault changed during the day and BM25 was rebuilt on the live index, so the gain has no single cause
- With content reranking, hybrid now leads semantic on recall@10 and trails on MRR. On the first run (Phase 3, titles only) semantic led on both. Input for the skill's hybrid advice at ~50 judged searches
- The same five searches find nothing in either mode: 447 (fonts, typography), 478 (diaspora synagogue, Philo), 479 (Parthian Jews), 559 (Write the Docs sponsor), 629 (my career)

The same evening, a review rejected 23 noisy harvested "missed" judgments (MISS-ANALYSIS.md, Judgment noise). **Reviewed baseline**, 21 judged searches, live setting: semantic 0.505 / 0.458, hybrid 0.526 / 0.442 (title: 0.420 / 0.381 and 0.369 / 0.370). Compare later changes against these.

**Pooled review, 2026-11-29.** Philip graded the 21 judged searches in the review sheet (`temoa review`; 52 used, 59 irrelevant, 15 missed). On his grades alone title reranking looked better, but his sheet listed only notes the old, title-reranked pipeline had returned. So every note in the top 10 of either setting, in either mode, was graded: 101 already by Philip, 320 by Claude (judge `claude`; verdict and reason per note in `.temoa/claude-judgments.jsonl`). Claude matched Philip on 25 of 30 blind calibration notes; all 5 differences were Claude calling a loosely related note not relevant.

Result, judges `philip` + `claude`, 21 searches, 143 relevant notes:

| Mode | Cross-encoder reads | First result relevant | Relevant notes in top 10 | recall@10 / MRR |
|:-----|:--------------------|:----------------------|:-------------------------|:----------------|
| semantic | title | 18 of 21 | 83 | 0.636 / 0.906 |
| semantic | content | 18 of 21 | 94 | 0.728 / 0.921 |
| hybrid | title | 18 of 21 | 80 | 0.604 / 0.900 |
| hybrid | content | 17 of 21 | 99 | 0.754 / 0.893 |

Content reranking stays (DEC-107). This is the reference baseline: `temoa eval --judge philip --judge claude`. Harvest judgments are no longer used for decisions (Philip agreed with 13 of 42 harvested misses). Pooling and grading are now one procedure, below.

**Batch judging (from 2026-11-29).** Agents almost never record judgments: they pipe `--json` through python and never see the judge hint. Claude grades logged searches in batches instead: `/tlatecpana:judge-batch` (the skill lives in the tlatecpana plugin; it runs from vault or repo sessions) runs `scripts/judge_batch.py prepare` (picks unjudged real searches, pools the top 10 of semantic and hybrid), Claude writes a verdict and reason per note, and `record` stores them under `claude`. About 380 logged searches qualify. Re-run the comparisons once 50 or more searches are judged.

**Interim comparison, 2026-12-04 (39 judged searches).** The set was 24 searches graded 2026-11-29 and 11-30 on the old pipeline's results and 15 graded 2026-12-04 on the pipeline at `e154961`. The older judgments never graded notes the current pipeline surfaces, so the 15 are the fairer measure.

| Graded | Mode | First result relevant | Relevant notes in top 10 | Floods |
|:-------|:-----|:----------------------|:-------------------------|:-------|
| 2026-12-04 (15 searches, current pipeline) | semantic | 12 of 15 | 46 of 53 | 2 |
| | hybrid | 11 of 15 | 45 of 53 | 0 |
| 2026-11-29 and 11-30 (24 searches, old pipeline) | semantic | 20 of 24 | 101 of 154 | 0 |
| | hybrid | 18 of 24 | 98 of 154 | 0 |

On the fairer 15 the modes are level on first result, and hybrid's advantage is floods: both semantic floods are there (`rejection sensitive dysphoria`, `I did not say fuck you father`). Three named queries went semantic first and hybrid second or third (`gh-repopotamus`, `zeitgeist`, `Autotiv company analysis Perplexity`), two of them in the newer 15. The default stays open until about 50 judged searches.

Candidates already on the list, in the order the example suggests:

1. Position-aware reranker blending (qmd's ratio by rank), aimed at BM25 floods.
2. Default to semantic for long or conceptual queries, or change what the skill tells agents about `--hybrid`.
3. Zeitgeist snapshot chunking.

Wait for about 30 judged queries before trusting a difference.

## Caveats

- **Self-grading.** With LLMs as the only users, agent judgments are the whole signal. They are the agent's view of relevance, so Philip should spot-check them, at least early on.
- **Agent behavior confounds results.** A miss can be a bad query, not bad search: the example query was keyword-stuffed. Log the query as given, and keep query-writing advice in the skill separate from pipeline changes.
- **Grep isn't always a miss.** Grep for a literal string after a good search is normal. Only paths grep found that weren't in Temoa's results count as `missed`.
- **Overhead.** One extra command per search. If agents skip it, Phase 0's transcript script can run periodically instead, at lower accuracy.

## Open questions

- Should judgments live in `search_log.db` or in a separate file the vault can see?
