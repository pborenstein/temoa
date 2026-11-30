---
name: judge-batch
description: Grade a batch of logged Temoa searches for relevance, as judge "claude", to grow the eval test set. Use when asked to judge a batch, grow the test set, or before comparing search settings.
---

# Judge a batch of searches

Agents rarely record `temoa judge` calls, and Philip doesn't grade by hand, so Claude grades logged searches in batches. Each batch adds judged searches to the set `temoa eval --judge philip --judge claude` scores against.

## Steps

1. **Prepare** (loads the models, about a minute for 15 searches):

   ```bash
   uv run python scripts/judge_batch.py prepare --searches 15
   ```

   It writes `batch-NN.txt` and `key.json` to `<index dir>/judge-batch/` (for amoxtli: `~/Obsidian/amoxtli/.temoa/judge-batch/`). Each batch lists queries, then every top-10 note of semantic and hybrid search that nobody has graded yet, with title, description and the opening of the note.

2. **Grade.** Read each batch file in order. For each note, decide whether it would help with what the query asks for:

   - **R**: on the query's subject; an agent would want to read it.
   - **N**: shares words or a broad area but not the subject; zeitgeist snapshots, session histories and project logs are N unless the excerpt shows the query's subject.
   - Judge from the excerpt. Open the file only when the excerpt can't decide it.
   - Philip's own grading is a little more generous than this on loosely related notes (25 of 30 matched in calibration, 2026-11-29). Stay consistent rather than generous.

   Append a line per note to `verdicts.txt` in the same directory, `<id> R|N <short reason>`, after each batch, so a long run survives context compaction.

3. **Record:**

   ```bash
   uv run python scripts/judge_batch.py record
   ```

   It refuses to record anything if an id has no verdict. It stores the verdicts under judge `claude` (`used` or `missed` for R, `irrelevant` for N), appends the reasons to `<index dir>/claude-judgments.jsonl`, and clears the batch directory.

4. **Report** to Philip in plain words: how many searches and notes were graded, and the current totals (`temoa log --stats` or a count of judged searches). Don't use MRR or recall in the report; say things like "the right note came first in 18 of 21".

## Notes

- Searches are skipped when they come from sessions in this repo, errored, returned nothing, asked for fewer than 5 or more than 20 results, ran past 100 characters, or repeat a query already judged.
- Grading the pooled top 10 of both modes keeps comparisons fair: neither mode is scored against judgments that only cover the other's results. If a comparison adds a new setting, add it to `CONFIGS` in the script first.
- Don't edit judgments by hand. To undo a batch, delete its rows: `DELETE FROM judgments WHERE judge = 'claude' AND session = 'judge-batch' AND timestamp > '<start>'`.
