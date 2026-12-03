# Architectural Review — 2026-12

**Date**: 2026-12-03
**Version reviewed**: 2.3.0 (commit 9bbfe4a)
**Scope**: full read of `src/temoa/`, `scripts/`, `pyproject.toml`, config, and the design docs (ARCHITECTURE, SEARCH-MECHANISMS, DECISIONS, MISS-ANALYSIS, SEARCH-QUALITY-PLAN, MODERNIZATION, IMPLEMENTATION, RESEARCH-NOTES)
**Predecessors**: `archive/reviews/ARCHITECTURAL-REVIEW.md`, `archive/reviews/SEARCH-ARCHITECTURE-REVIEW.md`, `archive/GLM-5-ASSESMENT.md` (all v1-era)

**How to read the findings**: findings marked *measured* were checked against the live amoxtli index and search log on 2026-12-03, read-only (nothing logged, nothing written). The rest come from reading the code and have not been run. No code changed and `temoa eval` was not run for this review.

---

## Executive Summary

The v2.0–2.3 transformation — stripping a ~2,700-line mobile web/bookmark app down to a ~6,300-line pure search engine aimed at LLM agents — succeeded conceptually. The core architecture is coherent, and the search-quality loop (log, judge, eval) is in place.

The main theme of what remains is **seam friction from the project's history**:

1. **Silent search-quality defects in BM25 and chunking** that change what search returns. The largest, the BM25 tag boost, is confirmed by replay on the live index (A1) and sits in hybrid search, the mode about to be compared with semantic.
2. **Unfinished seams from folding in `Synthesis`** (`SynthesisClient` wrapping `temoa.engine`): the index is loaded from disk on every search, and similarity is a Python loop.
3. **Residual v1 assumptions** in dependencies, storage layout, and JSON output shape.

---

## 1. What's Working Well

- **Single search path + warm-cache server + code fingerprinting** (`search_core.py`, `server_client.py`, `fingerprint.py`): narrowing the server to a warm model cache with `X-Temoa-Fingerprint` (409 on mismatch so the CLI falls back locally without extra round-trips) is a clean solution to local daemon drift. DEC-105/DEC-106 hold up in the code.
- **Measurement-driven iteration** (`search_log.py`, `evaluation.py`, `review.py`, `scripts/judge_batch.py`): logging searches with session ids, catching pooling bias via blind review, and pooled batch judging give this project an evaluation harness most search projects never build.
- **Atomic BM25 hot-reload** (`bm25_index.py`): temp file + `os.replace`, `(mtime_ns, size)` stamp checks, and `corpus_size == len(documents)` agreement before swapping decouples cron reindexing from the running server cleanly.
- **Small, readable pipeline** (`pipeline.py`): the `Stage` protocol + mutable `SearchContext` avoids framework bloat and makes stage order explicit, per the no-over-engineering principle.

---

## 2. High-Impact Bugs & Silent Defects

### A. Search Quality Bugs (directly affect the upcoming eval)

#### A1. BM25 tag boost fires on common words; tokenizer keeps punctuation *measured*

`BM25Index.search()` multiplies a note's score by 5 when a query token matches one of its tags. Exact matches are tried first; when there are none, it falls back to **unbounded substring matching** (`bm25_index.py:210-214`):

```python
for query_token in query_tokens:
    for tag in tags_lower:
        if query_token in tag or tag in query_token:
            tags_matched.append(tag)
```

No stopword or length filter, so a query containing "in" matches every tag with "in" in it. In `hybrid_search()` (`synthesis.py:568-595`), a tag-matched top-10 BM25 result is then also lifted to 1.5–2.0 × the highest RRF score.

**Replay of the worked example in SEARCH-QUALITY-PLAN.md** ("Josiah scroll reform 622 BCE Deuteronomy book of the law found in the Temple"), BM25 only, live index, 2026-12-03:

| Rank | With the tag boost, as temoa runs it | Score | Base | Tag matched | Without it (`tag_boost=1`) | Score |
|:--|:--|--:|--:|:--|:--|--:|
| 1 | Timeline of Jewish History: Conversation Notes | 310.1 | 62.0 | `data-modeling` | Josiah's reform | 98.4 |
| 2 | TIMELINE log | 307.3 | 61.5 | `project-tracking` | Deuteronomy (core) | 84.8 |
| 3 | TIMELINE event schema | 220.6 | 44.1 | `data-modeling` | when did Jews start sacrificing… | 70.6 |
| 4 | From the Maccabees to the Mishnah | 210.1 | 42.0 | `second-temple` | Has the Name of King Josiah's Trusted Official… | 62.9 |
| 5 | Seder Olam Rabbah Absolute-Year (AM) Reference | 207.7 | 41.5 | `rabbinic-literature` | Timeline of Jewish History: Conversation Notes | 62.0 |
| 6 | The Jewish diaspora at the time of the Great Revolt | 202.9 | 40.6 | `timeline-project` | TIMELINE log | 61.5 |
| 7 | The Temple Scroll | 163.2 | 32.6 | `second-temple` | seder-olam.com | 57.3 |
| 8 | The Parthians and the Jewish revolt | 159.0 | 31.8 | `timeline-project` | TIMELINE | 55.5 |

Three of the eight are the floods the worked example recorded, at the same scores (204.9 there, 202.9 now). Without the boost, BM25 alone puts "Josiah's reform" first and "when did Jews start sacrificing…" third: the note that example says Temoa missed and the agent found only by grep. Every matched tag except `second-temple` comes from the query's "in" (`model-in-g`, `track-in-g`, `rabb-in-ic`). This is BM25 on its own; the effect on the full hybrid pipeline still needs `temoa eval`.

The tokenizer compounds it: `text.lower().split()` (`bm25_index.py:64`) leaves punctuation attached. *Measured*: 218,533 of the index's 439,724 distinct tokens (50%) are words with punctuation glued on; "josiah" occurs as `josiah`, `josiah.`, `josiah:`, `josiah,`, `josiah's`, `josiah’s`. A query for `josiah` matches none of the punctuated forms.

Also: `synthesis.py:591` sets `tag_boosted = True` with the comment "Mark for reranker to preserve", but `reranker.py` never reads it. The boost still decides which candidates reach the reranker.

#### A2. `temoa index` builds a chunked BM25 index; `temoa reindex` replaces it with a whole-file one *measured*

- Full rebuild (`synthesis.py:960-991`) reads the vault with chunking on and feeds the chunks to `bm25_index.build()`: one BM25 document per chunk, each repeating the note's title, tags and description.
- Incremental reindex (`synthesis.py:1077-1095`) reuses `changes["vault_content"]` from `_find_changed_files()`, which reads whole files, and builds BM25 from those.

*Measured*: the live BM25 index has 8,453 documents, one per file, while the semantic index beside it has 32,478 entries. The first hourly cron run after any full index swaps the BM25 granularity. So BM25 behaves differently right after `temoa index` than afterwards, and the scratch and live indexes compared on 2026-11-28 (SEARCH-QUALITY-PLAN.md, "no single cause") differed in this as well as in embeddings.

#### A3. `note_text_for_rerank()` slices raw markdown at offsets computed on cleaned text

At index time (`vault_reader.py:271-299`), `chunk_start` is an offset into `"{description}. {clean_content(body)}"`, where links are reduced to their text, headings and emphasis marks are removed, and newlines are collapsed.

At rerank time (`pipeline.py:295-299`), `body[chunk_start:]` slices the **raw markdown body** of the file: no description in front, links and newlines intact. On link-heavy notes the cross-encoder is pointed at the wrong part of the file.

#### A4. The candidate pool counts index entries, not notes *measured*

`find_similar(top_k=30)` (`engine/pipeline.py:254`) returns the top 30 index entries, chunks included, and `deduplicate_chunks()` runs afterwards (`synthesis.py:399`). Semantic mode therefore hands the filters and the cross-encoder fewer notes than `limit × 3`.

*Measured*, 12 recent queries on the live index (32,478 entries; 26,619 chunks from 2,594 files; one note has 351): the top 30 entries were a median of 22 files, 13 at the least.

#### A5. Note titles are not embedded

In `vault_reader.py:201-211` (and `:271-278`), `embedding_content` is `description + cleaned_content`. The title is left out. A note's filename often carries the concept its body assumes without repeating: see two of the three remaining misses in MISS-ANALYSIS.md, "the reinvention of the Jews" and "technical writing".

### B. Reliability, Concurrency & Correctness Bugs

#### B1. Embedding saves are not atomic; a full rebuild clears the index first

`BM25Index` writes each file under a temporary name and renames it into place. The embeddings get no such protection: `engine/store.py:48-75` overwrites `embeddings.npy`, `metadata.json` and `index.json` in place, one after another. A search that runs while cron's reindex is saving can read a partial JSON file or a pair of files from different saves.

During a full rebuild, `synthesis.py:1002` calls `store.clear()` **before** `embed_texts()`, so the vault has no index for the whole multi-minute rebuild.

#### B2. Per-vault model and default-model storage paths disagree

`engine/pipeline.py:43-48` stores `all-MiniLM-L6-v2` directly in `.temoa/` and every other model in `.temoa/<model>/`. `storage.py:73` (`validate_storage_safe`) and `storage.py:172` (`get_vault_metadata`) always look in `storage_dir / model / "index.json"`, so with the default model the vault-mismatch check and `/vaults` read a file that is not there.

Several places use `config.default_model` where a vault's own `model` applies: lifespan pre-warming (`server.py:94`), `/health` (`server.py:189`), `/vaults` (`server.py:211`), `/reindex` validation and cache invalidation (`server.py:298-301`), `temoa stats` (`cli.py:314`).

#### B3. CLI `--vault` rejects vault names

`cli.py:139` (and `stats`, `index`, `reindex`, `judge`, `eval`, `log`) declares `--vault` with `type=click.Path(exists=True)`. `--vault amoxtli`, as in CLAUDE.md's examples, fails Click's path check, while `config.find_vault()` and the server accept names.

#### B4. FastAPI `async def` handlers block the event loop

The endpoints in `server.py` are `async def` and run synchronous PyTorch inference, disk reads and multi-minute `reindex()` on the event loop. A second search or a `/health` call waits for whichever search or reindex is in progress.

#### B5. Two small `TimeAwareScorer` bugs

- `time_scoring.py:82`: `str(resolved).startswith(str(vault))` accepts sibling folders with the same prefix; `Path.is_relative_to()` does not.
- `time_scoring.py:95`: `days_old` is not clamped at zero, so a file with a future modification time (clock skew, sync) gets a boost larger than the maximum.

---

## 3. Where Search Time Goes *measured*

RESEARCH-NOTES Entry 002 names the missing vector index (faiss) as the ceiling. The measurements say the vector math is not where the time goes: it is the work done around it on every search.

### Live timings, from the search log

Server-served searches since 2026-11-27, medians:

| Mode | limit | Searches | Retrieval | Rerank stage | Total |
|:-----|:------|---------:|----------:|-------------:|------:|
| semantic | 5 | 24 | 434 ms | 252 ms | 704 ms |
| hybrid | 30 | 14 | 2,160 ms | 2,812 ms | 5,980 ms |

Semantic matches the documented 0.7 s. Hybrid does not match ARCHITECTURE.md's "about 1.5 s": the hybrid searches agents run are mostly `limit 30`, where the log shows 6 s. Nearly half of that is the cross-encoder on a pool of up to 90 entries at 1,000 characters each.

### Retrieval broken down, in-process

12 recent semantic queries, top 30 entries, live index:

| Step | Median | Range |
|:-----|-------:|------:|
| Load `embeddings.npy` (100 MB) and `metadata.json` (33 MB) | 214 ms | 127–265 |
| `find_most_similar`, Python loop over every entry | 90 ms | 89–96 |
| Embed the query | 61 ms | 25–968 (one outlier) |
| Read descriptions for 30 candidates | 35 ms | 17–42 |
| Matrix product + `argpartition` over the same index | 3.0 ms | 2.8–3.1 |

The parts come to about 400 ms, close to the 434 ms the log records for retrieval at limit 5. Four avoidable costs, largest first:

1. **The index is loaded from disk on every search** (`engine/pipeline.py:226`). `metadata.json` is written with `indent=2` and repeats each note's whole frontmatter on every chunk. In hybrid mode it is loaded twice: once in `search()`, again in the similarity backfill in `hybrid_search()`.
2. **Similarity is a Python loop** (`engine/engine.py:71-92`). It recomputes both norms for every entry, although every stored embedding is already unit length (norms 1.0000, *measured*), then sorts the full list. SEARCH-MECHANISMS.md describes "one matrix product"; the code has none. The product returned the same top 30 in 12 of 12 queries.
3. **Descriptions are read for every candidate** (`engine/pipeline.py:264-293`). Each one constructs a `VaultReader`, opens and parses the note, even when the frontmatter has a `description` (which `synthesis.py:378-380` then uses instead) and even for candidates dropped before `LimitStage`.
4. **`hybrid_search()` repeats work** (`synthesis.py:617-659`). For each BM25-only hit it scans all 32,478 metadata rows to find the note, and it embeds the query a second time. Not broken down here; the two loads and two embeddings alone are about 550 ms of hybrid's 2.2 s.

**What removing them would give** (from these numbers, not implemented): a semantic search's retrieval would be the query embedding, about 60 ms, plus a few ms: under 100 ms against 434–482 ms. The cross-encoder would then be most of each search.

---

## 4. Architectural & Codebase Observations

### Pre-filtering `--type`, `--tag`, `--prop` needs no file reads

MODERNIZATION.md step 8 and `server_filters.py:102` assume that filtering by type, tag or property before retrieval means reading every file. Today `build_file_filter()` walks the whole vault with `rglob("*.md")` on each `--path` or `--file` search (and skips `.txt` files, which are indexed).

The index metadata already holds `relative_path`, `tags` and `frontmatter` for every entry. A boolean mask over the metadata, applied before similarity and before BM25 scoring, would:

- cover every filter (`status`, `type`, `tag`, `prop`, `path`, `file`; include and exclude) with no filesystem walk;
- end the empty results for rare types and tags, which today depend on what survives into the candidate pool (MODERNIZATION.md, "Filtering");
- keep `inactive` and `hidden` notes out of the pool instead of removing them afterwards.

### `SynthesisClient` and `temoa.engine` overlap

While Synthesis was a separate project, `SynthesisClient` (`synthesis.py`, 1,168 lines, the largest module) wrapped it from outside. Since DEC-104 folded the engine in, the two layers duplicate each other:

- The metadata dict is built in three places (`engine/pipeline.py:178`, `synthesis.py:1009`, `synthesis.py:1125`).
- Dead code: `process_vault()` and `clean_stale_entries()` (`engine/pipeline.py`), `get_strategic_subset()` and `extract_inline_tags()` (`vault_reader.py`), `backup()` (`store.py`), `set_score()` and `score_view()` (`pipeline.py`; tested, never called).
- `config.py` documents its typed properties as the interface, and `server.py`, `search_core.py` and `cli.py` read `config._config` directly.
- `cli.py` (1,048 lines) resolves vault and storage five times over, and `review sheet` / `record` and `scripts/judge_batch.py` query the log with raw `sqlite3` instead of `SearchLog`.

### Dependencies and storage

- **Unused dependencies** in `pyproject.toml`: `obsidiantools` (VaultGraph, removed in v2.0), `beautifulsoup4` (gleaning maintenance, now pixquitl's), `python-frontmatter` and `pyyaml` (no imports anywhere). `netifaces` exists to print local addresses at server start, where a stdlib fallback is already written. `scikit-learn` is here for the opt-in `TfidfVectorizer` in `query_expansion.py`. Both `[project.optional-dependencies] dev` and `[dependency-groups] dev` are declared.
- **`aiosqlite`**: `SearchLog` is async for FastAPI's sake, so `cli.py` calls `asyncio.run()` around every log operation, twice in a row on the local path, and two other callers skip the class. Stdlib `sqlite3` with `journal_mode=WAL` and `busy_timeout` would be one interface for all callers.
- **Six index files in four formats**: `embeddings.npy`, `metadata.json`, `index.json`, two BM25 pickles, `search_log.db`. `bm25_metadata.pkl` holds every note's full text in server memory. `.temoa/` is shared: other tooling writes there too (`extraction_state.json`, which temoa does not reference), and `all-mpnet-base-v2/` still holds BM25 pickles from 2025-11-25 that nothing reads.
- **Network binding**: the server listens on `0.0.0.0` without authentication, so anything on the LAN or Tailscale can call `POST /reindex` (5 an hour per address). This is a decision, not an oversight: Entry 112 (2026-11-28) records "Server keeps `0.0.0.0`" as Philip's call. The review does not propose changing it.

### Output for agents, and eval fidelity

- **`--json` output** carries each result's whole `frontmatter` plus `obsidian_uri`, `wiki_link` and `file_path`, all derivable from `relative_path`, and no text from the matched chunk. For an agent, `relative_path`, `title`, `description`, a short excerpt and `score` would cost fewer tokens and save the follow-up file read.
- **`temoa eval` replays without filters.** The log stores the query and mode but not `--path`, `--type`, `--tag` or the exclude flags, so a judged search that used them is replayed unfiltered.

---

## 5. Directions for Improvement (prioritized)

### Priority 1 — before the hybrid-vs-semantic decision

These change what search returns, so numbers measured with them in place describe the bugs as much as the modes:

1. **BM25**: tokenize on word boundaries (`re.findall(r"\w+", text.lower())`, with an apostrophe rule); drop the substring fallback in tag matching (exact match, or a nested tag like `temple` → `second-temple`), and measure with `temoa eval` whether the tag boost helps at all once it fires correctly.
2. **One BM25 granularity**: build BM25 from whole files in both paths (dedupe the chunked read by `relative_path`), or from chunks in both, and say which in SEARCH-MECHANISMS.md.
3. **Candidate pool of notes**: select top-K per file over the whole similarity vector, so the pool is `limit × 3` notes.
4. **Rerank text**: make `chunk_start` address the same text at search time as at index time, or store the chunk's opening with its metadata.
5. **Titles**: embed `title` (and for a chunk, the headings above it) ahead of the description.

### Priority 2 — time, reliability, filters

6. **Stop loading the index on every search; make saves atomic**
   - Cache embeddings and metadata in the server's client with the `(mtime_ns, size)` reload check `BM25Index` already has.
   - Replace the loop with one matrix product and `argpartition` (3 ms against 90 ms, measured).
   - Write each embedding file to a temporary name and rename; remove the `store.clear()` before a full rebuild.
   - Read descriptions only for returned notes that lack one; drop hybrid's second load and second query embedding; replace the per-hit metadata scan with a path-to-entries lookup.
7. **Metadata-mask pre-filters** for every filter, before retrieval (closes MODERNIZATION step 8).
8. **Server and CLI correctness**: run search and reindex off the event loop; one function for the model's storage directory, and the vault's `model` everywhere; `--vault` by name.
9. **Smaller fixes**: stdlib `sqlite3` for the log; `is_relative_to()` and a floor of zero in `TimeAwareScorer`.

### Priority 3 — retrieval quality and structure

10. **Models and chunking**, each measured against the judged set: an extensible `ModelRegistry` and a configurable cross-encoder; newer local embedders and rerankers with longer context windows against `all-mpnet-base-v2` and `ms-marco-MiniLM-L-6-v2`; chunks cut at headings that carry their title and heading with them.
11. **Storage and structure**: merge `SynthesisClient` with `engine/pipeline.py`; delete the dead code and unused dependencies. SQLite with FTS5 is a candidate home for metadata, chunk text and keyword search (no pickle, SQL filters, chunk text available to the reranker without reopening files).
12. **For agents**: a compact `--json` payload with the matched excerpt; an MCP server as a thin wrapper over `run_search()`.

---

*Priority 1 is the place to start: the tag boost is a small change with a confirmed effect on BM25's own ranking, and it sits in the mode whose default is about to be decided.*
