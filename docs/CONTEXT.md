---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-11-29
last_commit: 8662ec9
branch: main
---

# Current Context

## Current Focus

Claude is the working relevance judge: content reranking confirmed by a pooled
review (Entry 122), and `/judge-batch` now grows the test set from the search
log (Entry 123). Philip doesn't grade by hand; he makes decisions.

## Active Tasks

- [x] Live baseline, judgment review, harvester fix, install pinned (Entry 120)
- [x] Judge hint in search output; `temoa review` sheet (Entry 121)
- [x] Pooled review; DEC-107 confirmed; judge `claude` (Entry 122)
- [x] Agents don't judge (they pipe `--json` through python and never see the hint); batch judging set up instead (Entry 123)
- [ ] Run `/judge-batch` until ~50 searches are judged
- [ ] Then compare hybrid vs semantic as the default (`temoa eval --judge philip --judge claude`)
- [ ] Step 8: `--type`, `--tag`, `--prop` as pre-filters; low priority

## Blockers

None. `main` is ahead of `origin` (not pushed; ask before pushing)

## Context

- Reference eval: `temoa eval --judge philip --judge claude`. Semantic+content: first result right 18/21, 94 of 143 relevant notes in top 10; hybrid+content 17/21, 99
- Don't ask Philip to grade results; report in plain words ("right note first in 18 of 21"), not MRR (memory: feedback-no-manual-grading)
- Test set grows by `/judge-batch` (tlatecpana skill, any session; runs this repo's `scripts/judge_batch.py prepare` / `record`): Claude grades pooled top-10 notes of logged searches as judge `claude`. 24 searches judged; ~375 waiting
- Install `temoa` with `scripts/install-tool.sh` (pinned to `uv.lock`); restart the server after any `.py` change
- Harvest judgments: not used for decisions (Philip agreed with 13 of 42 harvested misses)

## Next Session

Run `/judge-batch` (15 searches a run) until about 50 searches are judged,
then compare hybrid vs semantic as the default mode.
