---
phase: "Search Quality Experimentation"
phase_name: "Pure Search Engine"
updated: 2026-11-29
last_commit: f68e827
branch: main
---

# Current Context

## Current Focus

Philip graded all 21 judged searches with `temoa review` (Entry 121). His grades
reject most harvested "missed" judgments and favor title reranking over content,
but they only cover notes the old pipeline returned. Next: a pooled review to
settle DEC-107's reranking choice fairly.

## Active Tasks

- [x] Live baseline, judgment review, harvester fix, install pinned (Entry 120)
- [x] Judge hint in search output; `temoa review sheet`/`record` (Entry 121)
- [ ] Pooled review: grade unjudged notes in the top results of title and content reranking, re-run `temoa eval --judge philip`
- [ ] Check agents call `temoa judge` now that output asks (vault CLAUDE.md line if not)
- [ ] Hybrid advice in the skill: revisit at ~50 judged searches
- [ ] Step 8: `--type`, `--tag`, `--prop` as pre-filters; low priority

## Blockers

None. `main` is 9 commits ahead of `origin` (not pushed; ask before pushing)

## Context

- Judges: philip 21 searches (126 rows), harvest 19 (67), agent 2. Agreement with Philip: agent 4/4, harvest used 18/25, harvest missed 13/42. Treat `--judge philip` as the reference
- Eval on philip: semantic title 0.615/0.704 vs content 0.588/0.577; hybrid title 0.661/0.686 vs content 0.620/0.566 (recall@10/MRR). Pooling bias favors title
- amoxtli config still `search.rerank_text: content`, chunking on. Restart the server after any `.py` change
- Install `temoa` with `scripts/install-tool.sh` (pinned to `uv.lock`), never plain `uv tool install`
- Review rejections: `.temoa/harvest-rejected.jsonl`; harvest re-import needs `--exclude-session` for dev sessions (prefixes unrecorded; check `--dry-run`)

## Next Session

Build pooled review: `temoa review sheet` option that runs each configuration
(title, content; semantic, hybrid) and lists unjudged notes from their top 5.
Philip grades, then compare with `temoa eval --judge philip`.
