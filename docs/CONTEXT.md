---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-07
last_commit: 419996f
branch: main
---

# Current Context

## Current Focus

Review Priority 3 item 10 (models and chunking) is done: heading chunks live (DEC-121), all-mpnet-base-v2 kept (DEC-122).
The amoxtli index now leaves out logs and Claude's working files, and skips empty notes (DEC-123).

## Active Tasks

- [ ] Philip to review DEC-122 (Claude's call, made alone)
- [ ] Storage and structure (review Priority 3 item 11)
- [ ] Cross-encoder back on MPS now that batches pad to 64 tokens (Entry 129 growth likely the same cause)

## Blockers

None.

## Context

- Eval on 54 judged searches, hybrid, live: right note first 47 of 54, recall@10 0.697, 0 floods; 8 judged paths are excluded (DEC-123). Compare only with numbers since DEC-122
- Comparing indexes: test index via `TEMOA_CONFIG_PATH` (own `index_path`) and `TEMOA_SEARCH_LOG` at the live log; `scripts/pool_indexes.py run` per index, then `batch`; grade blind; `judge_batch.py record`. mpnet build: 36-37 min
- Installing a test index: copy `embeddings.npy`, `metadata.json`, `index.json` into `.temoa/all-mpnet-base-v2/` after the `:45` cron, then `temoa reindex`
- MPS: each distinct tensor shape keeps driver memory; `empty_cache()` does not free it. Pad to fixed multiples. Machine has 16 GB
- `index.exclude` in `~/.config/temoa/config.json`: `log/**`, `clauding/transcripts/**`, `clauding/memory/**`, `clauding/*.md`, `clauding/*.txt`
- After any `.py` change: `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`. Probe searches: `TEMOA_CALLER=probe`. Don't ask Philip to grade

## Next Session

Review Priority 3 item 11 (storage and structure), or the cross-encoder on MPS.
