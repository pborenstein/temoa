---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-11-29
last_commit: (see git log)
branch: main
---

# Current Context

## Current Focus

Pooled review done (Entry 122): content reranking confirmed, and Claude is now
the working relevance judge. Philip doesn't grade by hand; he makes decisions.
Next: let real agent judgments come in, and pick the next measured change.

## Active Tasks

- [x] Live baseline, judgment review, harvester fix, install pinned (Entry 120)
- [x] Judge hint in search output; `temoa review` sheet (Entry 121)
- [x] Pooled review; DEC-107 confirmed; judge `claude` (Entry 122)
- [ ] Check agents call `temoa judge` now that output asks (vault CLAUDE.md line if not)
- [ ] Next measured change: hybrid vs semantic default, or position-aware blending; grade any new top-10 notes first (pooling)
- [ ] Step 8: `--type`, `--tag`, `--prop` as pre-filters; low priority

## Blockers

None. `main` is ahead of `origin` (not pushed; ask before pushing)

## Context

- Reference eval: `temoa eval --judge philip --judge claude`. Semantic+content: first result right 18/21, 94 of 143 relevant notes in top 10; hybrid+content 17/21, 99
- Don't ask Philip to grade results; report in plain words ("right note first in 18 of 21"), not MRR (memory: feedback-no-manual-grading)
- Before comparing settings, pool: `scripts/pool_top_results.py`, Claude grades unjudged notes under judge `claude`, reasons to `.temoa/claude-judgments.jsonl`
- Install `temoa` with `scripts/install-tool.sh` (pinned to `uv.lock`); restart the server after any `.py` change
- Harvest judgments: not used for decisions (Philip agreed with 13 of 42 harvested misses)

## Next Session

Check `temoa log` for agent `temoa judge` calls. Then pool and compare hybrid
vs semantic as the default mode (hybrid finds more right notes, semantic puts
a right one first slightly more often).
