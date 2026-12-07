---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-12-06
last_commit: 5772f71
branch: main
---

# Current Context

## Current Focus

Review Priority 3, models and chunking. Rerankers are done (DEC-120, Entry 130): the reranker is configurable and the current
one, ms-marco-MiniLM-L-6-v2, stays; L-12, mxbai-xsmall and bge-base were no better and 2-4x slower. Main is 7+ commits ahead of origin, not pushed.

## Active Tasks

- [ ] Chunks cut at headings, carrying the note title and heading (test index, eval)
- [ ] Newer embedder vs all-mpnet-base-v2 (test index, eval; extensible `ModelRegistry`)
- [ ] Storage and structure (review Priority 3 item 11)

## Blockers

None.

## Context

- Eval on 54 judged searches, hybrid: right note first 42 of 53, recall@10 0.815, 0 floods, 0.71 s median. ±1-2 searches is noise
- The judged set leans toward the current pipeline: notes it never showed are ungraded. Weigh small gains for a new model with that in mind
- Test index without touching the live one: `TEMOA_CONFIG_PATH` at a config with another `index_path`, `TEMOA_SEARCH_LOG` at the real log (docs/CLI.md)
- The Bash tool runs zsh: a `$VAR` holding several options stays one argument. Script multi-option eval runs in bash with arrays
- The `:45` cron reindexes amoxtli from the working tree: test before `:45`. After any `.py` change: `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`
- Probe searches: `TEMOA_CALLER=probe`. Don't ask Philip to grade results; report in plain words

## Next Session

Heading chunks on a test index, then eval against the live index.
