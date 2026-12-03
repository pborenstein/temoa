---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-03
last_commit: cdb353c
branch: main
---

# Current Context

## Current Focus

An architecture review of v2.3.0 (`ARCHITECTURAL-REVIEW-2026-12.md`, Entry 124) found defects that
change what search returns, the largest in hybrid's BM25 leg. Nothing is fixed; Philip decides what
to act on and in what order.

## Active Tasks

- [x] Architecture review: defects, where search time goes, cleanup, directions (Entry 124)
- [ ] Philip: choose from the review what to act on, and in what order
- [ ] Review Priority 1, before trusting hybrid vs semantic: BM25 tag boost (substring fallback; confirmed by replay) and tokenizer; `index` and `reindex` build BM25 at different granularity; candidate pool counts chunks, not notes; `note_text_for_rerank` offsets; titles not embedded
- [ ] Run `/tlatecpana:judge-batch` until ~50 searches are judged (24 now)
- [ ] Then compare hybrid vs semantic as the default (`temoa eval --judge philip --judge claude`)
- [ ] Review Priority 2: cache the index instead of loading it per search; matrix-product similarity; atomic embedding saves; metadata-mask pre-filters (this is MODERNIZATION step 8); non-blocking server handlers

## Blockers

None. This session's docs commits are local, not pushed.

## Context

- Review findings marked "measured" were checked read-only against the live index and log; the rest come from reading the code. Confirm each with `temoa eval` before and after its fix
- Replay of the plan's flood query (Josiah, 622 BCE) on live BM25: with the tag boost, eight timeline and reference notes score 160-310, matched through the query's "in"; without it, "Josiah's reform", "Deuteronomy (core)" and the "when did Jews start sacrificing" note come first
- Reference eval: `temoa eval --judge philip --judge claude`. Semantic+content: first result right 18/21, 94 of 143 relevant notes in top 10; hybrid+content 17/21, 99. Harvest judgments retired for decisions
- Don't ask Philip to grade results; report in plain words ("right note first in 18 of 21"), not MRR (memory: feedback-no-manual-grading)
- Test set grows by `/judge-batch` (tlatecpana skill, any session; runs this repo's `scripts/judge_batch.py prepare` / `record`): Claude grades pooled top-10 notes of logged searches as judge `claude`. 24 searches judged; ~375 waiting
- Install `temoa` with `scripts/install-tool.sh` (pinned to `uv.lock`); restart the server after any `.py` change

## Next Session

Start on the review's Priority 1 once Philip has picked (the tag boost is the smallest change with a
confirmed effect, on BM25's own ranking), or keep growing the test set with `/tlatecpana:judge-batch`.
Judgments already made stay valid after a pipeline change; notes a fixed pipeline newly surfaces will be ungraded.
