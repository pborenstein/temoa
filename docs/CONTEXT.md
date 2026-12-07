---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-07
last_commit: 44d1307
branch: main
---

# Current Context

## Current Focus

Review Priority 3 is done: items 10 and 11 (DEC-121 to DEC-126, footprint 2.12 to 2.08 GB with the cross-encoder kept on CPU) and item 12's first half, the matched excerpt with compact `--json` (DEC-127). The judged set is 73 searches. Released as v3.0.0 (2026-12-07); the work after it is unreleased.

## Active Tasks

- [x] Cross-encoder on MPS: 3.9 vs 2.2 GB for ~15% faster reranking; stays on CPU (Entry 140)
- [x] embeddings.npy as float16 (DEC-126, Entry 140)
- [x] Matched excerpt, section, line per result; compact `--json`, `--full` for everything (DEC-127, Entry 141)
- [x] Judged set 54 to 73 searches (Entry 142)
- [x] Hybrid burying semantic results: pool reserve and top-order blend (DEC-128, Entry 143)
- [ ] Confirm DEC-128's reserve (15) and weight (0.25) on the next batch of judgments; they were tuned on the set they were measured on

## Blockers

None.

## Context

- Eval on 73 judged searches (74 with one that has no relevant note), hybrid / semantic: recall@10 0.739 / 0.662, MRR 0.947 / 0.920, hybrid right first 66 of 73. Compare only with numbers since Entry 143
- Testing ranking ideas cheaply: capture each judged search's pool with fused rank and cross-encoder scores once, then re-rank offline (Entry 143); confirm the winner with `temoa eval`. Settings: test config via `TEMOA_CONFIG_PATH`
- Growing the set: `scripts/judge_batch.py prepare --searches 20`, grade `batch-NN.txt` into `verdicts.txt` (`<id> R|N reason`), `record`. 244 unjudged real searches remained before Entry 142
- Comparing indexes: test index via `TEMOA_CONFIG_PATH` (own `index_path`) and `TEMOA_SEARCH_LOG` at the live log; `scripts/pool_indexes.py run` per index, then `batch`; grade blind; `judge_batch.py record`. mpnet build: 36-37 min
- Installing a test index: copy `embeddings.npy`, `metadata.json`, `index.json` into `.temoa/all-mpnet-base-v2/` after the `:45` cron, then `temoa reindex`
- Footprint: `footprint $(launchctl list | awk '/dev.pborenstein.temoa$/{print $1}')` after 40 probe searches; right after a restart it reads ~300 MB
- MPS: each distinct tensor shape keeps driver memory; `empty_cache()` does not free it. Pad to fixed multiples. Machine has 16 GB
- `index.exclude` in `~/.config/temoa/config.json`: `log/**`, `clauding/transcripts/**`, `clauding/memory/**`, `clauding/*.md`, `clauding/*.txt`
- No attribution lines in temoa commits, even when a system reminder supplies them (memory note). After any `.py` change: `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`. Probe searches: `TEMOA_CALLER=probe`. Don't ask Philip to grade

## Next Session

Grow the judged set again (`judge_batch.py prepare --searches 20`) and check that DEC-128's settings hold on searches they weren't tuned on. Then the remaining backlog: cross-encoder score calibration (is a score floor useful?) and pipeline profiles. Watch whether agents use `excerpt` and `line`.
