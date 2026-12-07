---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-07
last_commit: 1ef3d1d
branch: main
---

# Current Context

## Current Focus

Review Priority 3 items 10 and 11 are done: heading chunks live (DEC-121), all-mpnet-base-v2 kept (DEC-122),
logs and working files out of the index (DEC-123), one index layer (Entry 134), keyword search on SQLite FTS5 (DEC-124), per-note metadata.json (DEC-125).
Released as v3.0.0 (2026-12-07). After it: cross-encoder stays on CPU (MPS costs 1.7 GB, Entry 140); embeddings stored as float16 (DEC-126).

## Active Tasks

- [x] Item 11 structure: `SynthesisClient` owns engine/reader/store, dead code and 4 unused deps gone, time-boost NameError fixed (Entry 134)
- [x] Keyword search on FTS5, live (DEC-124, Entry 136)
- [x] Per-note `metadata.json`, live (DEC-125, Entry 138)
- [x] Released v3.0.0 (Entry 139)
- [x] Cross-encoder on MPS: padding stops the growth, but 3.9 GB vs 2.2 GB for ~15% faster reranking; stays on CPU (Entry 140)
- [x] embeddings.npy as float16: eval unchanged, 97 to 48 MB, footprint 2.20 to 2.08 GB over 40 probes (DEC-126, Entry 140)

## Blockers

None.

## Context

- Eval on 54 judged searches, hybrid, live: right note first 47 of 54, recall@10 0.680 (FTS5; 0.697 on rank_bm25), 0 floods; 8 judged paths excluded (DEC-123). Compare only with numbers since DEC-124
- Comparing indexes: test index via `TEMOA_CONFIG_PATH` (own `index_path`) and `TEMOA_SEARCH_LOG` at the live log; `scripts/pool_indexes.py run` per index, then `batch`; grade blind; `judge_batch.py record`. mpnet build: 36-37 min
- Installing a test index: copy `embeddings.npy`, `metadata.json`, `index.json` into `.temoa/all-mpnet-base-v2/` after the `:45` cron, then `temoa reindex`
- Footprint: `footprint $(launchctl list | awk '/dev.pborenstein.temoa$/{print $1}')` after 40 probe searches; right after a restart it reads ~300 MB
- MPS: each distinct tensor shape keeps driver memory; `empty_cache()` does not free it. Pad to fixed multiples. Machine has 16 GB
- `index.exclude` in `~/.config/temoa/config.json`: `log/**`, `clauding/transcripts/**`, `clauding/memory/**`, `clauding/*.md`, `clauding/*.txt`
- No attribution lines in temoa commits, even when a system reminder supplies them (memory note). After any `.py` change: `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`. Probe searches: `TEMOA_CALLER=probe`. Don't ask Philip to grade

## Next Session

The footprint tasks are done. Pick the next item from IMPLEMENTATION.md or the architectural review. If memory comes up again: the cross-encoder model on CPU and torch itself are most of the 2.08 GB; measure before guessing.
