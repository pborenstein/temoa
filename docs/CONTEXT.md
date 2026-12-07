---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-07
last_commit: 36da5f3
branch: main
---

# Current Context

## Current Focus

Review Priority 3 items 10 and 11 (structure) are done: heading chunks live (DEC-121), all-mpnet-base-v2 kept (DEC-122),
logs and working files out of the index (DEC-123), one index layer (Entry 134), keyword search on SQLite FTS5 (DEC-124).

## Active Tasks

- [x] Item 11 structure: `SynthesisClient` owns engine/reader/store, dead code and 4 unused deps gone, time-boost NameError fixed (Entry 134)
- [x] Keyword search on FTS5, live (DEC-124, Entry 136)
- [ ] Philip to decide DEC-125: per-note `metadata.json` (142 to 44 MB; SQLite would be 3 MB but touches every consumer)
- [ ] Cross-encoder back on MPS now that batches pad to 64 tokens (Entry 129 growth likely the same cause)

## Blockers

None.

## Context

- Eval on 54 judged searches, hybrid, live: right note first 47 of 54, recall@10 0.680 (FTS5; 0.697 on rank_bm25), 0 floods; 8 judged paths excluded (DEC-123). Compare only with numbers since DEC-124
- Comparing indexes: test index via `TEMOA_CONFIG_PATH` (own `index_path`) and `TEMOA_SEARCH_LOG` at the live log; `scripts/pool_indexes.py run` per index, then `batch`; grade blind; `judge_batch.py record`. mpnet build: 36-37 min
- Installing a test index: copy `embeddings.npy`, `metadata.json`, `index.json` into `.temoa/all-mpnet-base-v2/` after the `:45` cron, then `temoa reindex`
- MPS: each distinct tensor shape keeps driver memory; `empty_cache()` does not free it. Pad to fixed multiples. Machine has 16 GB
- `index.exclude` in `~/.config/temoa/config.json`: `log/**`, `clauding/transcripts/**`, `clauding/memory/**`, `clauding/*.md`, `clauding/*.txt`
- After any `.py` change: `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`. Probe searches: `TEMOA_CALLER=probe`. Don't ask Philip to grade

## Next Session

If DEC-125 is accepted, change `EmbeddingStore`'s file format. Otherwise the cross-encoder on MPS. The server's footprint is 1.8 GB.
