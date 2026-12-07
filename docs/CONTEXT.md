---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-07
last_commit: a6fdddc
branch: main
---

# Current Context

## Current Focus

Review Priority 3, models and chunking, is done. Newer embedders (arctic-embed-m-v1.5, granite-r2) came out within noise of
all-mpnet-base-v2 after pooled grading; mpnet stays (DEC-122, Entry 132). Heading chunks are live (DEC-121).

## Active Tasks

- [ ] Philip to review DEC-122 (Claude's call, made alone)
- [ ] Storage and structure (review Priority 3 item 11)
- [ ] Cross-encoder back on MPS now that batches pad to 64 tokens (Entry 129 growth likely the same cause)
- [x] `index.exclude` live for amoxtli; empty notes skipped (DEC-123)
- [ ] Embed the title of frontmatter-only hub notes (needs full `temoa index`)

## Blockers

None.

## Context

- Eval on 54 judged searches, hybrid, live: right note first 47 of 54, recall@10 0.697, 0 floods; 8 judged paths are excluded (DEC-123). Recall fell from 0.812 because grading added 44 relevant notes; compare only within DEC-122
- Pooled grading: test index, replay judged searches on each index, grade the ungraded top-10 notes blind (`judge_batch.py record` format). `scripts/pool_indexes.py run` per index, then `batch`
- Test index: `TEMOA_CONFIG_PATH` at a config with its own `index_path` and `default_model`, `TEMOA_SEARCH_LOG` at the live log. Builds: mpnet 37 min, arctic 45, granite 92
- MPS: each distinct tensor shape keeps driver memory; `empty_cache()` does not free it. Pad to fixed multiples
- The `:45` cron reindexes amoxtli. After any `.py` change: `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`
- Probe searches: `TEMOA_CALLER=probe`. Don't ask Philip to grade results; report in plain words

## Next Session

Review Priority 3 item 11 (storage and structure), or one of the two follow-ups above.
