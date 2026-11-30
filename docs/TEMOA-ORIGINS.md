# Temoa Origins: A Chronicle

**Period**: Pre-Temoa (2024) → Present (2026-11-28)
**Status**: Knowledge Archaeology Document
**Purpose**: Trace the evolution from failed gleanings system to full vault semantic search, and from there to a search engine for agents

> **How this document grows**: Part 1 was written 2026-01-04 and is kept as written, including its "Current State" and "Future Directions", which are now dated snapshots. Part 2 (2026) was added 2026-11-28. Later updates should add a part rather than rewrite earlier ones.

---

# Part 1: Synthesis to Full Vault Search (2024 – 2026-01)

---

## The Foundation: Synthesis Project

**Before Temoa existed**, there was **Synthesis** (`~/projects/obsidian-projects/synthesis`).

**What it was**:
- Local semantic search engine for Obsidian vaults
- Built with sentence-transformers (local embeddings)
- 5 model support (all-MiniLM-L6-v2, all-mpnet-base-v2, etc.)
- CLI-based: `uv run main.py search "query" --json`
- Already indexing **1,899 vault files** (entire vault, not just gleanings)

**What it provided**:
- Semantic search capability (the hard part already solved)
- Multi-model architecture (quality vs speed tradeoff)
- JSON output (perfect for building on top)
- Interest archaeology (`archaeology` command for temporal analysis)
- Production-ready, battle-tested code

**Key insight**:
> You didn't need to build semantic search. You needed to make it **accessible from mobile** and **useful for research workflows**.

**Synthesis was the engine. Temoa became the interface.**

---

## Timeline of Key Insights

### Pre-Temoa: The Old-Gleanings Failure (2024)

**System**: 2,771 lines of Python
**Approach**: Categorization + Static Index Generation + Web App
**Status**: Abandoned

**Architecture**:
- 15+ categories for organizing gleanings
- Complex state management system
- Static HTML index generation
- Separate workflow outside Obsidian
- Manual script runs to regenerate index

**The Problem It Tried to Solve**:
> "Saved links accumulate but are never surfaced"

**Why It Failed**:
```
Over-engineering kills adoption
  ↓
15 categories created friction ("which category?")
  ↓
Manual regeneration created delay
  ↓
Living outside Obsidian created workflow split
  ↓
User abandonment
```

**Key Quote from PROJECT-PROPOSAL.md (Nov 17, 2025)**:
> "The old-gleanings system (2,771 lines of Python) tried to solve this through categorization and static index generation. It failed because:
> - Over-engineered (15+ categories, state management, web app)
> - Created friction (manual script runs, regenerate index)
> - Lived outside Obsidian (separate workflow)
> - Optimized for browsing, not for research-time discovery"

**The Core Insight That Changed Everything**:
> **"You don't have an organization problem. You have a surfacing problem."**

---

## Phase 0-1: Foundation (Nov 17-18, 2025)

**Shift in Thinking**: From categorization to semantic search

**Key Decisions**:

### DEC-XXX: Individual Files vs Aggregation
- **Old approach**: Aggregate gleanings into categorized index
- **New approach**: Individual markdown files, one per gleaning
- **Rationale**:
  - Cleaner separation of concerns (daily notes = ephemeral, gleanings = permanent)
  - Better for semantic search (each gleaning is a discrete unit)
  - Easier to maintain and update individual gleanings

### DEC-XXX: MD5-Based IDs
- **Problem**: How to uniquely identify gleanings for deduplication?
- **Solution**: MD5 hash of normalized URL
- **Rationale**: Same URL = same gleaning (prevents duplicates)

**Scope Explicitly Out**:
From phase-0-1-foundation.md:
```
| ❌ Categorizing gleanings | old-gleanings proved this fails |
| ❌ Complex state management | Adds friction, kills adoption |
| ❌ Organizing knowledge into categories | 2,771 lines of complexity |
```

**The Lesson**:
> "Over-engineering kills adoption. Keep Temoa simple."

**What Was Preserved From Old-Gleanings**:
- Extraction regex patterns for links
- Understanding of gleaning formats in daily notes
- 505 gleanings in state file (Jan-Aug 2025) to migrate

**The Original Vision** (Nov 17, 2025):

From PROJECT-PROPOSAL.md:
> "Fast semantic search across **entire vault (1899+ files)**"
> "Surfaces gleanings when contextually relevant"

**Critical realization**: The vision was **never "search gleanings only"**—it was always **"search entire vault, with gleanings as the killer use case"**.

**Why gleanings were special**:
- Already filtered (you decided these were important)
- Timestamped (temporal context preserved)
- Atomic (one link per note, perfect for embeddings)
- Pre-structured knowledge (huge advantage over raw documents)

**The framing**:
- Gleanings were the **justification** for building Temoa
- Vault search was the **actual product**
- Mobile access was the **enabling constraint** (had to build server)

---

## Phase 2: Gleanings Implementation (Nov 18-19, 2025)

**Goal**: Make 505+ historical gleanings searchable, automate extraction

**Major Components Built**:

### 1. Extraction System (`scripts/extract_gleanings.py` - 319 lines)
**Challenge**: Parse gleanings from daily notes

**Format discovered in the wild**:
```markdown
## Gleanings

- [Title](URL) - Brief description
- [Title](URL)  [14:30]
> Description on next line
```

**Implementation**:
- Regex-based parsing of gleanings sections
- MD5-based gleaning IDs from URLs (deduplication)
- Frontmatter generation with title, URL, date, description
- Obsidian URI generation for deep linking

**Result**: Successfully extracted 6 gleanings from test-vault daily notes

### 2. Historical Migration (`scripts/migrate_old_gleanings.py` - 259 lines)
**Challenge**: Migrate 505 gleanings from old-gleanings JSON format

**Approach**:
- Parse old JSON state file
- Convert to individual markdown files
- Preserve dates, titles, descriptions, URLs
- Mark with `migrated_from: old-gleanings` frontmatter

**Result**: All 505 gleanings migrated successfully → **total 516 gleanings** in test-vault

**The Irony**: The old system's state file became its most valuable artifact—not the code, the data.

---

## Phase 2.5: Deployment & Real-World Usage (Nov 19-25, 2025)

**Milestone**: Gleanings in production, searchable from mobile

**Key Learning**: Gleanings work best as part of unified vault search, not as separate feature

**Automation Established**:
- Daily extraction runs (manual or cron)
- Automatic reindexing after extraction
- Seamless integration with Synthesis

**Then came the wake-up call** (Nov 22, 2025)...

---

## The Scope Shift: From Gleanings to Full Vault Search (Nov 22, 2025)

### The Wake-Up Call: Type Filtering (Commit b780e4e)

**User observation**:
> "the temoa web app filters daily notes. the cli search does not. is that right? I'd like to implement a mechanism that filters on the `type:` field."

**The problem discovered**:
- Search results **cluttered with daily notes**
- Daily notes are the **source** of gleanings (where links are saved)
- Gleanings are the **artifacts** (extracted, curated knowledge)
- Searching daily notes = finding fleeting context
- Searching gleanings = finding permanent knowledge

**The realization**:
```
Daily notes: Ephemeral source (excluded)
Gleanings: Permanent artifacts (searched)
```

**DEC-025: Default exclude_types=["daily"]**

**Rationale**:
> "Gleanings extracted from daily notes are the actual findings"

**Implementation** (Phase 2.5):
- Comprehensive type filtering system
- Frontmatter `type:` field parsing (string or YAML array)
- Inclusive (`--type`) and exclusive (`--exclude-type`) modes
- Multi-select UI dropdowns
- Default excludes `type: daily` to reduce noise

**The shift in thinking**:

**Before**: "How do I search my gleanings?"
**After**: "How do I search my vault and exclude the noise?"

### The Scope Explicitly Expands (Dec 2025)

**Entry 40 (chunking analysis)** made it official:

> **Phase 0-1 assumptions** (November 2025):
> - ✓ Temoa designed for **gleanings only**
> - ✓ Gleanings are small (500 chars)
> - ✓ No need to search full vault
>
> **Current reality** (December 2025):
> - ✗ Vault scope expanded to **full vault indexing (all content types)**
> - ✗ New use case: **Large document libraries** (books, articles, reference docs)
> - ✗ Files up to **9MB** in production use
> - ✗ **Daily notes excluded by default**, so indexed content is everything else

**Three vaults, three different use cases**:

| Vault | Indexed Content (daily excluded) | File Size Range | Primary Use |
|-------|----------------------------------|-----------------|-------------|
| **amoxtli** | Gleanings + writering/llmering | 500-10,000 bytes | Research + writing |
| **rodeo** | Work notes (type varies) | 1,000-10,000 bytes | Project notes |
| **1002** | Project Gutenberg books | 100KB-**9.1MB** | Reading library |

**Content type breakdown discovered**:
- **gleaning**: Extracted links (~500 chars) - ✅ Fully searchable
- **daily**: Daily notes, excluded by default - N/A
- **story**: Books, novels (100KB-9MB) - Required chunking
- **writering/llmering/article/reference**: Varies (500-50,000+ chars) - Mixed
- **note**: General notes - Mixed

**The evolution**:
```
Nov 17: "Search entire vault, surface gleanings"
    ↓
    Gleanings are the justification

Nov 22: "Daily notes clutter results, add type filtering"
    ↓
    Need to exclude SOURCE to find ARTIFACTS

Dec 2025: "Vault scope includes books, articles, all content types"
    ↓
    Full vault search with metadata-based filtering
```

**Gleanings' role transformed**:

From: **The product** (what you search for)
To: **One content type** (among story, article, writering, note, etc.)

**The pattern**:
> Real-world usage reveals true needs. You thought you were building gleaning search. You were actually building **vault search with metadata-based content filtering**. Gleanings were the gateway drug.

---

## Production Hardening: Gleanings Get Smarter (Dec 2025)

### Entry 34: URL Normalization (Dec 6-7, 2025)

**Problem Discovered During Real Usage**:
> GitHub gleanings had verbose, repetitive titles and descriptions

**Observed Pattern**:
```
Before normalization:
  title: "user/repo: A great tool for developers"
  description: "A great tool for developers. - user/repo"

After normalization:
  title: "user/repo"
  description: "A great tool for developers."
```

**Scale**: 776 GitHub gleanings out of 852 total (91% are GitHub!)

**Design Decision**:
- Normalization happens during extraction (new gleanings)
- Backfill script for existing gleanings
- Domain-specific normalizers (GitHub first, extensible for others)
- Backward compatible (non-GitHub gleanings unchanged)

**Key Architectural Choice**:
> Don't break non-GitHub gleanings. 637 gleanings unchanged (intentional).

**Result**:
- Production vault normalized (214 gleanings)
- GitHub repos: cleaner titles, no emojis, no redundant descriptions
- Other domains: backward compatible (unchanged)

### Entry 37: GitHub Enrichment (Dec 13-14, 2025)

**Problem Discovered**:
> GitHub gleanings were minimally useful—just scraped HTML titles with no visibility into repo language, popularity, topics, or archived status.

**Current State**: 266 GitHub gleanings that could be much more informative

**Solution**: Extend `maintain_gleanings.py` to fetch GitHub API metadata

**Architecture Decision**:
> Maintenance tool, not extraction pipeline. Enrichment is retroactive enhancement, not core extraction.

**Enrichment Added**:
```yaml
---
title: "pborenstein/temoa"
url: "https://github.com/pborenstein/temoa"
gleaning_id: "abc123..."
date: 2025-12-13
description: "Local semantic search server for Obsidian - vault-first research"
github:
  language: "Python"
  stars: 42
  topics: ["obsidian", "semantic-search", "fastapi"]
  archived: false
  fork: false
  pushed_at: "2025-12-13T15:30:00Z"
---

# pborenstein/temoa

Local semantic search server for Obsidian - vault-first research workflow

**Language**: Python | **Stars**: 42 | **Topics**: obsidian, semantic-search, fastapi

Last updated: 2025-12-13
```

**Impact**:
- 266 GitHub gleanings can be enriched (~18 minutes for all)
- Search results show language, popularity, and topics
- Archived/unmaintained repos are visible
- Last update timestamp helps judge freshness

**The Evolution**:
```
Old-gleanings: Category-based organization
    ↓
Phase 2: Individual files + semantic search
    ↓
Normalization: Clean up noisy metadata
    ↓
Enrichment: Add value through external APIs
```

---

## Key Evolution Patterns

### 1. From Static to Dynamic

**Old approach**: Pre-generate index, browse by category
**Current approach**: Search when needed, surface by relevance

### 2. From Organization to Discovery

**Old approach**: "Where should this go?" (categorization friction)
**Current approach**: "What's related to this?" (semantic similarity)

### 3. From Standalone to Integrated

**Old approach**: Separate gleanings system, separate workflow
**Current approach**: Gleanings are vault files, unified search

### 4. From Manual to Automated

**Old approach**: Manual script runs, regenerate index
**Current approach**: Automatic extraction, automatic reindexing, maintenance tools

### 5. From Simple to Smart (But Still Simple)

**Phase 2**: Extract title, URL, description → save as markdown
**Normalization**: Clean up domain-specific noise (GitHub)
**Enrichment**: Fetch external metadata (GitHub API)

**But**: Still just markdown files with frontmatter. No complex state, no database, no categories.

---

## Format Evolution

### In Daily Notes (Input)

**Original format** (discovered in Phase 0):
```markdown
## Gleanings

- [Title](URL) - Brief description
```

**Formats added** (discovered during real usage):
```markdown
# Format 2: Timestamp
- [Title](URL)  [14:30]
> Description on next line

# Format 3: Naked URL
- https://example.com/article

# Format 4: Bare URL
https://example.com/article

# Format 5: Multi-line descriptions
- [Title](URL)  [15:54]
> First paragraph
> - Bullet point 1
> - Bullet point 2
>
> Second paragraph
```

**The Pattern**: Discover formats in the wild → support them

### As Individual Files (Output)

**Phase 2** (basic):
```yaml
---
title: "Article Title"
url: "https://example.com/article"
gleaning_id: "abc123..."
date: 2025-11-19
description: "Brief description"
type: gleaning
---
```

**Normalization** (GitHub):
```yaml
---
title: "user/repo"  # Cleaned
description: "No emoji, no redundant repo name"  # Normalized
---
```

**Enrichment** (GitHub):
```yaml
---
title: "user/repo"
description: "Repo description"
github:
  language: "Python"
  stars: 42
  topics: ["tag1", "tag2"]
  archived: false
---
```

**The Pattern**: Start simple → add value based on usage

---

## Failed Experiments (What Didn't Work)

### 1. Categories (Old-Gleanings)
**Why it failed**:
- Friction ("which category?")
- Rigid structure doesn't match organic discovery
- Maintenance burden (categories drift over time)

**What replaced it**: Semantic search + tags in frontmatter (organic, flexible)

### 2. Static Index Generation (Old-Gleanings)
**Why it failed**:
- Manual regeneration = delay = friction
- Index is stale the moment it's generated

**What replaced it**: Real-time search with always-current embeddings

### 3. Separate Web App (Old-Gleanings)
**Why it failed**:
- Workflow split (Obsidian vs gleanings app)
- Duplicate effort (two systems to maintain)

**What replaced it**: Unified search UI, gleanings are just vault files

---

## Successful Patterns (What Worked)

### 1. Individual Files
- Each gleaning is a discrete unit
- Easy to edit, update, delete
- Semantic search works naturally
- No complex state to manage

### 2. MD5-Based IDs
- Deterministic from URL
- Deduplication is automatic
- No central registry needed

### 3. Frontmatter for Metadata
- Structured data (title, URL, date, description)
- Searchable content in body
- Obsidian-native format
- Easy to extend (github metadata, etc.)

### 4. Domain-Specific Intelligence
- GitHub normalization (91% of gleanings!)
- Extensible pattern for other domains
- Backward compatible (don't break existing)

### 5. Maintenance Tools
- Backfill scripts for retroactive improvements
- Status tracking (active/inactive/hidden)
- Link checking (dead link detection)
- Enrichment (fetch external metadata)

---

## The Meta-Lesson

**The complete arc from Synthesis to Temoa**:

```
2024: Synthesis built (vault semantic search engine)
  ↓
  Local embeddings, 1,899 files indexed, CLI-based

2024: Old-gleanings failed (2,771 lines, abandoned)
  ↓
  Over-engineering kills adoption

Nov 17, 2025: "You don't have an organization problem"
  ↓
  Insight: Surfacing > organizing

Nov 17, 2025: Temoa proposed
  ↓
  "Make Synthesis accessible from mobile"
  ↓
  Gleanings are the justification (killer use case)
  ↓
  Vault search is the actual product

Nov 18-19, 2025: Phase 1-2 implementation
  ↓
  FastAPI server wrapping Synthesis
  ↓
  Extract 505 gleanings, make searchable

Nov 22, 2025: Type filtering wake-up call
  ↓
  "Daily notes clutter results"
  ↓
  Realization: Need metadata-based filtering
  ↓
  Gleanings are ONE type among many

Dec 2025: Scope explicitly expands
  ↓
  Books (9MB files), articles, all content types
  ↓
  Full vault search with smart filtering

Present: Three vaults, multiple content types
  ↓
  900+ gleanings (just one part of the system)
  ↓
  Full semantic vault search from mobile (<2s)
```

**The pattern that works**:
1. **Build on existing foundations**: Synthesis already worked
2. **Start simple**: FastAPI wrapper, individual files, basic extraction
3. **Use in production**: Discover real patterns (type filtering, normalization)
4. **Add intelligence**: Normalize, enrich, enhance based on usage
5. **Stay flexible**: No rigid structure, organic growth
6. **Let scope emerge**: Gleanings → full vault search

**The pattern that fails**:
1. **Build from scratch**: Ignore existing tools (Synthesis was already there!)
2. **Design upfront**: 15 categories, complex state
3. **Build infrastructure**: Web app, regeneration scripts
4. **Impose structure**: Force content into predefined categories
5. **Resist change**: "This is a gleanings tool" (scope rigidity)
6. **Abandon**: Friction > value

---

## Current State (2026-01-04)

> Snapshot as of 2026-01-04, kept as written. See [Current State (2026-11-28)](#current-state-2026-11-28) for the present.

**System Architecture**:
- **Foundation**: Synthesis (local semantic search engine)
- **Interface**: Temoa (FastAPI server + web UI)
- **Integration**: Direct Python imports (10x faster than subprocess)
- **Deployment**: macOS launchd service, Tailscale network access

**Content Scope**:
- **Three vaults**: amoxtli (research), rodeo (work), 1002 (books)
- **Multiple content types**: gleaning, story, article, writering, llmering, note
- **Daily notes excluded** by default (type filtering)
- **900+ gleanings** (one content type among many)
- **Adaptive chunking** for large files (9MB books fully searchable)

**Gleanings Specifically**:
- **Format support**: 5 input formats recognized
- **Normalization**: GitHub domain-specific (91% of gleanings)
- **Enrichment**: GitHub API metadata (266 repos with stars, language, topics)
- **Maintenance**: Automated extraction, link checking, status tracking
- **Integration**: Part of unified vault search (not standalone system)

**Search Quality**:
- Hybrid search (BM25 + semantic with RRF fusion)
- Tag boosting (5x multiplier for frontmatter tags)
- Cross-encoder re-ranking (20-30% precision improvement)
- Time-aware scoring (recent work boosted)
- Type filtering (exclude daily, include specific types)
- Search profiles (repos, recent, deep, keywords, default)

**Performance**:
- **Mobile**: <2s response time from phone
- **Incremental reindexing**: 30x faster (5s vs 159s)
- **Multi-vault**: LRU cache (3 vaults, ~1.5GB RAM)

**What's working**:
- Vault-first research workflow adopted
- Gleanings surfacing when relevant (not as separate feature)
- Books, articles, notes all searchable
- Low friction (faster than googling)
- No categories, no complexity, no manual indexing

**What's evolved**:
- From: 2,771 lines of abandoned Python (old-gleanings)
- To: ~500 lines of extraction + maintenance + FastAPI wrapper
- From: "Search my gleanings"
- To: "Search my vault, filter by metadata"
- From: "Gleanings are the product"
- To: "Gleanings are one content type in full vault search"

---

## Future Directions

> As seen on 2026-01-04. What became of each is in [Part 2](#what-became-of-the-2026-01-future-directions).

### Short-term
- More domain-specific normalizers (YouTube, arXiv, etc.)
- Smart enrichment (fetch metadata for high-value domains)
- Dead link detection and cleanup

### Medium-term
- Temporal analysis (interest archaeology via `synthesis archaeology`)
- Citation graphs (which gleanings reference each other)
- Automatic topic clustering (no categories, but emergent themes)

### Long-term (Phase 4+)
- LLM-generated summaries for long articles
- Automatic tagging based on content analysis
- Cross-vault gleaning discovery (find related across projects)

---

# Part 2: The App, the Shedding, and the Agents (2026)

In 2026 Temoa grew into a full web app, cut itself back to a search engine, and ended up with LLM agents as its only users.

| Period | Era | Releases | Chronicle |
|:-------|:----|:---------|:----------|
| Jan – Mar 2026 | The workbench: harness, explorer, graph, filters | v1.0.0 (2026-03-28) | Entries 46-90, `archive/chronicles-v1/` |
| Apr 2026 | Research and doubt | v1.1.0 (2026-04-18), last with UI | Entries 91-95 |
| May – Jul 2026 | v2.0: the second shedding | v2.0.0 (2026-06-07), v2.1.0 (2026-07-04) | Entries 96-103 |
| Jul – Oct 2026 | Fallow: other projects, the log fills | none | none |
| Oct – Nov 2026 | Agents become the users | v2.2.0 (2026-10-22), v2.3.0 (2026-11-28) | Entries 104-119 |

---

## The Workbench (Jan – Mar 2026)

**Shift in thinking**: from "search my vault" to "see how search works on my vault".

What was built, in order:

- **Hardening** (Entries 46-49, Jan 5-6): code review, test infrastructure, performance, error handling
- **Search Harness and Pipeline Viewer** (Entries 50-53, Jan 15-21): a UI for changing scoring weights live and stepping through each pipeline stage
- **Unified Explorer** (Entries 54-56, Jan 23-25): search, harness and inspector merged into one interface
- **Graph exploration** (Entries 57-63, Jan 25-27): `VaultGraph` on obsidiantools, "similar by topic", cached graph builds
- **Search profiles removed** (Entry 64, Jan 27): `repos`, `recent`, `deep` and `keywords` dropped in favor of explicit options
- **Obsidian-style filtering** (Entries 65-80, Feb 1-8): filter syntax parser, pre- and post-fetch filters (DEC-097), a single live slider (DEC-102)
- **Correctness** (Entries 81-84, Feb 21-22): double vault scan in reindex, the CODEX-SPEAKS P0/P1 bugs, and "skipped tests are not tests"
- **Gleaning extractor fixes** (Entries 85-89, Mar 15-17): GitHub title fetch, full re-extraction, reindex metadata, chunking UX
- **Modern launchd service** (Entry 90, Mar 28), then v1.0.0

### The Gleanings Rethink (Feb 6, 2026)

Filtering work exposed problems with gleanings themselves (`archive/chronicles-v1/gleanings-rethink-2026-02.md`):

- The GitHub template captured what a repo says about itself, not why it was saved
- Pre-fetch filters (what to retrieve) and post-fetch filters (what to show) were different things mixed together

Normalization (Entry 34) and enrichment (Entry 37) had cleaned up GitHub gleanings without answering "why did I save this?" Gleaning work continued in Temoa for another month, but the rethink was the first sign that gleanings were a separate concern.

### The Irony

By spring, `server.py` had reached **2,671 lines**. Old-gleanings, the system whose failure started this whole story, was **2,771 lines**. Temoa had avoided categories, but it was now a search engine, a gleaning extractor, a link maintainer, a graph explorer and a web UI all in one, which is the shape old-gleanings had when it was abandoned.

---

## Research and Doubt (Apr 2026)

Entries 91-95 looked outward:

- **qmd** (tobi/qmd): the same BM25 + semantic + cross-encoder pipeline in TypeScript, 17k stars within months. Its position-aware score blending went into the research notes
- **Karpathy's LLM Wiki**: the vault as a wiki that keeps building on itself, with Temoa as its search layer
- **Miyo** (Obsidian Copilot's sidecar): hybrid search behind a license, needing a remote URL on mobile, which is what Temoa already provided
- **Claude Code Remote Control**: a way to reach the vault from the phone through Claude, with no Temoa UI involved

The last remote `/search` over Tailscale was on **2026-04-17** (found later, Entry 106). After that date the phone never called Temoa again, though nobody noticed until October.

Smaller work: cron-friendly `--log-format` output, and graph rebuilds moved out of `reindex` into `temoa build-graph` (they took about 80 s and only the UI used them). v1.1.0 was tagged 2026-04-18 as the last version with the UI, gleanings and graph.

---

## v2.0: The Second Shedding (May – Jul 2026)

### DEC-098: Strip to a Pure Search API (May 30)

| Removed | Went to |
|:--------|:--------|
| Web UI: search, manage, harness, inspector, pipeline viewer | Nowhere (a UI "may come back later") |
| Gleaning extraction, normalization, enrichment, link checking | **pixquitl**, created the same day |
| `VaultGraph`, obsidiantools | Deleted |

- `server.py` went from 2,671 to 430 lines; the CLI went from 1,242 to about 450 lines with 8 commands
- New `pipeline.py`: composable stages (`ScoreFilter`, `StatusFilter`, `QueryFilter`, `Rerank`, `TimeBoost`, `Limit`)
- Type filtering was dropped with the gleaning commands, then restored within the day (Entry 97): the vault's `temoa-search` skill depended on `--type gleaning` and `--exclude-type daily`. Type is a frontmatter field, not a gleaning feature

**Gleanings' role changed again**:

```
Nov 2025:  The justification for building Temoa
Dec 2025:  One content type among many
May 2026:  Not Temoa's concern at all; pixquitl owns the lifecycle,
           and "gleaning" survives in Temoa only as a type value to filter on
```

### Measurement Begins (Jun 8)

Every search started being logged to `.temoa/search_log.db` (Entry 101): query, mode, timing, scores, and the path and score of each result. Nothing used the log for months, but it was the data the search-quality work in November ran on.

### The Foundation Absorbed (Jul 4)

- **DEC-103**: v1 chronicles archived; docs track the pure search engine
- **DEC-104**: Synthesis, the engine Part 1 began with, was folded into `src/temoa/engine/`. Temoa had been importing it through a `sys.path` hack from a vendored copy. The 8 modules in use moved in; about 40 files (standalone CLI, visualizer, its own docs and dependencies) were deleted

"Synthesis was the engine, Temoa became the interface" no longer applied: the engine was now inside Temoa.

---

## Fallow (Jul – Oct 2026)

From July 6 to October 22, about three and a half months, the temoa repo has no commits. The project heatmap shows the gap: almost nothing from mid-July through September.

Work went to other projects. Temoa kept running: agents searched through the CLI, cron reindexed hourly, and every search went into the log started on June 8. That was deliberate: let real search results accumulate, then come back with data instead of guesses. The log gained 198 searches during the gap.

When work resumed on October 22, the first thing done was to read that log and the Claude Code transcripts behind it. That reading produced the search-quality plan, the finding that agents check Temoa's results with grep, and the finding that nothing had called the server since April.

---

## Agents Become the Users (Oct – Nov 2026)

### Nobody Calls the Server (Oct 22)

The search-quality plan (Entry 104) started from the transcripts. Of 24 agent searches, **18 were followed by grep or find within three tool calls**. Agents were checking Temoa's work, and what they did next (opened a result, or grepped and found what Temoa missed) showed whether the search had worked. That signal was being thrown away.

The same day (Entry 106) a check of the server's callers found that, apart from test runs and smoke tests, nothing had called it since April. Every real search came through the CLI from Claude Code, and each call spent about 4.7 s loading models.

### The Server Gets a New Job (Nov 27-28)

| Decision | What it settled |
|:---------|:----------------|
| DEC-105 | The server is a warm cache for the CLI. The CLI asks it first and falls back to searching in-process |
| DEC-106 | The CLI uses the server only when both run the same code (fingerprint header, 409 on mismatch) |
| DEC-107 | The cross-encoder reads note text, and the index is chunked |

- `search_core.run_search()` is the one search path, shared by CLI and server
- Served search took 0.4-0.7 s instead of 4.5 s
- The server built for a phone now serves agents on the same machine; it still listens on the network

### Docs and Code Catch Up (Nov 28)

- Docs rewritten for agents: new `CLI.md`; README, ARCHITECTURE, DEPLOYMENT and SEARCH-MECHANISMS rewritten (DEPLOYMENT 791 → about 150 lines, SEARCH-MECHANISMS 1,233 → about 250)
- Removed: CORS, `temoa archaeology` (the "interest archaeology" Part 1 listed as a Synthesis inheritance), and other UI leftovers
- Found while documenting: the time boost re-sorted results after the cross-encoder, so the reranker picked which notes survived but not their order. Fixed (Entry 112)
- Found: daily notes had not been excluded by default for some time; the key that excluded them was dead. Part 1's DEC-025 had quietly lapsed. The docs and skill now say daily notes are included

### Measuring Search (Nov 28)

The search-quality plan ran in phases:

| Phase | Built |
|:------|:------|
| 0 | Transcript harvester: candidate judgments from what agents did after each search |
| 1 | Search identity: `caller`, `session`, `served_by`, a printed `[search N]` id |
| 2 | `temoa judge`: used, irrelevant, missed |
| 3 | `temoa eval`: replays judged searches, reports recall@10, MRR, flood rate |

The first eval reversed a change made the same day: a candidate pool of 100 (Entry 113), based on one example, measured no better than `limit × 3` and was reverted (Entry 117).

The miss analysis (Entry 118) traced every relevant note through the pipeline and found that **the cross-encoder had never read the notes**. Semantic results carry no content, so the reranker scored title and path only. Letting it read title, description and the first 1,000 characters raised semantic MRR from 0.306 to 0.431. The same analysis found that incremental reindex had been dropping chunking, since only a CLI flag turned it on and cron didn't pass it.

Both settings were turned on for amoxtli (Entry 119), and fixing reindex for chunked notes turned up 79 notes with stale chunks in the old index. v2.3.0 was tagged 2026-11-28.

---

## What Became of the 2026-01 Future Directions

| Direction (2026-01-04) | Outcome |
|:-----------------------|:--------|
| More domain normalizers, smart enrichment, dead link detection | Moved to pixquitl with the rest of the gleaning lifecycle (May 2026) |
| Temporal analysis via `synthesis archaeology` | Fixed in July, removed in November; nothing used it |
| Citation graphs | Graph code removed in v2.0 |
| Automatic topic clustering | Not built in Temoa; the vault's zeitgeist snapshots do something similar (`ZEITGEIST-INTEGRATION.md`) |
| LLM summaries, automatic tagging | Not built |
| Cross-vault discovery | Not built; three vaults are still configured, searched one at a time |

---

## The Arc, Continued

```
Jan 2026: Temoa as workbench
  ↓
  Harness, explorer, graph, filters; server.py reaches 2,671 lines
  ↓
Feb 2026: Gleanings rethink
  ↓
  Gleanings are a separate concern
  ↓
Apr 17, 2026: Last search from the phone
  ↓
  Claude Code Remote Control reaches the vault without Temoa's UI
  ↓
May 30, 2026: v2.0 rebuild (DEC-098)
  ↓
  UI, gleanings, graph removed; pixquitl born
  ↓
Jul 4, 2026: Synthesis folded in (DEC-104)
  ↓
  The foundation becomes a package
  ↓
Jul – Oct 2026: Fallow
  ↓
  Other projects; 198 searches accumulate in the log
  ↓
Oct 22, 2026: Agents are the only callers
  ↓
  18 of 24 agent searches followed by grep
  ↓
Nov 27-28, 2026: Warm server, one search path, judgments, eval
  ↓
  Cross-encoder finally reads the notes (DEC-107)
```

---

## Current State (2026-11-28)

**Users**: LLM agents only, mostly Claude Code sessions in the vault using the `temoa-search` skill. Philip searches through Claude. There is no web UI.

**Architecture**:

- **Engine**: `src/temoa/engine/` (former Synthesis): sentence-transformer embeddings, vault reader, chunking
- **Search**: `search_core.run_search()`, one path for CLI and server; composable post-retrieval pipeline
- **Server**: launchd service, a warm cache for the CLI, listening on `0.0.0.0`
- **CLI**: `temoa search` asks the server and falls back to searching in-process; `temoa judge` and `temoa eval` measure quality
- **Code**: about 6,900 lines of Python in `src/temoa/` (server.py 410, cli.py 906)

**Content**:

- Three vaults configured (amoxtli, rodeo, 1002); amoxtli is the one in daily use
- amoxtli index: 31,915 entries, chunked; incremental reindex hourly from cron (cahuitl)
- Daily notes included; agents exclude them with `--exclude-type daily` when they want
- Gleanings: a frontmatter type, managed by pixquitl

**Search quality**:

- Hybrid (BM25 + semantic, RRF), cross-encoder reading note content, time boost on the cross-encoder score
- Every search logged with caller, session and server; 24 judged searches as of this writing
- Semantic beats hybrid on the current judgments; hybrid advice waits on more judgments

**Performance**: served search about 0.7 s semantic, 1.5 s hybrid; in-process fallback about 4.5 s.

**What evolved since 2026-01**:

- From: a web app for a person on a phone
- To: a CLI and warm server for agents
- From: Synthesis as a vendored foundation
- To: Synthesis as `temoa.engine`
- From: gleanings as Temoa's first content type
- To: gleanings as pixquitl's job
- From: ranking tuned by feel in the harness
- To: ranking measured against judgments from agents' own behavior

---

## Key Documents

**Original vision**: `docs/archive/original-planning/PROJECT-PROPOSAL.md`
**Phase 2 implementation**: `docs/archive/chronicles-v1/phase-2-gleanings.md`
**Normalization**: `docs/archive/chronicles-v1/production-hardening.md` (Entry 34)
**Enrichment**: `docs/archive/chronicles-v1/production-hardening.md` (Entry 37)
**Gleaning history**: `docs/archive/gleanings-history.md` (gleaning lifecycle now lives in pixquitl)
**Workbench era**: `docs/archive/chronicles-v1/experimentation-harness.md` (Entries 50-90)
**Gleanings rethink**: `docs/archive/chronicles-v1/gleanings-rethink-2026-02.md`
**v2.0 onward**: `docs/chronicles/v2-pure-search.md` (Entries 91+)
**Agent-first shift**: `docs/MODERNIZATION.md`, DEC-105, DEC-106
**Search quality**: `docs/SEARCH-QUALITY-PLAN.md`, `docs/MISS-ANALYSIS.md`, DEC-107

---

## Lessons for Future Projects

**1. Build on existing foundations**
- Synthesis already worked (1,899 files indexed)
- Don't rebuild what exists—wrap it, extend it, make it accessible
- "Make Synthesis mobile-accessible" > "Build semantic search from scratch"

**2. Let the justification evolve into the product**
- Started: "Build this for gleanings" (justification)
- Became: "Full vault search with filtering" (actual product)
- Gleanings were the gateway drug, not the endgame

**3. Organization is not the problem**
- Old-gleanings: 2,771 lines organizing
- Temoa: ~500 lines surfacing
- Surfacing > organizing

**4. Complexity kills adoption**
- 15 categories = friction
- Simple files + smart search = adoption
- Metadata-based filtering > rigid structure

**5. Real usage reveals true needs**
- Type filtering: Discovered daily notes were noise (not predicted)
- GitHub normalization: 91% of gleanings (scale surprise)
- Scope expansion: Books, articles (use cases emerged)
- You can't design this upfront—you discover it

**6. Start simple, add intelligence**
- Phase 1: FastAPI wrapper around Synthesis
- Phase 2: Extract gleanings → save as files
- Phase 2.5: Type filtering (exclude daily)
- Production: Normalization → enrichment → chunking
- Each step additive, based on real usage

**7. The code you don't write is the code you don't maintain**
- No categories, no state management, no custom indexes
- Just files, frontmatter, and Synthesis
- Wrapper code < 2,000 lines total
- Simplicity scales

**8. Scope rigidity kills evolution**
- If Temoa stayed "gleanings only": Books wouldn't work
- If no type filtering: Daily notes would clutter results
- If no normalization: GitHub gleanings stay noisy
- Flexibility to evolve > adherence to original vision

### Added 2026-11-28

**9. The old failure can grow back inside the success**
- Old-gleanings: 2,771 lines, abandoned
- Temoa's `server.py` in spring 2026: 2,671 lines, doing five jobs
- Avoiding categories didn't prevent over-engineering; removing whole features in v2.0 did

**10. The interface follows the user**
- Built for a person on a phone; the last phone search was 2026-04-17
- Agents became the users without anyone deciding it
- The logs showed the change months before the docs did

**11. Infrastructure can outlive its purpose and get a new one**
- The server outlived its UI and sat idle for months
- It came back as a warm cache: same process, new job

**12. Measure before tuning**
- Until November 2026, ranking was tuned by feel and by example
- The first eval reverted a change made that morning
- The first miss analysis found the cross-encoder had never read the notes

**13. Defaults lapse silently**
- Excluding daily notes by default (DEC-025) stopped working when its config key went dead
- Chunking never ran in incremental reindex because only a CLI flag turned it on
- Both were found by writing docs and tracing misses, not by tests

---

**Created**: 2026-01-04
**Updated**: 2026-11-28 (Part 2: the 2026 arc, Entries 46-119)
**Author**: Traced from git history, chronicles, and documentation
**Type**: Knowledge Archaeology - Origins Chronicle
**Purpose**: Preserve the complete arc from Synthesis → Old-Gleanings failure → Temoa → Full vault search

**The complete story**:
- How Synthesis provided the foundation
- How old-gleanings' failure taught "surfacing > organizing"
- How gleanings justified building Temoa
- How real usage revealed the true need (full vault search with metadata filtering)
- How scope flexibility enabled evolution
- How Temoa grew into the over-built shape it started by rejecting, then shed it (v2.0)
- How its users changed from a person on a phone to agents, and the server found a new job
- How search quality became something measured

**Related Documents**:
- KNOWLEDGE-ARCHAEOLOGY.md - The pattern at multiple scales
- docs/archive/gleanings-history.md - Gleaning system chronology (lifecycle now in pixquitl)
- docs/archive/chronicles-v1/ + docs/chronicles/ - Implementation timeline
- docs/archive/original-planning/PROJECT-PROPOSAL.md - First vision
- ~/projects/obsidian-projects/synthesis - The foundation (folded into `src/temoa/engine/` 2026-07-04)
- ~/projects/nahuatl-PROJECTS/pixquitl - Gleaning lifecycle since 2026-05-30
