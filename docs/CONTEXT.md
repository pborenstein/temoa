---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-07
last_commit: b5543cc
branch: main
---

# Current Context

## Current Focus

Review Priority 3, models and chunking. Heading chunks are live for amoxtli (DEC-121, Entry 131): hybrid recall@10 0.765 to
0.812, floods 2 to 0. Rerankers stayed as they were (DEC-120).

## Active Tasks

- [ ] Newer embedder vs all-mpnet-base-v2
  - [x] Query/document prompts per model; arctic-m-v1.5, bge-base-v1.5, granite-r2 registered (c5ff992)
  - [x] MPS fix: pad batches to multiples of 64 tokens (f4adc30); driver memory grew per padded shape and arctic builds failed
  - [x] Arctic test index (45 min, 33,336 entries). Before grading: hybrid recall 0.711 vs live 0.780
  - [x] Pooled arctic + live top 10s; graded 188 notes blind (34 relevant). After: hybrid live 0.715 / arctic 0.712, 12 searches better and 11 worse; semantic arctic 0.672 vs 0.630. Right-first 47 vs 46. No case for arctic
  - [ ] Granite test index at 512 tokens (1024 ran 26 s/batch); building, ~80 min; then pool granite alone (`pool.py run`, `pool.py batch`), grade, eval
  - [ ] Pool top 10s of the 54 judged searches, grade ungraded notes blind, eval, decide
- [ ] Storage and structure (review Priority 3 item 11)

## Blockers

None.

## Context

- Eval on 54 judged searches, hybrid: right note first 46 of 54, recall@10 0.812, 0 floods, 0.70 s median. ±1-2 searches is noise
- A new setup surfaces ungraded notes that count as misses. Method that worked: test index, pool both top 10s, grade the ungraded notes blind (`judge_batch.py record` format), then compare
- Test index: `TEMOA_CONFIG_PATH` at a config with its own `index_path` and `TEMOA_SEARCH_LOG` at the live log. Full amoxtli build: 37 minutes
- Rollback of DEC-121: drop `index.chunk_strategy` from `~/.config/temoa/config.json`, run `temoa index`
- The Bash tool runs zsh: script multi-option runs in bash with arrays
- The `:45` cron reindexes amoxtli: test before `:45`. After any `.py` change: `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`
- Probe searches: `TEMOA_CALLER=probe`. Don't ask Philip to grade results; report in plain words

## Next Session

If the scratchpad builds are gone, rerun them (configs: copy of live config with `index_path` and `default_model` changed). Then pool, grade, eval.
