# Search Mechanisms

How Temoa finds and orders notes: what each mechanism computes, where it lives, and how to read the scores it leaves on a result. [ARCHITECTURE.md](ARCHITECTURE.md) covers the processes around it; [CLI.md](CLI.md) covers the options.

## Candidate pool

Retrieval returns `limit × 3` notes, or `search.candidate_pool` if that is set higher. Everything after retrieval, filters and the cross-encoder alike, sees only these, so with `-n 5` the cross-encoder ranks 15 notes, and a note it would rank second can be missing because semantic similarity put it 16th.

A floor of 100 was tried on 2026-11-28. `temoa eval` on 25 judged searches showed no gain: it found relevant notes for two searches and lost them for three (recall@10 0.312 at `limit × 3`, 0.288 at 100), and added about 0.2 s per search. The default went back to `limit × 3`; `temoa eval --pool 0 --pool 100` repeats the comparison as judgments accumulate.

## Order of operations

```
query
  │  expansion (opt-in, queries under 3 words)
  ▼
file set ◄── --path, --file narrow it before retrieval
  │
  ▼
retrieval: semantic │ hybrid │ BM25-only        candidate pool: limit × 3
  │  chunk deduplication: best chunk per file
  ▼
score filter (semantic only) → status filter → type/tag/prop/path/file filters
  │
  ▼
cross-encoder rerank: scores and reorders every candidate
  │
  ▼
time boost: nudges the score that sets the order, re-sorts
  │
  ▼
blend (hybrid): reorders the top `limit` by cross-encoder score and fused rank
  │
  ▼
limit
```

BM25-only search stops after retrieval: it applies the query filters (all of them run before retrieval) and nothing after.

## Retrieval

### Semantic search

`SynthesisClient.search()`. The query and every note are embedded by a sentence-transformer model (384 or 768 dimensions); results are ranked by cosine similarity, stored as `similarity_score` (0 to 1). Embeddings are computed at index time and stored as float16 (DEC-126), so a search is one query embedding and a matrix product, done in float32 over 4,096 rows at a time.

A note's embedded text is its frontmatter `description` followed by its cleaned body, so the description carries weight. Semantic search finds paraphrases and related concepts. It ranks exact names poorly, and a passing mention in a long note is diluted unless the note was chunked.

### BM25 keyword search

`BM25Index.search()`, on SQLite FTS5 (DEC-124): `bm25()` with k1 1.2 and b 0.75, matching notes that contain any query token. Text is lowercased, possessives (`'s` / `’s`) are stripped, word-internal apostrophes are removed, and tokens are split on word boundaries (punctuation, whitespace, hyphens, underscores); there is no stemming or stopword removal. BM25 always indexes whole files (one document per note, in both full `index` and incremental `reindex`, even when semantic embeddings are chunked). Each note is indexed as:

```
title + tags × 2 + description × 2 + body
```

Tags and descriptions are repeated twice in the indexed text so BM25 naturally weights rare tags high and common words low; there is no separate post-hoc tag multiplier. The tokens are stored space-joined in a contentless FTS5 table, so FTS5 sees exactly these tokens; a plain table keeps each note's path, title, tags, frontmatter and text for results. Scores (`bm25_score`, FTS5's `bm25()` negated) are unbounded and only comparable within one query. BM25 finds names, acronyms and exact phrases; it knows nothing about synonyms.

A full `index` writes a new database and renames it into place; an incremental `reindex` replaces only the changed notes and removes the deleted ones.

### Hybrid search

`SynthesisClient.hybrid_search()`. Runs semantic and BM25 retrieval, each for three times the candidate pool, merges them by reciprocal rank fusion, and keeps the pool's worth:

```
rrf_score(note) = Σ 1 / (60 + rank in each list)
```

A note found by both lists outranks a note found by one. One adjustment then protects strong keyword matches that RRF would bury:

| Case | Adjustment to `rrf_score` |
|:-----|:--------------------------|
| A top-10 BM25 result missing from the semantic list | Set to 0 to 0.95 × the highest RRF score, scaled by its BM25 score |

The pool is cut to size by `rrf_score`, except that semantic retrieval's top 15 notes (`search.hybrid_semantic_floor`; 0 turns it off) always keep a place. Without the reserve, keyword hits pushed out of the pool 22 of the 47 relevant notes semantic search had in its top 10, 16 of which the cross-encoder would have put in hybrid's top 10 (Entry 143). A larger pool doesn't do the same job: at 45 or 60 candidates recall@10 stayed flat or fell while search time doubled.

If hybrid retrieval raises an error, the search falls back to semantic and reports `search_mode: "semantic (hybrid fallback)"`.

### Chunk deduplication

With chunking on, a long note has several entries in the semantic index. Semantic retrieval scores all entries and keeps the best-scoring chunk per file before taking the top `K`, so the candidate pool always counts distinct notes rather than chunks.

## Query expansion

`QueryExpander`, opt-in with `--expand`. For a query under three words: search once for 5 results, extract the 3 highest TF-IDF terms from them, append those terms, and search again with the longer query. The response reports `expanded_query`. It is off by default because short queries are often names, which expansion pulls off target.

## Filters

| Filter | Stage | Reads | Matching |
|:-------|:------|:------|:---------|
| `--path`, `--exclude-path` | Before retrieval | Vault-relative path | Substring |
| `--file`, `--exclude-file` | Before retrieval | File name | Substring |
| `--type`, `--exclude-type` | Before retrieval | Frontmatter `type` (a string or a list) | Any listed type |
| `--tag`, `--exclude-tag` | Before retrieval | Frontmatter `tags` | Case-insensitive, leading `#` ignored |
| `--prop`, `--exclude-prop` | Before retrieval | Frontmatter KEY | Case-insensitive equality; a list matches if any item does |
| `min_score` | After retrieval, semantic mode only | `similarity_score` | At or above the threshold (default 0.3; 0 when a query filter is set) |
| Status | Before retrieval, always (DEC-119) | Frontmatter `status` | Drops `inactive` and `hidden`; a note without `status` is kept |

Query filters run on the in-memory index metadata, one entry per note, with the same functions the post-retrieval stage uses (DEC-116). Retrieval scores only the notes that pass, so a rare type or tag reaches the candidate pool. A filtered search skips the default `min_score` (DEC-118): every `type: poem` note reaches the pool for "memories of childhood", none scores 0.3, and all 6 come back ranked.

Nothing is excluded by default; daily notes appear unless filtered out.

## Ranking

### Cross-encoder reranking

`CrossEncoderReranker`, on by default, model `cross-encoder/ms-marco-MiniLM-L-6-v2`. The first-stage models embed query and note separately; the cross-encoder reads each (query, note) pair together and scores it, which captures relevance the separate embeddings miss. It scores every candidate in the pool (at most 100, or `limit` if that is larger), records `cross_encoder_score`, and sorts by it. It does not truncate; the limit is applied after time boost.

What the cross-encoder reads is set by `search.rerank_text`:

| Setting | Text scored | Notes |
|:--------|:------------|:------|
| `title` (default) | The result's `content` if it has one, else title and path | Semantic results have no content, so in semantic mode it scores title and path alone; in hybrid mode BM25 hits carry full text and semantic hits don't |
| `content` | Title, description and the start of the note body, read from disk, cut to `search.rerank_text_chars` (default 1,000) | MRR 0.31 to about 0.43 in `temoa eval`; about 0.4 s more per semantic search. See [MISS-ANALYSIS.md](MISS-ANALYSIS.md) |

The score is a raw logit with no fixed range:

| Score | Meaning |
|:------|:--------|
| Positive | The note answers the query |
| Around −0.5 to 0.5 | Borderline |
| Negative | The note does not answer the query |
| Below −8 | Off topic |

Scores compare only within one query. When every result is negative, the vault has nothing that answers the query, and the top result is the least bad.

### Time boost

`TimeAwareScorer`, on by default. Reads each file's modification time and computes:

```
boost = max_boost × 0.5 ^ (days_old / half_life_days)        defaults: 0.2, 90
```

| Age | `boost` |
|:----|:--------|
| Today | 0.2 |
| 90 days | 0.1 |
| 180 days | 0.05 |
| 1 year | about 0.012 |

It applies the boost to whichever score sets the final order, then re-sorts by it. The pre-boost value is kept as `original_<score name>`, and the boost itself as `time_boost`.

| Results carry | Boosted score | Rule | Effect of today's boost |
|:--------------|:--------------|:-----|:------------------------|
| `cross_encoder_score` (reranked) | `cross_encoder_score` | Add `boost` | +0.2 on the logit; odds of relevance × about 1.22, for negative scores too |
| `rrf_score` (hybrid, not reranked) | `rrf_score` | Multiply by `1 + boost` | +20% |
| `similarity_score` only | `similarity_score` | Multiply by `1 + boost` | +20% |

The cross-encoder score is added to, not multiplied, because it is a signed logit: multiplying a negative score by 1.2 would push a recent note down.

### Final order

The final order is the boosted score above: cross-encoder score plus recency when reranking (the default), boosted RRF or similarity otherwise. Recency moves a note past another only when their scores are within 0.2, so it breaks near-ties without overriding the cross-encoder. Because the limit is applied after time boost, a recent note just outside the top `limit` can move into it.

In hybrid search one more step follows. The cross-encoder (plus recency) decides which notes make the top `limit`; within them the order is

```
blend_score = 0.25 × rrf_score / max rrf_score + 0.75 × sigmoid(cross_encoder_score)
```

The weight is `search.rank_blend` (0 turns it off). The cross-encoder alone sometimes put a list that quotes the query first, such as a resonance file or a zeitgeist summary; fused rank brings the note the searcher meant back up. On the 73 judged searches a relevant note came first in 66 instead of 61 (7 better, 3 worse), MRR 0.913 to 0.947, recall@10 unchanged. Blending the whole pool instead raised MRR as much but cost recall (0.734 to 0.698): fused rank is a good tiebreaker at the top and a poor judge of the rest. Semantic search has no fused rank and keeps the cross-encoder order.

Until 2026-11-28, time boost re-sorted reranked results by boosted similarity, so the cross-encoder chose which notes were returned but not their order.

## Chunking

Opt-in at index time: `--enable-chunking`, or `index.enable_chunking: true` in the config, which `temoa reindex` also follows. Without the setting, every incremental reindex re-embeds changed notes unchunked, so chunking erodes; on 2026-11-28 only 177 of amoxtli's 2,929 long notes were still chunked (see [MISS-ANALYSIS.md](MISS-ANALYSIS.md)). The models embed at most 512 tokens, about 2,500 characters, so without chunking the rest of a long note is invisible to semantic search.

| Setting | Default | Effect |
|:--------|:--------|:-------|
| `--chunk-threshold` | 4000 | Files this long or longer are chunked |
| `--chunk-size` | 2000 | Characters per chunk |
| `--chunk-overlap` | 400 | Characters shared by neighboring chunks |

`index.chunk_strategy` picks how long notes are cut (DEC-121):

| Strategy | Cuts | Chunk text | `chunk_start` |
|:---------|:-----|:-----------|:--------------|
| `headings` (amoxtli since 2026-12-07) | At markdown headings, outside fenced code. Neighbouring sections merge up to `--chunk-size`; a longer section is windowed with `--chunk-overlap` on word boundaries | First chunk: description + text. Later chunks: `Title > Heading > Subheading. ` + text | Offset in the raw body, so the reranker reads from where the chunk starts |
| `window` (default) | Fixed 2,000-character windows over the cleaned text | Description + cleaned body, sliced | Offset in the cleaned text, applied to the raw body (review A3, DEC-111) |

With `window`, a trailing piece shorter than half a chunk (1,000 characters by default) is merged into the chunk before it: a 5,000-character note becomes chunks at 0-2000, 1600-3600 and 3200-5000. Changing the strategy needs a full `temoa index` (37 minutes for amoxtli); `reindex` chunks changed notes with whatever the config says, so set it before both.

## Reading scores and the log

`temoa log` shows each search's top score, which is the most-derived score present: cross-encoder, then RRF, then similarity, then BM25. `--detail` lists each result's score.

| Pattern | Meaning |
|:--------|:--------|
| Top cross-encoder score positive | At least one result answers the query |
| Top score near zero | Related, not a direct answer |
| All scores negative | The vault lacks a direct answer |
| Large gap between first and second | The first result is the answer |
| Scores clustered, such as −10 to −11 | The order among them is noise |

A search where the vault has the answer:

```
purity in discussions about using llms in writing  [semantic, 10 results  top=0.227]
   1.  0.227  L/writing with LLMs.md
   2. -2.461  Reference/Conversation LLMs and Building Abstractions.md
   3. -6.553  L/llms-are-scary.md
```

A search where it doesn't:

```
rags to riches  [semantic, 10 results  top=-10.659]
   1. -10.945  Reference/Book Freak 210 The Art of Money Getting.md
   2. -11.040  L/Sandberg's wealth cycle.md
```

With reranking on, the listed order matches the listed cross-encoder scores, which include the time boost.

## Debugging a search

`GET /search?...&pipeline_debug=true` adds the stages that ran, with counts and timing:

```json
"pipeline_debug": {
  "search_mode": "semantic",
  "stages": [
    {"stage": "score_filter", "before_count": 30, "after_count": 21, "elapsed_ms": 0.04},
    {"stage": "rerank", "before_count": 21, "after_count": 10, "elapsed_ms": 182.5}
  ]
}
```

`harness=true` adds a `scores` dict to each result (`semantic`, `bm25`, `rrf`, `cross_encoder`, `time_boost`, `tag_boosted`). The same stage list is stored in every log row's `pipeline_stages`. The CLI has no flag for either; query the server directly.

## Choices and alternatives

| Mechanism | Chosen because | Alternative not taken |
|:----------|:---------------|:----------------------|
| Local sentence-transformers | No API, no cost, no data leaves the machine | Hosted embeddings |
| BM25 | Catches names and exact terms | Plain TF-IDF |
| Reciprocal rank fusion | Needs no score calibration between the two lists | Learned fusion |
| TF-IDF expansion | Deterministic, uses vault text | LLM query rewriting |
| Cross-encoder | Reads query and note together | More first-stage candidates |
| Time boost | Cheap, gentle | Date filters |
| Chunking | Long notes searchable in full | A model with a longer window |
