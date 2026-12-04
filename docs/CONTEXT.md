---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-04
last_commit: e154961
branch: main
---

# Current Context

## Current Focus

Acting on the v2.3.0 architecture review (`ARCHITECTURAL-REVIEW-2026-12.md`, Entry 124). Three of its
five Priority 1 items are fixed and live; the other two were built, measured and reverted (DEC-108 to
DEC-111, Entry 125). Committed on main, not pushed.

## Active Tasks

- [ ] Grow the judged set with `/tlatecpana:judge-batch` to about 50 searches (24 judged, ~375 waiting). It was graded on the old pipeline's results, so it scores every change in Entry 125 lower than it may deserve
- [ ] Then compare hybrid vs semantic as the default (`temoa eval --judge philip --judge claude`)
- [ ] Review Priority 2, what remains: cache the index in the server instead of loading it per search; metadata-mask pre-filters (MODERNIZATION step 8); non-blocking server handlers; model and `--vault` fixes

## Blockers

None.

## Context

- Eval after Entry 125 (24 judged searches): right note first in 20 of 24 for semantic and 18 of 24 for hybrid; no floods in either mode (hybrid had 1). Judged-relevant notes in the top 10: semantic 70% (71% before), hybrid 70% (75% before)
- Hybrid's drop is the tag boost going away: along with the floods it lifted some relevant notes (the TIMELINE notes on the TIMELINE query). Treat it as unsettled until re-judged
- Don't rebuild A3 (aligned rerank slice) or A5 (titles in embeddings) without a new idea; DEC-111 has the numbers
- Confirm each review fix with `temoa eval` before and after. `search.rerank_text` is `content` for amoxtli, so any change to note text moves reranking
- "Right note first" moves by one between identical runs; treat ±1 as noise
- A full `temoa index` takes about 36 minutes and, since DEC-110, search stays up during it. Start it just after the hourly cron (`:45`). Three evals in one process beside the live server can hit this Mac's GPU memory limit (16 GB of RAM); `temoa eval` runs two
- Don't ask Philip to grade results; report in plain words ("right note first in 18 of 21"), not MRR (memory: feedback-no-manual-grading)
- Install `temoa` with `scripts/install-tool.sh` (pinned to `uv.lock`); restart the server after any `.py` change

## Next Session

Start with `/tlatecpana:judge-batch`. At 24 searches a 4-note difference is hard to tell from noise, and
the current judgments favor the old pipeline. Judgments already made stay valid; notes the new pipeline
surfaces are ungraded until the next batch.
