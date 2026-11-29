---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-11-28
last_commit: dc2ee72
branch: main
---

# Current Context

## Current Focus

Content reranking and chunking are on for amoxtli (DEC-107, Entry 119), and
incremental reindex no longer corrupts chunked notes. Next: re-measure with
`temoa eval` and let judgments accumulate.

## Active Tasks

- [x] MODERNIZATION steps 1-7; search-quality Phases 1-3 (Entries 107-117)
- [x] Miss analysis (MISS-ANALYSIS.md, Entry 118); content reranking + chunking on (Entry 119)
- [ ] New eval baseline on the live chunked index with content reranking
- [ ] Hybrid advice in the skill: revisit at ~50 judged searches
- [ ] Review doubtful harvested "missed" judgments (MISS-ANALYSIS.md, Judgment noise)
- [ ] Step 8: `--type`, `--tag`, `--prop` as pre-filters; low priority

## Blockers

None

## Context

- Restart the server after any `.py` change, or the CLI falls back to ~4.5 s:
  `launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`. It runs this checkout
- amoxtli config sets `search.rerank_text: content`, `index.enable_chunking: true`;
  code defaults are `title` and off. Served search ~0.7 s semantic, ~1.5 s hybrid
- Index: 31,915 entries (chunked), no stale chunks. Cron reindex hourly at :45
- Judgments: 24 searches (harvest 22, agent 2); log 512 rows. Eval runs: one `--mode` at a time (MPS memory)
- Pre-change backups (old index, config, log): `/private/tmp/claude-501/-Users-philip-projects-nahuatl-PROJECTS-temoa/7452cd21-39d8-4631-85dc-b82c93b581ab/scratchpad/` (`live-index-backup/`, `config.json.bak`); temp dir, may be cleared

## Next Session

Run `temoa eval --mode semantic` then `--mode hybrid` (add `--rerank-text title
--rerank-text content` to compare) for the new baseline, and record it in
SEARCH-QUALITY-PLAN.md. Check cron's reindex timings in cahuitl's log.
