---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-04
last_commit: 9536b69
branch: main
---

# Current Context

## Current Focus

Acting on the v2.3.0 architecture review (`ARCHITECTURAL-REVIEW-2026-12.md`, Entry 124). Priority 1 is settled and Priority 2
has started: the server keeps the embedding index in memory (DEC-112, Entry 126). Committed on main, not pushed.

## Active Tasks

- [ ] Grow the judged set to about 50 searches with `/tlatecpana:judge-batch` (39 judged: 24 on the old pipeline, 15 on 2026-12-04 on the current one). Claude sessions run it
- [ ] Then decide hybrid vs semantic as the default. At 39 it is open: on the 15 graded on the current pipeline, right note first in 12 of 15 for semantic and 11 of 15 for hybrid
- [ ] Review Priority 2, what remains: non-blocking server handlers (both caches then need a lock); metadata-mask pre-filters (MODERNIZATION step 8); model and `--vault` fixes; `TimeAwareScorer` and `sqlite3` smaller fixes; hybrid's second query embedding and per-hit metadata scan; descriptions read per result

## Blockers

None.

## Context

- Eval on 39 judged searches: right note first in 32 of 39 for semantic and 29 of 39 for hybrid. Floods 2 and 0; both semantic floods are among the 15 graded on the current pipeline, where the modes are level
- Confirm each review fix with `temoa eval` before and after, comparing per-search ranks from `--json`, one `--mode` per process (both modes in one process died on GPU memory beside the live server at 39 searches). `search.rerank_text` is `content` for amoxtli, so any change to note text moves reranking. "Right note first" moves by one between identical runs; treat ±1 as noise
- The server keeps about 100 MB of embeddings plus parsed metadata for its lifetime; a search that overlaps a reindex gets the old index
- The `:45` cron runs `temoa reindex` from the working tree, so have edits tested before `:45` and don't restart the server while it runs. Install `temoa` with `scripts/install-tool.sh` (pinned to `uv.lock`); after any `.py` change restart the server with `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`
- Don't ask Philip to grade results; report in plain words ("right note first in 18 of 21"), not MRR (memory: feedback-no-manual-grading)
- Don't rebuild A3 (aligned rerank slice) or A5 (titles in embeddings) without a new idea; DEC-111 has the numbers

## Next Session

Start with the small Priority 2 fixes: `--vault` by name, the vault's `model` everywhere, and the two `TimeAwareScorer`
bugs. Moving handlers off the event loop comes after, with a lock on each cache. Another judge-batch to about 50 comes
before the hybrid-vs-semantic call.
