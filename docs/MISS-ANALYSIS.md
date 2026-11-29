# Miss Analysis

Why judged-relevant notes don't reach the top 10, and what to change first. Done 2026-11-28 on 24 judged searches (22 harvested, 2 agent; 93 relevant notes), all numbers from `temoa eval` on amoxtli.

## Recommendation

Set `search.rerank_text` to `content`. It is the one change that helped in every comparison: MRR rises from 0.306 to about 0.43, and with hybrid search recall@10 rises from 0.335 to 0.393. It costs about 0.4 s per semantic search.

Applied to amoxtli on 2026-11-28 evening, along with chunking. The code defaults are unchanged; amoxtli's config sets both.

| Setting | Effect | Status |
|:--------|:-------|:-------|
| `search.rerank_text: "content"` | Cross-encoder reads title, description and the first 1,000 characters of the note instead of title and path | On |
| `index.enable_chunking: true` | `temoa reindex` chunks changed long notes | On; index rebuilt with chunking (31,915 entries) |

## Where relevant notes are lost

Each relevant note traced through the default pipeline (semantic retrieval, 30 candidates, cross-encoder on title):

| Stage | Notes | Share |
|:------|:------|:------|
| Found in the top 10 | 28 | 28% |
| In the 30 candidates, ranked out by the cross-encoder | 7 | 7% |
| Semantic rank 31-100 | 20 | 20% |
| Semantic rank 101-300 | 9 | 9% |
| Semantic rank beyond 300 | 30 | 30% |
| Not in the first 3,000 semantic results | 7 | 7% |

(Counts are from the 101 relevant notes before seven agent-context files were removed from the judgments; see Judgment noise.)

Two defects explain much of it.

### The cross-encoder never read the notes

Semantic search results carry no note text, so `reranker.py` fell back to scoring `title + path`. A title such as "Tel 'Eton standing stone" says nothing about Hezekiah's reform, so the cross-encoder scored most candidates near −11 and their order was close to noise. In hybrid mode, BM25 hits carry full text and semantic hits don't, so the cross-encoder compared full notes against bare titles, which is why hybrid ranked worse than semantic.

`search.rerank_text: "content"` builds the text from the note on disk: title, description, then the body, cut to `search.rerank_text_chars` (default 1,000).

### Incremental reindex drops chunking

Only the `--enable-chunking` flag turned chunking on, and cron's hourly `temoa reindex` doesn't pass it. Every re-embedded note lost its chunks: 177 of the 2,929 notes long enough to chunk still were. For the other 2,752, semantic search sees only the first ~2,500 characters. The relevant notes that were missed had a median length of 5,844 characters, against 3,827 for those found.

`index.enable_chunking` now sets the default for `temoa index`, `temoa reindex` and `POST /reindex`.

### Incremental reindex corrupted chunked notes

Turning chunking on exposed two more defects in incremental reindex, both fixed on 2026-11-28:

| Defect | Effect |
|:-------|:-------|
| The incremental path never chunked, whatever the setting | Every changed long note was re-embedded whole |
| The merge assumed one index entry per note | Deleting a chunked note removed only one chunk; modifying one overwrote one chunk and left the rest stale |

The index from before the fix held 79 notes with stale chunks beside their current entry. The rebuilt index has none, and every long note changed since the rebuild is chunked.

## Measurements

### Configurations

Candidate pool `limit × 3`, reranking and time boost on.

| Index | Mode | Cross-encoder reads | recall@10 | MRR | Searches with nothing found |
|:------|:-----|:--------------------|:----------|:----|:----------------------------|
| live | semantic | title (default) | 0.335 | 0.306 | 7 |
| live | semantic | content | 0.325 | 0.431 | 7 |
| live | hybrid | title | 0.316 | 0.273 | 8 |
| live | hybrid | content | 0.393 | 0.428 | 5 |
| chunked | semantic | title | 0.301 | 0.344 | 6 |
| chunked | semantic | content | 0.389 | 0.422 | 5 |
| chunked | hybrid | title | 0.270 | 0.242 | 10 |
| chunked | hybrid | content | 0.380 | 0.366 | 6 |

The chunked index was built in a scratch directory with `temoa index --enable-chunking` (31,820 entries, 26,259 of them chunks); the live index was not touched.

### Per search, against the default

| Configuration | First relevant ranked higher / lower | More / fewer relevant found |
|:--------------|:-------------------------------------|:----------------------------|
| live, semantic, content | 7 / 5 | 4 / 5 |
| live, hybrid, content | 7 / 3 | 6 / 4 |
| chunked, semantic, content | 9 / 5 | 7 / 4 |
| chunked, semantic, title | 3 / 4 | 3 / 3 |
| live, hybrid, title | 2 / 10 | 3 / 6 |

With 24 searches, none of these is statistically solid. Content reranking is the only change that never made things worse on average.

### How much text the cross-encoder reads

Live index, semantic mode; time is the warm in-process search.

| Text | MRR | Time per search |
|:-----|:----|:----------------|
| Title and path | 0.294 | 206 ms |
| 500 characters | 0.396 | 402 ms |
| 1,000 characters | 0.414 | 631 ms |
| 2,000 characters | 0.419 | 838 ms |

(Measured on the 25 searches judged before the judgment cleanup.) 1,000 characters keeps nearly all the gain. Hybrid searches already take about 0.97 s because BM25 hits carry full text.

## Judgment noise

The harvester suggests "missed" for any note an agent opened that grep also surfaced. That catches files opened for working context: `CLAUDE.md` was a "missed" answer for Parthian Jews and Write the Docs sponsors. Seven such judgments were removed and `scripts/import_harvest.py` now skips agent context files.

Some remaining "missed" judgments looked doubtful, such as `L/HOA draft letter.md` for the query `gh-repopotamus`.

**Review, 2026-11-28.** Each harvested "missed" path was checked against its query: which query terms the note contains, what the note is about, and what the harvester saw the agent do. 23 of 65 were rejected and are listed with reasons in `.temoa/harvest-rejected.jsonl`; `scripts/import_harvest.py` will not import them again. Two harvester patterns produced them:

| Pattern | Example | Rejected |
|:--------|:--------|:---------|
| A file read in the same Bash command as the search counts as opened after it | search 476 ran `cat L/TIMELINE.md`; MIMEO, TEMOA and TIMELINE became misses for "genealogy Prensa Israelita gazetteer" | 3 |
| Grep for a common word, then open what it matched | "sponsor" matched a Pride festival gleaning and a Brilliant ad URL, for "Write the Docs sponsor" | 8 |
| Opened during the session, unrelated to the query | four daily notes for "1095 tax form Harvard Pilgrim" (none mentions 1095 or insurance); HOA letter, condo note, GMAILODON, TOOLOSAURUS for `gh-repopotamus` | 12 |

Kept: notes that are on the query's topic even when only loosely (TOLTECAYOTL for memex trails, "Jewish Masterpiece" for the timeline of Jewish history), and generated notes that contain the query's terms (a resonance digest on Bar Kokhba).

Afterwards: harvest 19 searches, 25 used and 42 missed paths; agent 2 searches. Searches 447, 476 and 559 have no relevant paths left and count only toward flood.

| Mode | Cross-encoder reads | Before review recall@10 / MRR | After review recall@10 / MRR |
|:-----|:--------------------|:------------------------------|:-----------------------------|
| semantic | title | 0.301 / 0.344 | 0.420 / 0.381 |
| semantic | content | 0.389 / 0.422 | 0.505 / 0.458 |
| hybrid | title | 0.298 / 0.328 | 0.369 / 0.370 |
| hybrid | content | 0.408 / 0.400 | 0.526 / 0.442 |

The noise had lowered every number but did not change which configuration wins. Harvester fix, same night: grep output counts toward a search only when the grep shares a term with its query (the search's own query text is taken out of a combined command first). On the current transcripts this drops 4 of the 23 rejected (MIMEO, TEMOA, HOA letter, condo note) and 1 kept judgment ("Bush trails" for the hypertext query; it stays in the log, since reimporting never deletes). Requiring two shared terms was tried and dropped: it rejects real misses found by grepping a name (`josiah` after "Josiah reform"), and it would not have caught the sponsor case, whose grep also searched `write the docs`. An agent that greps the query's own words, reads the hits and rejects them looks the same as one that found a miss; review rejections cover that.

## What remains

Even the best configuration finds nothing relevant for 5 of 24 searches. Of the missed notes that fall outside the 30 semantic candidates, 15 are in BM25's top 30; hybrid search with content reranking recovers some of those. The rest share no wording and little meaning with the query as the agent phrased it, which no ranking change will fix.

After the 2026-11-28 review, 3 of 21 searches find nothing, each with one relevant note, all short and sharing no query terms:

| Search | Relevant note | Semantic rank | Hybrid rank |
|:-------|:--------------|:--------------|:------------|
| 478 diaspora synagogue proseuche Philo | "Changes in three editions of Maccabees to Mishnah" (no synagogue, Philo, diaspora) | beyond 50 | beyond 50 |
| 479 Parthian Jews Babylonia Adiabene Nehardea | "the reinvention of the Jews" (1 KB; none of the four names) | beyond 50 | 18 |
| 629 my career, what I did for a living | "technical writing" (1.3 KB; "job" twice) | 36 | beyond 50 |

The first two are loose relevance calls from the harvest. None of them points at a pipeline change.
