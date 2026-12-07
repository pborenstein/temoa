---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-07
last_commit: a77b51a
branch: main
---

# Current Context

## Current Focus

Review Priority 3 items 10 and 11 are done: heading chunks live (DEC-121), all-mpnet-base-v2 kept (DEC-122),
logs and working files out of the index (DEC-123), one index layer (Entry 134), keyword search on SQLite FTS5 (DEC-124), per-note metadata.json (DEC-125).
Server footprint 2.12 GB this morning, 1.70 GB now. Released as v3.0.0 (2026-12-07).

## Active Tasks

- [x] Item 11 structure: `SynthesisClient` owns engine/reader/store, dead code and 4 unused deps gone, time-boost NameError fixed (Entry 134)
- [x] Keyword search on FTS5, live (DEC-124, Entry 136)
- [x] Per-note `metadata.json`, live (DEC-125, Entry 138)
- [x] Released v3.0.0 (Entry 139)
- [ ] Cross-encoder back on MPS now that batches pad to 64 tokens (Entry 129 growth likely the same cause)
- [ ] embeddings.npy as float16 (100 MB to 50 MB), measured with `temoa eval` first

## Blockers

None.

## Context

- Eval on 54 judged searches, hybrid, live: right note first 47 of 54, recall@10 0.680 (FTS5; 0.697 on rank_bm25), 0 floods; 8 judged paths excluded (DEC-123). Compare only with numbers since DEC-124
- Comparing indexes: test index via `TEMOA_CONFIG_PATH` (own `index_path`) and `TEMOA_SEARCH_LOG` at the live log; `scripts/pool_indexes.py run` per index, then `batch`; grade blind; `judge_batch.py record`. mpnet build: 36-37 min
- Installing a test index: copy `embeddings.npy`, `metadata.json`, `index.json` into `.temoa/all-mpnet-base-v2/` after the `:45` cron, then `temoa reindex`
- MPS: each distinct tensor shape keeps driver memory; `empty_cache()` does not free it. Pad to fixed multiples. Machine has 16 GB
- `index.exclude` in `~/.config/temoa/config.json`: `log/**`, `clauding/transcripts/**`, `clauding/memory/**`, `clauding/*.md`, `clauding/*.txt`
- No attribution lines in temoa commits, even when a system reminder supplies them (memory note). After any `.py` change: `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`. Probe searches: `TEMOA_CALLER=probe`. Don't ask Philip to grade

## Next Session

The cross-encoder on MPS, or the rest of the footprint: embeddings.npy is 100 MB of float32 (float16 would halve it; needs an eval).
