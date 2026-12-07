# DECISIONS.md - Architectural Decision Registry

> **Purpose**: Centralized registry of all significant architectural and design decisions made during Temoa development.
>
> **Format**: Each decision has a unique number (DEC-XXX), title, summary, and link to the chronicle entry where it was discussed.
>
> **For LLMs/Contributors**: Follow the governance process below when adding new decisions.

**Last Updated**: 2026-02-07
**Total Decisions**: 97 (DEC-001 through DEC-102, with historical gaps documented)

---

## Decision Governance Process

### When to Record a Decision

Record a decision when you make a choice that:
- Affects system architecture or behavior
- Has alternatives that were explicitly rejected
- Future developers might question ("why did we do it this way?")
- Sets a pattern or precedent for future work
- Involves a trade-off between competing concerns

### How to Add a New Decision

**Step 1: Find the next decision number**
- Check the table below for the last DEC-XXX number
- Increment by 1 (e.g., if last is DEC-100, use DEC-101)

**Step 2: Document in chronicle entry**
```markdown
### Key Decisions

**DEC-XXX: Short Title**
- **Rationale**: Why this decision was made
- **Alternative**: What we didn't choose and why
- **Impact**: What this affects (code, UX, performance, etc.)
- **Trade-offs**: What we gain vs. what we lose
```

**Step 3: Add to this table**
- Add row to the table below with format: `| DEC-XXX: Title | Entry# | One-line summary |`
- Keep table sorted by decision number
- Commit both chronicle file AND this DECISIONS.md file together

**Step 4: Reference in code (optional)**
```python
# DEC-042: Search is primary, vault is infrequent
# Vault selector moved to bottom of page for mobile UX
vault_selector_position = "bottom"
```

### Validation

Before committing, run:
```bash
# Future: Add validation script
./scripts/validate_decisions.sh
```

This checks for:
- Duplicate decision numbers
- Decisions in chronicles but not in this table
- Gaps in numbering sequence

---

## Historical Notes

**Decision number gaps exist** (particularly DEC-002 through DEC-012):
- Early development didn't use formal decision tracking
- Some decisions were documented in chronicle entries but not added to the table
- Duplicates were resolved by assigning new numbers (DEC-085+)
- This is intentional and preserved for historical continuity

**Format evolved over time**:
- Early: Decisions embedded in entries without formal numbers
- Phase 2+: Formal DEC-XXX numbering introduced
- Phase 3: Decision table created in CHRONICLES.md
- Production: Moved to dedicated DECISIONS.md (this file)

---

## Decision Registry

| Decision | Entry | Summary |
|----------|-------|---------|
| DEC-001: Project name (Temoa) | 6 | Named after Nahuatl "to seek" |
| DEC-002: Why No Chunking? (Phase 0-1) | 5 | Gleanings are small (<500 chars), no chunking needed [superseded by DEC-085 for large docs] |
| DEC-003: Why No Caching Initially? | 5 | Synthesis fast enough without caching, avoid premature optimization |
| DEC-004: Vault Format Agnosticism | 2 | Scripts use relative paths or `$SCRIPT_DIR`, no hardcoded paths |
| DEC-005: Vector Database Storage Location | 2 | Use pathlib methods, not string manipulation for paths |
| DEC-006: Obsidian Sync Exclusion | 2 | Generated artifacts go in .gitignore, don't sync to mobile |
| DEC-007: Network Security Model | 2 | Trust Tailscale network, no auth/HTTPS in Phase 1 |
| DEC-008: Configuration Over Convention | 2 | All paths/locations in config.json, easy to change decisions |
| DEC-009: Direct imports over subprocess | 4, 6 | 10x faster searches, model loaded once at startup |
| DEC-010: Gleanings output location | 9 | Individual files in L/Gleanings/ directory |
| DEC-011: Reindex force default | 9 | Reindex defaults to incremental (force=False) |
| DEC-012: Keep Synthesis for Phase 1-2 | 5 | Synthesis is production-ready, don't modify, evaluate for Phase 3 |
| DEC-013: Modern FastAPI lifespan | 6 | Better resource management, replaces deprecated event handlers |
| DEC-014: Rename from Ixpantilia | 6 | Simpler, more memorable name |
| DEC-015: Split implementation docs | 6 | Clearer phase tracking, separate files per phase |
| DEC-016: Three-status model | 13 | active/inactive/hidden for gleanings |
| DEC-017: Auto-restore inactive gleanings | 13 | Links that come back to life are restored automatically |
| DEC-018: Reason in frontmatter | 13 | Store status change reason in both frontmatter and status file |
| DEC-019: Click CLI over custom parsing | 8 | Familiar UX pattern, comprehensive help text |
| DEC-020: Separate `index` vs `reindex` | 8 | Clear intent, index=full rebuild, reindex=incremental |
| DEC-021: Postel's Law for Gleanings | 10 | Be liberal in input, conservative in output |
| DEC-022: Title fetching for naked URLs | 10 | Fetch web titles for completeness when URL has no markdown title |
| DEC-023: Case-sensitive pattern matching | 10 | Only search Daily/Journal (capital-case), not daily/journal |
| DEC-024: Themes by Period feature | 14 | Document for future, focus on present search quality |
| DEC-025: Default exclude daily type | 15 | Reduce noise in search results, daily notes rarely relevant |
| DEC-026: Hybrid search for daily notes | 15 | Daily notes work better with BM25+semantic than pure semantic |
| DEC-027: Compact collapsible results | 17 | Default collapsed, expand on demand to save mobile space |
| DEC-028: Centralized state management | 17 | Versioned localStorage, race condition prevention |
| DEC-029: Safe DOM manipulation | 17 | Replace innerHTML with createElement (XSS protection) |
| DEC-030: Barber pole progress indicator | 18 | Classic macOS-style indeterminate progress for long operations |
| DEC-031: Confirmation dialog for reindex | 18 | Prevent accidental expensive operations |
| DEC-032: Checkboxes below button | 18 | Action first, options second (natural visual hierarchy) |
| DEC-033: Modification time for change detection | 19 | Fast, already tracked (vs content hash which requires I/O) |
| DEC-034: Rebuild BM25 fully (not incremental) | 19 | BM25 fast (<5s), merging adds complexity |
| DEC-035: DELETE→UPDATE→APPEND merge order | 19 | Immutable order to avoid index corruption |
| DEC-036: Multi-vault storage strategy | 20 | Auto-derive as vault/.temoa/ (co-location with data) |
| DEC-037: Validation before operations | 20 | Fail early with clear error, require --force override |
| DEC-038: Auto-migration of old indexes | 20 | Seamless upgrade, no user action required |
| DEC-039: Clean dropdown, info in badges | 21 | Vault selector clean (just names), metadata in badges |
| DEC-040: State priority | 21 | URL param > localStorage > default vault |
| DEC-041: Removed Status link from footer | 21 | Footer clutter, /health endpoint rarely needed by users |
| DEC-042: Search is primary, vault is infrequent | 22 | Move vault selector to bottom (search is primary action) |
| DEC-043: Common settings above the fold | 22 | Move hybrid checkbox outside Options (frequent use) |
| DEC-044: Inline search button for mobile | 22 | Button inside search box (visible with keyboard up) |
| DEC-045: Actions first on management page | 22 | Reorder sections (actions > stats, most important first) |
| DEC-046: Replace gear icon with text | 22 | "Manage" text aligned right (clearer navigation intent) |
| DEC-047: Lifespan over module-level init | 23 | Use FastAPI lifespan for initialization (testability, best practice) |
| DEC-048: Keep Synthesis sys.path usage | 23 | Isolate to helper method (bundled dependency, simpler than importlib) |
| DEC-049: App state pattern for dependencies | 23 | Store in app.state, extract in endpoints (simpler than Depends()) |
| DEC-050: Scripts as package | 23 | Move to src/temoa/scripts/ (proper structure, no sys.path hacks) |
| DEC-051: Modification time for incremental extraction | 24 | Use st_mtime for change detection (fast, already tracked) |
| DEC-052: Incremental by default for auto-reindex | 24 | Auto-reindex uses force=False (30x speedup, 5s vs 2min) |
| DEC-053: Use uvicorn.config.LOGGING_CONFIG | 25 | Modify uvicorn's config, don't replace it (proven pattern from apantli) |
| DEC-054: Enable re-ranking by default | 26 | Re-ranking on by default (significant quality gain for 200ms cost) |
| DEC-055: Re-rank top 100 candidates | 26 | Balance between recall and speed (100 pairs @ 2ms = 200ms) |
| DEC-056: Use ms-marco-MiniLM-L-6-v2 model | 26 | Fast (~2ms/pair), accurate (MS MARCO trained), proven in production |
| DEC-057: TF-IDF over LLM-based expansion | 27 | Fast (~50ms), no external APIs, deterministic, proven technique |
| DEC-058: Expand only short queries (<3 words) | 27 | Short queries benefit most, saves latency, simple rule |
| DEC-059: Show expanded query to user | 27 | Transparency builds trust, educational, allows refinement |
| DEC-060: Exponential decay (not linear) | 27 | Natural, intuitive half-life parameter, smooth gradient |
| DEC-061: Default half-life of 90 days | 27 | Matches common vault patterns, configurable per-user |
| DEC-062: Apply boost before re-ranking | 27 | Combines recency with relevance, clean separation of concerns |
| DEC-063: Comprehensive search documentation | 28 | Document all mechanisms, rationale, and performance (SEARCH-MECHANISMS.md) |
| DEC-064: Archive completed implementation plans | 28 | Clean docs/ after phase completion, preserve in archive/ |
| DEC-065: Navigation README for docs/ | 28 | Index all documentation (docs/README.md for discovery) |
| DEC-066: Cache-first for UI, network-first for API | 29 | Service worker uses different strategies per resource type |
| DEC-067: rsvg-convert over ImageMagick | 29 | Proper Unicode emoji rendering in PNG icons |
| DEC-068: Standalone display mode for PWA | 29 | Launches without browser chrome (native app feel) |
| DEC-069: Version 0.4.0 → 0.5.0 | 29 | Minor bump for PWA (significant new capability) |
| DEC-070: Checkbox organization by frequency | 30 | Hybrid at top, quality toggles in Options (2x2 grid) |
| DEC-071: Search history max 10 items | 31 | Balance utility and UI clutter (browser pattern) |
| DEC-072: Show history only when input empty | 31 | Don't interfere with typing/autocomplete |
| DEC-073: GitHub-style `/` shortcut | 31 | Familiar pattern, selects text for replacement |
| DEC-074: Query persists after search | 31 | User feedback - query disappearing was annoying |
| DEC-075: Query expansion opt-in | 33 | Real-world usage: short queries often names, not topics |
| DEC-076: JavaScript state is single source of truth | 34 | Per-vault filter preferences, eliminate HTML/JS sync bugs |
| DEC-077: Sanitize at endpoint level | 35 | Vault data unchanged on disk, only JSON output affected |
| DEC-078: Use replacement character | 35 | Preserves text length/structure (� instead of drop/skip) |
| DEC-079: Recursive sanitization | 35 | Catches surrogates in all nested structures |
| DEC-080: Follow proven patterns exactly | 36 | When modeling on existing pattern, copy exactly unless blocking issue |
| DEC-081: Registry pattern for URL normalization | 37 | Extensible, testable, single responsibility |
| DEC-082: Comprehensive emoji removal | 37 | Clean text for search, Unicode regex all ranges |
| DEC-083: Backward compatible pass-through | 37 | Don't break non-GitHub gleanings |
| DEC-084: Two-phase approach (extract + backfill) | 37 | Don't require re-extraction of all gleanings |
| DEC-085: Chunking required for large documents | 40 | Adaptive chunking for files >4K chars (deferred to Phase 4) |
| DEC-086: Enrich via maintenance, not extraction | 44 | Keep extraction fast, enrichment optional |
| DEC-087: Require GITHUB_TOKEN | 44 | 5000 req/hour authenticated vs 60 unauthenticated |
| DEC-088: Preserve "user/repo: Description" format | 44 | More informative than bare user/repo |
| DEC-089: Topics as JSON array/YAML list | 44 | Structured data for filtering |
| DEC-090: Only enrich missing data | 44 | Idempotent, skip if github_stars exists |
| DEC-091: README excerpt max 500 chars | 44 | ~2-3 sentences, fits search preview |
| DEC-092: obsidiantools for graph analysis | 58 | **SUPERSEDED** — VaultGraph removed in v2.0 rebuild |
| DEC-093: Two layers of relatedness | 57-58 | **SUPERSEDED** — Inspector/graph removed in v2.0 rebuild |
| DEC-094: Lazy graph loading per vault | 58 | **SUPERSEDED** — VaultGraph removed in v2.0 rebuild |
| DEC-095: Remove search profiles feature | 64 | Unused abstraction; direct query params sufficient |
| DEC-096: Obsidian-compatible filter parser | 70 | Lexer+parser with AST for property syntax, boolean operators, grouping |
| DEC-097: Two-phase filtering architecture | 73-74 | Query Filter (server pre-filtering) + Results Filter (client post-filtering) |
| DEC-098: v2.0 rebuild — strip to pure search API | 96-97 | Remove UI/gleanings/graph; extract gleaning lifecycle to pixquitl |

---

## Deprecated/Superseded Decisions

These decisions were made during development but later superseded by refined approaches:

| Old Number | New Number | Reason |
|------------|------------|--------|
| DEC-010 (No Caching) | DEC-003 | Duplicate with different meaning, consolidated |
| DEC-011 (FastAPI) | DEC-013 | Superseded by lifespan pattern decision |
| DEC-012 (Synthesis Through Phase 2) | - | Decision revisited and extended, original preserved |
| DEC-016 (Individual Files) | DEC-016 (Three-Status) | Number reused, original less significant |
| DEC-017 (MD5 IDs) | DEC-017 (Auto-Restore) | Number reused, original implementation detail |
| DEC-018 (State Tracking) | DEC-018 (Reason in Frontmatter) | Evolved, both preserved |
| DEC-021 (Pause Phase 3) | DEC-021 (Postel's Law) | Number reused, Postel's Law more enduring |
| DEC-022 (Title Fetching) | DEC-024 (Themes by Period) | Number conflict resolved |
| DEC-030 (Error Boundaries) | DEC-030 (Barber Pole) | Number reused, consolidated UI decisions |
| DEC-031 (Consolidated Options) | DEC-031 (Confirmation Dialog) | Number reused, both UI decisions |

---

## Missing Decision Numbers (Historical Gaps)

**DEC-002 through DEC-012**: Early development decisions were documented in entries but not formally numbered until Phase 2. These have been backfilled above.

**Why gaps exist**: The formal DEC-XXX numbering system was introduced mid-project. Early entries discussed decisions without assigning numbers. During Phase 3, a decision table was created, but not all historical decisions were backfilled. This reconciliation (2025-12-14) filled most gaps.

---

## How to Use This Document

**As a contributor**:
- Check this table before making significant architectural choices
- See if a similar decision was already made
- Follow established patterns unless there's a compelling reason to diverge
- Add new decisions following the governance process above

**As a reviewer**:
- Verify that significant PRs include decision documentation
- Check that decision numbers are unique and sequential
- Ensure decisions are added to both chronicle entry AND this table

**As an LLM**:
- Reference decision numbers in code comments when relevant
- When making architectural choices, check if a similar decision exists
- Always add new decisions following the governance process
- Commit chronicle entry and DECISIONS.md together

---

**Created**: 2025-12-14
**Governance Process**: Established 2025-12-14
**Reconciliation**: Added 19 historical decisions (DEC-002 through DEC-041 gaps)
**Format**: Inspired by Architecture Decision Records (ADR) pattern, adapted for chronicle-based documentation

---

## DEC-102: Option B - Single LIVE Slider (2026-02-07)

**Status**: ✅ Accepted

**Context**:
- Users reported confusion between FETCH and LIVE sliders - both seemed to control semantic/BM25 blending
- FETCH slider actually controlled which searches ran (semantic-only, BM25-only, or both)
- When both searches ran, RRF merged them with fixed weights regardless of slider position
- User expectation: Slider at 0% = semantic only, 100% = BM25 only, with gradual blending in between
- RRF's fixed formula meant slider positions between 0.1-0.9 all gave the same results

**Decision**:
Implement Option B architecture:
- **Server**: Always run both semantic + BM25 searches, merge with RRF, return raw scores
- **Client**: Single LIVE slider instantly re-blends scores without server call
- **Remove**: FETCH hybrid slider (redundant, confusing)
- **Keep**: LIVE slider for instant experimentation (0%=semantic, 100%=BM25)

**Alternatives Considered**:

1. **Option A: Make FETCH slider do weighted blending**
   - Replace RRF with weighted average on server
   - Both FETCH and LIVE would do same thing (redundant)
   - Rejected: Two sliders doing identical work is confusing

2. **Option C: Different roles for each slider**
   - FETCH: Controls retrieval strategy (which searches run)
   - LIVE: Controls final display ranking
   - Rejected: Too complex, users wouldn't understand the difference

**Consequences**:
- ✅ **Simpler**: One slider, one mental model
- ✅ **Instant feedback**: Client remix ~5ms vs server call ~450ms
- ✅ **Experimentation**: Can try 10 blends in 2 seconds
- ✅ **Always get both**: Server runs both searches, user chooses blend
- ⚠️ **Always pays cost**: Both searches always run (~50ms overhead vs single search)
- ⚠️ **RRF smoothing**: Semantic/BM25 differences may be subtle due to RRF's conservative merging

**Implementation**:
- Removed `hybrid_weight` parameter from server
- Server always passes `hybrid=true` to synthesis
- UI always sends `hybrid: 'true'` parameter
- LIVE slider blends: `final = (1-w)*semantic + w*bm25`
- Inspector optimized: Only scores section updates, no graph/similar re-fetch

**See Also**: Chronicle Entry 76

**Commits**: 50b9cad

---

## DEC-097: Two-Phase Filtering Architecture (2026-02-07)

**Status**: ✅ Accepted

**Context**:
- Users wanted flexible filtering: by property (`[type:gleaning]`), tag (`#python`), path (`folder/subfolder`), file name
- Need both pre-filtering (reduce search scope) and post-filtering (refine cached results)
- Performance critical: Searching 3,000 files takes 30+ seconds if filter is too inclusive

**Decision**:
Implement two-phase filtering architecture:

1. **Query Filter** (Server-side, pre-fetch)
   - Generic property/tag/path/file filtering BEFORE semantic search
   - JSON query params: `include_props`, `exclude_props`, `include_tags`, etc.
   - Properties format: `[{prop: "type", value: "gleaning"}]`
   - Filters applied at Stage 5 of pipeline (after search, before re-ranking)
   - Config option: `search.default_query_filter` for automatic exclusions

2. **Results Filter** (Client-side, post-fetch)
   - Obsidian-compatible syntax parser (lexer + AST)
   - Filters cached results without server call
   - Boolean operators: AND (space), OR (`OR`), NOT (`-`)
   - Grouping with parentheses
   - Clear button, persists to localStorage

**Architectural Limitation**:
- Cannot filter BEFORE semantic search (Synthesis limitation)
- Query Filter applied at Stage 5 (after entire vault searched)
- **Inclusive filters slow**: `[type:daily]` searches 3,059 files → 30+ seconds
- **Exclude filters fast**: `-[type:gleaning]` limits results → 6 seconds
- Workaround: Cancel button (AbortController) for long queries

**Performance Impact**:
- Exclude filters: 15-20x speedup (e.g., `-[type:daily]` reduces results from 3,059 to ~3,000)
- Include filters: No speedup (must search all, then filter)
- Default filter (`-[type:daily]`) improves most queries

**Alternatives Considered**:

1. **Single-phase filtering** (only client-side)
   - Rejected: Always fetches full result set, slow for targeted queries

2. **Pre-filtering at Synthesis level**
   - Rejected: Requires modifying Synthesis internals, breaks encapsulation

3. **Type-specific filters only**
   - Rejected: User wanted arbitrary property filtering

**Consequences**:
- ✅ **Flexible**: Any property/tag/path/file can be filtered
- ✅ **Fast for exclude filters**: Common case (exclude daily notes) is fast
- ✅ **Cacheable**: Client-side Results Filter avoids re-fetching
- ⚠️ **Slow for inclusive filters**: Use guidance/cancel button to mitigate
- ⚠️ **Duplicate filter logic**: Property filtering exists in both client/server

**Implementation**:
- Query Filter: `extractServerFilters()` parses AST → JSON params → server applies
- Results Filter: `parseFilter()` → AST → `evaluateFilter()` on cached results
- Cancel support: AbortController passed to fetch, checked in filter loops
- Default filter: Applied automatically unless overridden

**See Also**: Chronicle Entries 73-74

**Commits**: 6911066 (Query Filter), 876ff8d (15-20x speedup)

---

## DEC-098: v2.0 Rebuild — Strip to Pure Search API (2026-05-30)

**Status**: ✅ Accepted

**Context**:
- Temoa had grown to include a web UI, gleaning extraction, gleaning management,
  knowledge graph (VaultGraph), Inspector, Search Harness, and Pipeline Viewer
- server.py had reached 2,671 lines
- The core value — semantic search — was buried under gleaning lifecycle management
- Gleaning extraction is a separate concern from search; it was entangled by accident

**Decision**:
Strip temoa to a pure search engine:

1. Remove the web UI (search.html, manage.html, harness.html, inspector)
2. Remove gleaning extraction and management (extract, gleaning CLI commands)
3. Remove knowledge graph (VaultGraph, obsidiantools dependency)
4. Remove Search Harness, Pipeline Viewer, Inspector endpoints
5. Extract gleaning lifecycle to a new standalone tool (pixquitl)
6. Introduce composable pipeline abstraction (pipeline.py + server_filters.py)
7. Keep archaeology (temporal analysis) as it's search-adjacent

**Consequences**:
- ✅ server.py: 2,671 → 430 lines
- ✅ Single responsibility: temoa searches, pixquitl manages gleanings
- ✅ Composable pipeline makes stage ordering and filtering explicit
- ✅ CLI reduced to 8 focused commands
- ⚠️ Users who relied on the web UI need to query the API directly
- ⚠️ DEC-092, DEC-093, DEC-094 (VaultGraph/Inspector/graph loading) are superseded

**See Also**: Chronicle Entries 96-97

**Commits**: c83bfde (server rebuild), 1ef34ca (gleaning strip), a826237 (type filtering restore), 48c90ec (merge)

---

## DEC-103: Archive v1 Chronicles — Docs Track the Pure Search Engine (2026-07-04)

**Status**: ✅ Accepted

**Context**:
- After the v2.0 rebuild (DEC-098), docs/ still described the v1 UI-centric tool:
  chronicles/ held 13 files (~19,000 lines) about gleanings, the web UI, and
  phases 0–3.5; IMPLEMENTATION.md was organized as the v1 phase ladder
- The old convention was "chronicles are never archived," which made the docs
  read as if gleanings and the UI were still part of temoa
- src/temoa/ui/ (250KB of HTML/PWA assets) was still tracked despite the server
  being a pure JSON API

**Decision**:
1. Move v1-era chronicles to `docs/archive/chronicles-v1/`; `docs/chronicles/`
   holds only the current era, starting with `v2-pure-search.md` (Entries 91+)
2. Split `experimentation-harness.md` at Entry 91: harness-UI entries archived,
   road-to-v2 and later entries stay live
3. Rewrite IMPLEMENTATION.md: v1 phases condensed to a single history table;
   active section reframed as "Search Quality Experimentation"
4. Delete dead code left from the rebuild: `src/temoa/ui/`, unused `GleaningError`
5. Retire the "never archived" convention: chronicles archive when an era ends

**Alternatives considered**:
- `chronicles/v1/` subfolder (keeps the "never archived" letter of the law) — rejected; archive/ is where superseded material already lives
- Delete outright — rejected; the history has reference value

**Consequences**:
- ✅ docs/ describes the tool that exists; new sessions stop absorbing v1 framing
- ✅ chronicles/ is one file instead of 13; entry numbering continues unchanged (next: 103)
- ⚠️ Links into old chronicle paths must point at `docs/archive/chronicles-v1/`

**See Also**: Chronicle Entry 102

---

## DEC-104: Fold the Synthesis Engine into src/temoa/engine/ (2026-07-04)

**Status**: ✅ Accepted (supersedes DEC-048)

**Context**:
- `synthesis/` was a vendored snapshot of the standalone Synthesis project
  (pre-temoa, abandoned at `~/projects/obsidian-projects/synthesis` since 2025-10)
- Temoa imported only three things — EmbeddingPipeline, ModelRegistry,
  TemporalArchaeologist — via a sys.path insert and a `synthesis_path` config key
- The rest (~40 files) was standalone-era cruft: its own CLI, visualizer/graph
  code, docs, pyproject, uv.lock, config system

**Decision**:
1. Move the used modules into `src/temoa/engine/` as a flat, regular package
2. Delete `synthesis/` entirely; drop the sys.path hack and `synthesis_path`
   parameter from SynthesisClient / ClientCache / callers
3. Treat `synthesis_path` in config.json as an ignored legacy key (no error)
4. Keep `synthesis.py` / `SynthesisClient` names for now — renaming the wrapper
   is cosmetic and touches every caller

**Alternatives considered**:
- Trim `synthesis/` in place, keep import mechanism — rejected: leaves the
  vendored-repo weirdness (sys.path, config key) permanently
- Rename SynthesisClient in the same pass — deferred as churn without behavior change

**Consequences**:
- ✅ No more sys.path manipulation; engine is importable as `temoa.engine`
- ✅ One config key fewer; old configs keep working unchanged
- ✅ ~40 dead files gone; single pyproject/uv.lock
- ✅ Chunking tests import `temoa.engine.chunking` normally
- ⚠️ DEC-048 (isolate sys.path usage to helper method) is superseded
- ⚠️ The standalone repo at `~/projects/obsidian-projects/synthesis` is now
  fully historical; the living code is only in temoa

**See Also**: Chronicle Entry 103

---

## DEC-105: Server Is a Warm Cache for the CLI (2026-11-27)

**Status**: Accepted (narrows DEC-098's server role; the 2026-07-06 thin-client question in IMPLEMENTATION.md is settled)

**Context**:
- Agents call `temoa search` from the CLI; each call loads the embedding and
  cross-encoder models in-process, about 4.7 s. A pickup with five searches
  spends about 25 s loading models
- The launchd server keeps models warm but has had no real callers since
  2026-04-17 (Entry 106). Its UI is gone; its query params and the CLI's flags
  have drifted (`--path` reached the CLI months after the server)
- Cron reindexes in-process (cahuitl `cron-temoa-reindex.sh`), which leaves a
  running server's in-memory index stale until restart

**Decision**:
1. The server's only job is to answer CLI searches fast. No UI. Keep
   `/search`, `/reindex`, `/health`
2. The CLI asks the server first with a short connect timeout and falls back
   to in-process search when no server answers. Results must be the same
   either way
3. CLI and server build searches through one shared function, so an option
   added once works on both paths
4. The server keeps its own index fresh: it notices when the index files on
   disk change and reloads them, however the reindex was run. Cron does not
   need to know the server exists
5. Each search is logged once, by whichever side ran it

**Alternatives considered**:
- Retire the server and accept the load time: simplest, but keeps ~5 s per
  search for every agent call
- Lazy-load the cross-encoder only: saves part of the cost, not the
  embedding model's
- Cron calls `POST /reindex` on the server: works only when the server is up
  and couples cahuitl to the server; any other in-process reindex still
  leaves it stale

**Consequences**:
- Searches drop from ~5 s to model-free latency when the server is running
- CLI tests become the parity contract between the two paths
- Phase 1's log id must come back in the server response so the CLI can print it
- README, ARCHITECTURE.md and DEPLOYMENT.md get rewritten around this role

**See Also**: `docs/MODERNIZATION.md`, Chronicle Entry 107

---

## DEC-106: CLI Uses the Server Only When It Runs the Same Code (2026-11-28)

**Status**: Accepted (implements DEC-105 step 5)

**Context**:
- With the CLI asking the warm server first, a server started before a code
  change would answer with old behavior, and agents could not tell
- The launchd server runs from the working checkout, so any edit or branch
  switch can put the CLI and server on different code

**Decision**:
1. Fingerprint = hash of every `.py` file in the package, computed once per
   process (`fingerprint.py`). The server reports what it loaded at startup
2. The CLI sends one `/search` request with `X-Temoa-Fingerprint`. On a
   mismatch the server answers 409 without searching or logging
3. A response without `served_by` comes from a server older than this check
   and is treated as a mismatch
4. Every failure (refused, timeout, 409, non-200) prints one stderr line and
   the CLI searches in-process; whichever side ran the search logs it
5. `--local` and `TEMOA_NO_SERVER=1` skip the server; the test suite sets the
   variable

**Alternatives considered**:
- Check `/health` before searching: an extra round trip per search, and
  `/health` calls `get_stats()`
- Compare `__version__`: does not change between commits
- Hash only the search modules: misses changes elsewhere that affect results;
  hashing everything is simpler and errs toward falling back

**Consequences**:
- Searches take ~0.5 s when the server is current, ~4.5 s otherwise
- Any `.py` change makes the server stale until restarted
  (`launchctl kickstart -k gui/$(id -u)/dev.pborenstein.temoa`); agents see
  the stderr line meanwhile
- `served_by` in `--json` lets the search log and Phase 3 eval tell the
  paths apart

**See Also**: Chronicle Entry 109, DEC-105

---

## DEC-107: Cross-Encoder Reads Note Text; Chunked Index (2026-11-28)

**Status**: Accepted for amoxtli (config); code defaults unchanged. Content reranking confirmed 2026-11-29 by a pooled review (Entry 122): with every top-10 note of both settings graded, content reranking puts 94 vs 83 (semantic) and 99 vs 80 (hybrid) of 143 relevant notes in the top 10, with the first result relevant equally often. The earlier contrary reading on Philip's grades alone was pooling bias

**Context**:
- The miss analysis (MISS-ANALYSIS.md) found the cross-encoder scored title and path only in semantic mode, and incremental reindex had stopped chunking long notes (177 of 2,929 chunked)
- `temoa eval` on 24 judged searches: content reranking raised MRR from 0.306 to about 0.43; chunking helped only together with it

**Decision**:
1. amoxtli config sets `search.rerank_text: content` (title, description, first 1,000 characters) and `index.enable_chunking: true`
2. Code defaults stay `title` and off, so other vaults and tests keep the old behavior until measured
3. The index is rebuilt with chunking; incremental reindex chunks changed notes and replaces every entry of a changed note

**Alternatives considered**:
- Change the code defaults: deferred; 24 judgments are suggestive, not conclusive
- 2,000 or 500 characters of rerank text: 2,000 adds 0.2 s for no gain; 500 loses part of it

**Consequences**:
- Served search ~0.7 s semantic, ~1.5 s hybrid (was ~0.3 s); index ~3.5x larger
- Cron reindex runs take a few seconds longer per changed long note
- Re-measure as judgments accumulate; revert with the two config keys

**See Also**: MISS-ANALYSIS.md, Entries 118-119

---

## DEC-108: BM25 Ranks by Okapi Alone over Whole Files (2026-12-03)

**Status**: Accepted. Hybrid floods went from 1 to 0 of 24 judged searches. The share of judged-relevant notes in the hybrid top 10 fell from 75% to 70%, which is unsettled until the notes the change surfaced are judged (Entry 125)

**Context**:
- `BM25Index.search()` multiplied a note's score by 5 when a query token matched a tag, falling back from exact match to unbounded substrings, so "in" matched `data-modeling` and "a" matched most tags; `hybrid_search()` then lifted tag-matched results to 1.5-2.0x the top RRF score (review A1)
- Tokens were split on whitespace only: half of 439,724 distinct tokens were words with punctuation attached, so a query for `josiah` missed `josiah.` and `josiah's`
- A full `index` built BM25 from chunks and an incremental `reindex` from whole files, so the first hourly cron run after a full index changed BM25's granularity (review A2)

**Decision**:
1. No post-hoc tag boost. Tags stay repeated twice in the indexed text, where BM25's inverse document frequency weights a rare tag high and a common one low. `tag_boost` is kept as a parameter, default 1.0 (off), and only ever matches a whole tag exactly; the RRF tag override in `hybrid_search()` is removed
2. Tokens are lowercased, possessives (`'s`, `’s`) stripped, inner apostrophes removed, then split on word boundaries (`[^\W_]+`)
3. BM25 always indexes whole files, one document per note, in both `index` and `reindex`

**Alternatives considered**:
- Keep the boost for exact tag matches only: on the old tokenizer it tied the old boost on first result (19 of 24) with 101 of 154 relevant notes in the top 10 (107 before) and no floods, but exact tags still flood: on the Josiah query, "law" put a Singapore subreddit note and a Supreme Court article at BM25 ranks 1 and 2
- Match a query token to a hyphenated tag's parts (`docs` to `docs-as-code`): recovered relevant notes on "Write the Docs 2026 sponsors" but kept the flood on "Second Temple to Bar Kokhba diaspora history" (`history` to `jewish-history`)
- Chunked BM25 in both paths: the live index was already whole-file, and results are returned per note

**Consequences**:
- BM25 vocabulary 439,726 to 154,428 tokens. Tokens are stored in the pickle, so a tokenizer change needs a BM25 rebuild
- On BM25 alone the Josiah query now puts "Josiah's reform", "Deuteronomy (core)" and "when did Jews start sacrificing..." first
- The boost was also lifting relevant notes on tag-like queries (the TIMELINE notes for "TIMELINE the timeline of Jewish history"), so hybrid loses some of those until re-judged
- `harness=true` reports `tag_multiplier` 1.0

**See Also**: ARCHITECTURAL-REVIEW-2026-12.md A1, A2; DEC-111; Entry 125

---

## DEC-109: The Semantic Candidate Pool Counts Notes (2026-12-03)

**Status**: Accepted. The judged set read 71% to 70% (semantic) and 72% to 70% (hybrid) after it. The new pool holds every note the old one did, so each note it adds is ungraded and can only lower that count

**Context**:
- `find_similar(top_k=30)` returned the top 30 index entries, chunks included, and chunk deduplication ran afterwards; over 12 queries the 30 entries were a median of 22 files (13 at the least), so the filters and the cross-encoder saw fewer notes than `limit × 3` (review A4)
- Similarity was a Python loop that recomputed both norms for every entry: 90 ms against 3 ms for one matrix product

**Decision**: `EmbeddingPipeline.find_similar()` scores every entry with one matrix-vector product (`EmbeddingEngine.similarities()`), keeps the best-scoring entry per file, then takes the top `top_k` notes. The Python loop and `find_most_similar()` are removed

**Alternatives considered**:
- Take more entries, then deduplicate to 30 notes: needs a guess at how many; scoring every entry costs about 3 ms, so there is nothing to save
- Leave the pool as it was: the cross-encoder ranked fewer notes than the config implies, most on long, heavily chunked notes

**Consequences**:
- The pool is `limit × 3` distinct notes in semantic mode and in the semantic leg of hybrid
- The product makes no copy of the embedding matrix

**See Also**: ARCHITECTURAL-REVIEW-2026-12.md A4 and section 3; Entry 125

---

## DEC-110: Index Saves Are Atomic; a Rebuild Keeps the Old Index (2026-12-03)

**Status**: Accepted. A 36-minute full rebuild ran with search serving throughout

**Context**:
- `BM25Index` wrote each file under a temporary name and renamed it; the embeddings were overwritten in place, one file after another, so a search during a cron reindex could read a partial JSON file or two files from different saves
- A full rebuild called `store.clear()` before embedding, leaving the vault without an index for the whole rebuild (review B1). The first rebuild of this session emptied search for 37 minutes

**Decision**:
1. `EmbeddingStore.save_embeddings()` writes `embeddings.npy`, `metadata.json` and `index.json` to temporary names, then swaps each in with `os.replace()`; a failed write removes the temporary files and leaves the old index
2. `load_embeddings()` retries once when embeddings and metadata disagree in length (a reader between two renames), then gives up
3. Nothing clears the store before a rebuild; `process_vault(force_rebuild=True)` no longer clears either

**Consequences**:
- Search stays up during `temoa index`, and the server picks up the new files on its next search without a restart
- Three files are renamed one after another, not as one transaction; the retry covers the gap for the length check
- A failed rebuild costs only time

**See Also**: ARCHITECTURAL-REVIEW-2026-12.md B1; Entry 125; DEC-112 amends point 2: a failed reload now keeps the last index that loaded

---

## DEC-111: Titles Stay Out of Embeddings; Rerank Text Keeps the Raw Slice (2026-12-03)

**Status**: Decided against both fixes on the 24 judged searches. Revisit only with more judgments or a different mechanism

**Context**:
- The review proposed embedding the note title ahead of the description (A5), because two missed notes carry their concept in the file name: "the reinvention of the Jews" and "technical writing"
- It also proposed slicing the cleaned text at `chunk_start` when reranking (A3): `chunk_start` is an offset into "description. cleaned body", but `note_text_for_rerank()` applied it to the raw markdown, so on link-heavy notes the cross-encoder read an earlier part of the note than the chunk that matched

**Decision**:
1. Embedded text stays `description` + cleaned body, for whole notes and chunks
2. `note_text_for_rerank()` keeps slicing the raw markdown at `chunk_start`; a comment at the slice records this decision

**Alternatives considered** (the first and third were built, measured and reverted):
- Titles in embeddings: the semantic top-10 share of judged-relevant notes fell from 70% to 65%, with a new flood on "Write the Docs 2026 sponsors", where the nearest title, "Write the Docs 2025", took first place. The two missed notes gained 0.003 and 0.009 cosine similarity and sat at raw positions 217 and 90 of 32,582
- Titles on continuation chunks only: untested. It changed together with whole-note titles and would need its own 36-minute rebuild
- Aligned slice: 101 to 97 of 154 judged-relevant notes in the semantic top 10, none gained, and two judged-irrelevant notes entered the top 10 on "diaspora Jewish practice synagogue proseuche Philo" (#478). Likely cause, not proven: the cross-encoder now reads the chunk picked for being close to the query, which flatters long notes over short whole ones
- Rerank every note on its opening 1,000 characters whatever matched: untested

**Consequences**:
- Review A3 and A5 stay open as known defects, by decision
- `search.rerank_text` is `content` for amoxtli, so any change to note text moves reranking; isolate it with `temoa eval` before and after
- On this evidence the misaligned slice moves a few notes at ranks 7-10

**See Also**: ARCHITECTURAL-REVIEW-2026-12.md A3, A5; MISS-ANALYSIS.md; Entry 125

---

## DEC-112: The Server Keeps the Embedding Index in Memory (2026-12-04)

**Status**: Accepted. Live since 2026-12-04; retrieval median 424 ms to 152 ms on 15 paired searches through the server

**Context**:
- Every search read `embeddings.npy` (100 MB) and `metadata.json` (33 MB) from disk: 214 ms at the median in the review's measurement, paid twice in hybrid, where the similarity backfill loads the index again. `ARCHITECTURE.md` put the cost at 30 ms
- `BM25Index` already keeps its index in memory and reloads when its files change (DEC-105). Priority 2 item 6 of the architecture review asked for the same for embeddings

**Decision**:
1. `EmbeddingStore` keeps the last index that loaded, `(stamp, (embeddings, metadata, index_info))`. The stamp is the `(mtime_ns, size)` of all three index files, compared on every load
2. Changed files are read again. The stamp is taken before the read and compared after it, and embeddings and metadata must agree in length. A read that fails either way is dropped and the last index that loaded keeps being served
3. A save or clear by the store itself drops the cached copy, so the next load reads the files
4. The cache lives in the store, not in the server's client cache, so any long-lived process has it, `temoa eval` included. `pipeline.py` and `synthesis.py` are unchanged
5. No lock. Every server handler still runs on the event loop (superseded by DEC-113: the store now has a lock)

**Alternatives considered**:
- Cache the objects handed to `save_embeddings()`: rejected. What `load_embeddings()` returns would then differ in type before and after a reload, because JSON turns tuples into lists and dates into strings, and `_find_changed_files()` compares dates from that file
- Make the array read-only (`flags.writeable = False`): not done. The metadata dicts have no such guard, so the docstring says callers must not modify what comes back, and a test checks that search results are copies
- Also drop hybrid's second query embedding and its per-hit metadata scan: left open. They are about 60 ms and one scan, against 214 ms per load

**Consequences**:
- Retrieval median 424 ms to 152 ms, whole search 1,185 ms to 887 ms, on 15 paired semantic searches (limit 10, rerank on); all 15 faster
- The server holds about 100 MB of embeddings plus the parsed metadata for its lifetime
- A search that overlaps a reindex gets the old index instead of no results
- Ranks unchanged: semantic identical on 39 of 39 judged searches, hybrid on 38 of 39, with the one move explained by the index growing between the two runs
- Moving handlers off the event loop (review item 8) needs a lock on both caches
- 326 tests

**See Also**: ARCHITECTURAL-REVIEW-2026-12.md Priority 2 item 6 and section 3; DEC-105; DEC-110; Entry 126

---

## DEC-113: Server Handlers Run on Worker Threads; Shared Caches Are Locked (2026-12-04)

**Status**: Accepted. Live since 2026-12-04 21:31

**Context**:
- Every endpoint was `async def` and ran PyTorch inference, file reads and `/reindex` on the event loop, so the server handled one request at a time and a reindex stalled every search and `/health` (review B4, Priority 2 item 8)
- DEC-112 point 5 left the in-memory index unlocked because only the event loop touched it

**Decision**:
1. Handlers that only block are plain `def` (FastAPI runs them on its thread pool). `/search` stays `async` for the search log and runs vault lookup and `run_search()` through `run_in_threadpool`
2. One lock each on `ClientCache` (held while a missing client is built, so a model loads once), `EmbeddingStore._index`, `BM25Index`, the lazily loaded embedding model, and `RateLimiter`
3. A search takes its arrays (or its BM25 scores and documents) under the lock and searches without it. Indexes are replaced, never changed in place
4. `BM25Index.build()` swaps scores and documents together; before, documents changed before the corpus was tokenized
5. `SynthesisClient.reindex_lock`: a second `/reindex` of a vault gets 409
6. `/reindex` keeps the cached client. The store and BM25 reload changed files on their own, so evicting it only forced a 10-20 s model reload

**Alternatives considered**:
- `run_in_threadpool` in every handler: kept for `/search` only; plain `def` is simpler where nothing is awaited
- Build missing clients outside the cache lock: rejected for now. One vault in practice, and building under the lock is what keeps the model from loading twice

**Consequences**:
- `/health` answered in 0.10 s while two searches ran (0.37 s, 0.56 s). A test holds `/reindex` open and checks `/health` answers and a second reindex gets 409; with `async def` it waited the full 10 s
- Concurrent searches share the GPU; memory under load is unmeasured
- 340 tests

**See Also**: ARCHITECTURAL-REVIEW-2026-12.md B4; DEC-112 (amends point 5); Entry 127

---

## DEC-114: One Vault per Server; the CLI Takes Any Folder (2026-12-04)

**Status**: Accepted. Built 2026-12-04; a `vaults` key left in a config is ignored

**Context**:
- Multi-vault (a `vaults` list, name lookup, per-vault model and storage, an LRU client cache, `/vaults`, `?vault=`) served the web UI's vault switcher, removed in v2.0
- All 661 server searches in the log are amoxtli; the `temoa-search` skill never passes `--vault`
- The day's B2/B3 defects (wrong model, mismatched storage paths, `--vault` rejecting names) all lived in that code

**Decision**:
1. The server serves the configured vault only: no `vaults` list, no client cache, no `/vaults`, no `?vault=`
2. `--vault PATH` stays on the local CLI commands, so any folder can be indexed into `<folder>/.temoa/` and searched in-process (corpus experiments such as 1002). Its model is the one its index was built with (`storage.detect_model()`), else `default_model`
3. Removed: `client_cache.py`, `temoa vaults`, `/vaults`, `?vault=`, `Config.get_all_vaults/get_default_vault/find_vault`, `derive_storage_dir`, `get_vault_metadata`. `/config` reports the one vault

**Alternatives considered**:
- Keep multi-vault: rejected. No user, and it is where the defects were
- Run a second server per corpus: not needed; in-process search is enough for experiments

**Consequences**:
- `--vault NAME` (added in 39252c1) goes away; the default vault needs no flag
- Searching a second corpus costs a full load per process (5-7 s on 1002)

**See Also**: DEC-113; Entry 127

---

## DEC-115: Description Snippets Only for Returned Notes (2026-12-04)

**Status**: Accepted. Live since 2026-12-04 22:52

**Context**:
- `find_similar()` read, parsed and cleaned every candidate's whole file (30 in semantic, 90 in hybrid at limit 10) to make a 150-character description, then `SynthesisClient.search()` replaced it with the frontmatter `description` whenever there was one: 27,333 of amoxtli's 32,628 index entries
- On 1002, where each note is a 550 KB book, those reads were about 40% of a search (Entry 127; review section 3 item 3)

**Decision**:
1. `find_similar()` takes the description from the frontmatter in the index and reads no files. Without one, `description` is `None`
2. `run_search()` fills `None` descriptions for the notes it returns, after the limit (`engine.pipeline.read_description()`)
3. Content reranking already reads each note it scores; it makes the snippet from that read, so the cross-encoder gets the same title, description and body as before
4. A snippet cleans at most the first 20,000 characters of the body (`SNIPPET_SOURCE_CHARS`)
5. The old cut rule is kept, including its quirk: a period in the first half of the 150 characters and none after gives an empty description. Fixed the same night (cut at the last word instead); 3 notes moved within ranks 7-10, right note first unchanged in both modes

**Alternatives considered**:
- Store a snippet in the index at index time: rejected for now; needs a rebuild and grows `metadata.json`
- Fix the empty-description quirk in the same change: deferred, so ranks could be compared exactly

**Consequences**:
- Ranks identical on all 39 judged searches, semantic and hybrid, run before and after on one index
- 1002, warm, 12 searches per mode: semantic median 0.85 s to 0.50 s, hybrid 1.93 s to 0.81 s
- amoxtli through the server, 16 per mode: semantic median 0.65 s to 0.59 s, hybrid 1.09 s to 0.94 s
- 341 tests

**See Also**: ARCHITECTURAL-REVIEW-2026-12.md section 3 item 3; Entry 127; DEC-107

---

## DEC-116: Query Filters Run on Index Metadata Before Retrieval (2026-12-04)

**Status**: Accepted. Live since 2026-12-04 23:06

**Context**:
- `--type`, `--tag` and `--prop` filtered only the candidate pool after retrieval, so a rare type or tag returned nothing unless its notes happened to rank into the pool. `--path`/`--file` walked the vault with `rglob("*.md")` on every search and skipped indexed `.txt` notes
- The index metadata, now in memory (DEC-112), holds `relative_path`, `tags` and `frontmatter` for every entry (review section 4; MODERNIZATION step 8)

**Decision**:
1. `prefilter_paths()` runs the post-retrieval filter functions over the metadata, one entry per note, and passes the passing paths to retrieval as `file_filter`. One implementation of each rule
2. All query filters, include and exclude, for semantic, hybrid and BM25-only search (BM25-only had no type, tag or prop filtering)
3. `find_similar()` masks scores instead of copying the allowed rows out of the embedding matrix
4. The post-retrieval filter stage stays; after a pre-filter it removes nothing
5. The status filter (`inactive`, `hidden`) stays post-retrieval for now: pre-filtering it changes every search's pool and needs its own eval

**Consequences**:
- `tag=myths` 0 results to 4, `tag=restaurants` 2 to 5; `include_types` searches 0.85-4.5 s to 0.1 s (no vault walk)
- A narrow filter can still return nothing: `min_score` (0.3 by default) removes weak matches after retrieval. All 6 `type: poem` notes reach the pool for "memories of childhood"; none scores above 0.3
- Unfiltered searches unchanged: semantic ranks identical on 39 judged searches
- 351 tests

**See Also**: ARCHITECTURAL-REVIEW-2026-12.md section 4; MODERNIZATION.md step 8; DEC-112


## DEC-117: Hybrid Is the Default Search Mode (2026-12-05)

**Status**: Accepted (Philip, 2026-12-05)

**Context**:
- On 54 judged searches (philip and claude judges), both modes put the right note first in 42 of 53 (one search has no relevant note in the vault)
- Hybrid found more of the relevant notes in the top 10 (recall@10 0.815 vs 0.765) and flooded less (0-1 vs 4-5 searches)
- `search.hybrid_enabled` defaulted to `false`, and `--hybrid` had no off switch

**Decision**:
1. `search.hybrid_enabled` defaults to `true`; a config can still set `false`
2. The CLI flag becomes `--hybrid/--semantic`, so a single search can ask for either mode

**Consequences**:
- Every search without a flag, including the warm server's, runs hybrid
- `temoa eval --mode` still names its modes explicitly and is unaffected

**See Also**: DEC-116

## DEC-118: Filtered Searches Skip the Default min_score (2026-12-05)

**Status**: Accepted

**Context**:
- Since DEC-116 a filter narrows retrieval to the notes that pass, but semantic mode then dropped everything below `min_score` 0.3. All 6 `type: poem` notes reach the pool for "memories of childhood"; the best scores 0.268, so the search returned nothing
- Hybrid mode (the default since DEC-117) never applied `min_score`

**Decision**:
1. `min_score` defaults to unset. `run_search()` resolves it: 0.3 for an unfiltered search, 0 when any query filter is set
2. An explicit `--min-score` (or `min_score` parameter) always applies
3. The response's `min_score` reports the threshold the search used

**Consequences**:
- `--type poem --semantic "memories of childhood"`: 0 results to 6
- Unfiltered searches unchanged: eval on 54 judged searches identical in both modes
- 354 tests

**See Also**: DEC-116, DEC-117

## DEC-119: The Status Filter Runs Before Retrieval (2026-12-05)

**Status**: Accepted

**Context**:
- DEC-116 moved the query filters before retrieval but left the status filter (`inactive`, `hidden`) after it, because pre-filtering changes every search's pool and needed its own eval
- 51 of 8,501 indexed amoxtli notes are `inactive` or `hidden`. After retrieval they could take candidate-pool slots and then be dropped

**Decision**:
1. `prefilter_paths()` drops hidden and inactive notes for every search, filtered or not, with the same `is_hidden()` rule the post-retrieval stage uses
2. With no query filter and no hidden notes it returns None, so retrieval is not restricted at all
3. BM25-only search gets the status filter too

**Consequences**:
- Eval on 54 judged searches, same index: every search ranks identically in both modes
- `run_search()` median 0.671 s before, 0.677 s after
- Unfiltered searches keep `min_score` 0.3: the status filter is not a query filter (DEC-118)
- 357 tests

**See Also**: DEC-116, DEC-118

## DEC-120: Keep ms-marco-MiniLM-L-6-v2; Every Reranker Scores in Logits (2026-12-06)

**Status**: Accepted

**Context**:
- Review Priority 3 item 10 asked for a configurable cross-encoder and newer rerankers measured against the judged set
- `search.rerank_model` and `temoa eval --rerank-model` (ab9d587) made the comparison one command
- bge and mxbai apply a sigmoid by default (scores 0-1); ms-marco outputs logits (about -11 to +10). The time boost adds up to 0.2 to the score, which is small on logits and large on 0-1

**Decision**:
1. `CrossEncoderReranker` loads every model with an identity activation, so all rerankers score in logits and the time boost keeps its meaning. No change for ms-marco
2. Keep `cross-encoder/ms-marco-MiniLM-L-6-v2` as the default

**Alternatives** (hybrid, 54 judged searches, philip + claude; right note first / recall@10 / floods / median search):
- ms-marco-MiniLM-L-6-v2 (current): 42 of 53 / 0.815 / 0 / 0.71 s
- ms-marco-MiniLM-L-12-v2: 42 / 0.805 / 1 / 1.32 s
- mxbai-rerank-xsmall-v1: 41 / 0.812 / 0 / 2.55 s (43 of 53 without time boost, against 41 for L-6)
- bge-reranker-base: 37 / 0.761 / 0 / 2.98 s; 10 searches worse than L-6, 6 better

**Consequences**:
- No reranker beats the current one by more than noise, and all are 2-4x slower on CPU
- The judged set leans toward L-6: judges mostly saw L-6's top 10, so notes only a new reranker surfaces are ungraded and count as not relevant. Small gains could hide; bge's drop is too large for that
- Next in item 10: embedders and heading chunks, each on a test index

**See Also**: DEC-107 (content reranking), Entry 129 (reranker on CPU)

## DEC-121: Heading Chunks for amoxtli (2026-12-07)

**Status**: Accepted (Philip, 2026-12-07). Live since 2026-12-07 00:23

**Context**:
- Review Priority 3 item 10: chunks cut at headings that carry their title and heading. DEC-111 had left "titles on continuation chunks" untested
- Window chunks ignored structure: cleaning removed headings and line breaks before chunking, so a chunk could start mid-section with no sign of its note, and `chunk_start` pointed into cleaned text (review A3)

**Decision**:
1. `index.chunk_strategy: headings` (858d9df): split the raw body at headings outside fenced code; merge small sections up to `chunk_size`; window long sections on word boundaries; the first chunk keeps the description, later chunks start `Title > Heading`; `chunk_start` is a raw-body offset
2. amoxtli uses it. The default stays `window`
3. Installed by copying the test index's embedding files (built 2026-12-06 22:27) and running `temoa reindex` to catch up; the previous embeddings are in the session scratchpad, rollback is the config line plus `temoa index`

**Alternatives**: keep window chunks. First eval (judged set as it was): hybrid 8 better / 11 worse, at noise, with losses on searches whose new results were ungraded (for "zeitgeist", five graded snapshots replaced by five ungraded ones). Claude then graded the 246 ungraded notes from both indexes' top 10, blind to which index returned them (52 relevant)

**Consequences** (54 judged searches, philip + claude, after the pooled grading):
- Hybrid: right note first 46 of 54 both; recall@10 0.765 to 0.812; floods 2 to 0; 16 searches better, 12 worse
- Semantic: right note first 45 to 47; recall@10 0.697 to 0.721; floods 4 to 2; first-relevant rank 4 better, 0 worse
- Search time unchanged (0.70 s hybrid median). Rebuild 37 minutes, 33,322 entries (window: 32,666)
- Chunk cutting and the aligned reranker slice changed together and were not measured apart; DEC-111 saw the aligned slice alone cost 4 of 154 notes
- The grader was Claude, as for the earlier pooled reviews (Entry 122)

**See Also**: DEC-111, DEC-120, ARCHITECTURAL-REVIEW-2026-12.md item 10


## DEC-122: Keep all-mpnet-base-v2; Pad Batches to Multiples of 64 Tokens (2026-12-07)

**Status**: Accepted (Philip, 2026-12-07: the most sensible choice for 16 GB). Proposed by Claude working alone; nothing live changed except the padding

**Context**:
- Review Priority 3 item 10, last part: a newer embedder against all-mpnet-base-v2, on a test index, with pooled grading (the DEC-121 method)
- Instruction-trained retrievers need a query prefix, which the engine had no place for
- Every attempt to build a test index ran out of MPS memory: driver memory grew 1.3 GiB per 256 texts of varied length and `torch.mps.empty_cache()` did not return it. Each distinct padded batch shape keeps its own memory

**Decision**:
1. `ModelSpec` gains `query_prompt`, `document_prompt` and `max_tokens`. `embed_text` (queries) and `embed_texts` (indexed text) pass the prompts to `encode` (3e53649). Adding a model is one registry entry
2. The tokenizer pads each batch to a multiple of 64 tokens (`_PadToMultiple`, 83c9d59). Builds level off at 6.6 GiB and embeddings are unchanged (padding is masked; live model output differs by 1e-7)
3. amoxtli keeps all-mpnet-base-v2. Snowflake arctic-embed-m-v1.5, BAAI bge-base-en-v1.5 and IBM granite-embedding-english-r2 stay registered so they can be built again; granite reads at most 512 tokens

**Alternatives** (54 judged searches, philip + claude, after two pooled gradings: 188 notes from arctic and live, 34 relevant; 145 more from granite, 10 relevant):

| Index | Hybrid recall@10 | Right first (hybrid) | Semantic recall@10 | Floods (hybrid) | Build |
|:--|--:|--:|--:|--:|--:|
| all-mpnet-base-v2 (live) | 0.696 | 47 | 0.625 | 0 | 37 min |
| arctic-embed-m-v1.5 | 0.693 | 46 | 0.667 | 2 | 45 min |
| granite-embedding-english-r2 (512) | 0.686 | 45 | 0.632 | 1 | 92 min |

- Arctic against live, hybrid: 12 searches better, 11 worse. Its semantic lead (0.04) does not carry into hybrid, the mode agents use
- Granite ranked empty notes (blank daily notes, empty logs) into the top 10 of about ten searches; 7% of its new results were relevant against 18% for arctic. At 1024 tokens a build ran 26 s per batch (7 h)
- bge-base was not built: same size and query prompt as arctic, which is its successor

**Consequences**:
- Recall is lower than DEC-121's 0.812 because the grading added 44 relevant notes to the judged set; the numbers above are comparable with each other, not with earlier entries
- Search time is unchanged across the three
- Entry 129 moved the cross-encoder to CPU because memory grew per search on MPS. The same per-shape cause is likely; padding might let it go back to MPS (untested)
- The grader was Claude, blind to the index

**See Also**: DEC-120, DEC-121, Entry 129, ARCHITECTURAL-REVIEW-2026-12.md item 10

## DEC-123: `index.exclude`; Logs and Claude's Working Files Leave the amoxtli Index (2026-12-07)

**Status**: Accepted (Philip, 2026-12-07)

**Context**:
- The skip list was hardcoded in `vault_reader.py` (dot folders, `Utilities/`, `node_modules/`) and could not be set per vault. amoxtli's `log/` (99 cron logs and archives), session transcripts and Claude's working files were indexed
- Granite (DEC-122) ranked empty files into top 10s: 7 of the 10 zero-byte files were logs

**Decision**:
1. `index.exclude`: vault-relative globs on top of the built-in list. `*` stays in one folder, `**` spans folders (`glob_match`; `Path.match` on 3.11 treats `**` like `*`)
2. amoxtli: `log/**`, `clauding/transcripts/**`, `clauding/memory/**`, `clauding/*.md`, `clauding/*.txt`. History, memoranda, zeitgeist and resonance stay (Philip)
3. The chunked reader skips notes whose embedded text is empty (no body, no description), as the unchunked reader already did
4. `temoa reindex` drops newly excluded notes: change detection already counts a file the reader no longer returns as deleted
5. `temoa eval` leaves out relevant judgments on excluded paths, as it does for deleted ones

**Consequences**:
- Reindex: 113 files dropped; 8,407 files, 32,974 entries; no excluded or empty file left
- 8 relevant judgments (mostly "zeitgeist", on zeitgeist logs in `log/archive/`) are now left out of the eval. Hybrid recall@10 0.696 to 0.697, right first 47 of 54, unchanged
- Frontmatter-only notes with a description stay indexed (George Orwell, film stubs, AMOXTLI)
- Follow-up (37dcdab): a note with no body embeds "title. description" (18 notes; in 9 the description lacks the title). Test index, then installed by copying its embeddings: 11 probe searches for those notes and the 54-search eval ranked identically, because the cross-encoder already reads the title. Kept because the embedded text now names the note. The previous embeddings are in the session scratchpad

**See Also**: DEC-121, DEC-122

## DEC-124: SQLite FTS5 for Keyword Search, for Memory Rather Than Quality (2026-12-07)

**Status**: Accepted (Philip, 2026-12-07). Live since 2026-12-07 11:48 (1ef207b)

**Context**:
- Review Priority 3 item 11, last part: SQLite FTS5 as home for keyword search (and later metadata and chunk text)
- `BM25Index` is rank_bm25's `BM25Okapi` pickled with a full copy of every note's text, rebuilt from all notes on every reindex, held in the server's memory
- The machine has 16 GB and is not getting more (Philip, 2026-12-07)

**Measurement** (`scripts/experiments/fts5/`): an FTS5 prototype given the same text and tokens as `BM25Index`, so only the engine differs (FTS5 bm25: k1 1.2, fixed; rank_bm25: k1 1.5). 8,407 notes, 301 logged queries, 54 judged searches.

| | rank_bm25 | FTS5 |
|:--|--:|--:|
| Memory added to the process | 423 MB | 5 MB |
| Load at server start or after a reindex | 0.29 s | 0.001 s |
| Full build | 4.2 s | 5.2 s |
| Update 20 changed notes | full rebuild (4.2 s) | 0.02 s |
| Disk | 83 MB | 133 MB (text stored twice; external-content table would shrink it) |
| Query, median / p90 | 12 / 18 ms | 23 / 41 ms (ranking alone 13 ms; the rest is fetching rows) |
| Top 10 shared with rank_bm25 | | 90%; same top result 271 of 300 |
| Keyword-only: recall@10, right first | 0.603, 40 | 0.600, 38 (4 better, 6 worse) |
| Hybrid: recall@10, right first | 0.697, 47 | 0.680, 47 (3 better, 5 worse) |
| Hybrid search, median | 706 ms | 713 ms |

- The server's footprint is 2.1 GB; the BM25 index is about a fifth of it. The vector metadata (`metadata.json`) adds another 142 MB
- Quality differences are within noise (±1-2 searches); keyword speed is lost in a 0.7 s search

**Proposal**: replace `BM25Index` with an FTS5 index in the vault's `.temoa/`, keeping its interface (`build`, `search`, file filter), with incremental updates from reindex's change list and an external-content table. Moving `metadata.json` into the same database is a separate, later step, measured on its own.

**Alternatives**: keep rank_bm25 (no work, 420 MB stays); FTS5 column weights instead of repeated text (untested; might recover the 2 keyword-only right-firsts).

**Implementation** (1ef207b): `BM25Index` keeps its name and `build`/`search`/file-filter interface; `.temoa/keyword_index.db` holds a contentless FTS5 table (`contentless_delete`, SQLite 3.43+) and a notes table with each note's text once. Full builds rename a new file into place; incremental reindex calls `update()` with the changed and deleted notes; a reindex with no note changes builds a missing index and deletes the old pickles. Each thread reopens its connection when the file's inode changes. `tag_boost` (never passed) is gone; `rank-bm25` dropped from the dependencies.

**Consequences** (live, after the switch):
- Server footprint 2.12 GB to 1.80 GB
- Keyword index 86 MB on disk (the pickles were 83 MB)
- Hybrid recall@10 0.697 to 0.680, right first 47 of 54 both, 0 floods: as measured, within noise
- `scripts/experiments/fts5/compare.py` runs only at 2c698e3, since it measures `BM25Index` on rank_bm25

**See Also**: Entry 135, Entry 136, ARCHITECTURAL-REVIEW-2026-12.md item 11

## DEC-125: Store Note Fields Once in metadata.json (2026-12-07)

**Status**: Accepted (Philip, 2026-12-07). Live since 2026-12-07 12:20 (9874031)

**Context**:
- After DEC-124 the server's footprint is 1.8 GB. The vector index's metadata was the next item named for measurement
- `metadata.json` has one entry per chunk (32,997) for 8,409 notes, and every entry repeats its note's whole frontmatter: frontmatter is 15.5 of the file's 32 MB

**Measurement** (`scripts/experiments/metadata/`):

| Variant | Footprint | File | Load after a reindex |
|:--|--:|--:|--:|
| Today: one dict per entry | 142 MB | 32 MB | 0.42 s |
| Same file, entries of a note share one frontmatter after loading | 142 MB | 32 MB | 0.45 s |
| Per-note file: note fields once, chunk fields per entry | 44 MB | 6 MB | 0.27 s |
| SQLite: notes and entries tables; in memory only each entry's note number and the paths | 3 MB | 6 MB | 0.19 s |

- Sharing after loading saves nothing: Python keeps the memory freed after the JSON parse, so the parse peak (104 MB in Python's own count) sets the footprint
- Per search, metadata work is small either way: the status prefilter takes 6 ms over the entries; a type filter takes 8 ms in Python, 0.3 ms in SQL; fetching 30 results' metadata is under 0.2 ms both ways. Against a 0.7 s search, speed is no reason to choose

**Proposal**: the per-note file. `EmbeddingStore` writes `{"notes": [...], "entries": [...]}` and builds the same list of entry dicts on load, entries of one note sharing their note's fields, so no caller changes. It still reads today's format, so the next reindex or index converts it. Saves about 98 MB.

**Alternatives**:
- SQLite: saves 41 MB more, but every metadata consumer changes (semantic retrieval, prefilter, hybrid backfill, reindex merge, stats); not worth it at this size
- Keep today's file

**Consequences**:
- Format: `{"format": 2, "notes": [...], "entries": [[note number, chunk fields], ...]}`; chunk fields keep their names, so the file is 8.8 MB, not the experiment's 6 MB
- Server footprint 1.80 GB to 1.70 GB. The live file was converted once through `EmbeddingStore.save_embeddings` (same entries and file tracking checked); old list-format files still load
- Callers already must not modify what `load_embeddings` returns; with shared note fields a change to one entry's frontmatter would show in its note's other entries. Nothing writes into `frontmatter`
- Eval unchanged (hybrid recall@10 0.680, right first 47 of 54)

**See Also**: DEC-124, Entry 137, Entry 138

## DEC-126: Store Embeddings as float16 (2026-12-07)

**Status**: Accepted (Philip's go-ahead on the session plan, 2026-12-07). Live since 2026-12-07 14:18 (1ef3d1d)

**Context**:
- The footprint work after DEC-125 named `embeddings.npy` next: 33,001 x 768 float32, 97 MB, held by the server for its lifetime
- The vectors are unit-normalized; ranking needs only their order of similarity

**Measurement**:
- Eval on 54 judged searches with float16 embeddings: identical to float32 in both modes (hybrid recall@10 0.680, MRR 0.929, 0 floods)
- numpy multiplies float16 without BLAS: a float16 product plus norms took 301 ms against 12.5 ms for float32. A float32 query against float16 rows upcasts the whole matrix (a 97 MB temporary per search)
- Upcasting 4,096 rows at a time: 3.8 ms, scores within 5e-4 of float32

**Decision**: `EmbeddingStore.save_embeddings` writes float16. `EmbeddingEngine.similarities` computes dot products and norms in float32 per chunk of `SIMILARITY_CHUNK` (4,096) rows. float32 files still load and search the same way, so an old index needs no conversion step; the next full save writes float16.

**Alternatives**:
- Keep float32: 49 MB more for no ranking difference
- int8 quantization: another halving, but needs scale handling and a fresh eval; not worth it at this size

**Consequences**:
- File 97 to 48 MB; server footprint 2,202 to 2,079 MB over 40 probe searches
- Similarity is faster than before (the full-matrix norm was most of its cost); eval medians unchanged
- The incremental merge builds a float32 array from mixed rows; the save casts it back

**See Also**: DEC-125, Entry 140

## DEC-127: Compact --json With the Matched Excerpt (2026-12-07)

**Status**: Accepted (Philip's go-ahead on the session plan, 2026-12-07). Live since 2026-12-07 (69e3b51)

**Context**:
- Review Priority 3 item 12: "a compact `--json` payload with the matched excerpt"
- The only consumer of `temoa search --json` is agents through the `temoa-search` skill; eval, judge-batch and the review sheet call `run_search()` in-process; the HTTP API is separate
- A 10-result response was 19-22 KB, mostly full frontmatter and raw scores, and had no text from the part of the note that matched

**Decision**:
- `run_search()` adds `excerpt`, `section` and `line` to every returned result (`excerpts.py`), from the matched heading chunk or, without one, the whole body
- `--json` prints a compact payload: top level `query`, `total`, `search_mode`, `expanded_query`, `served_by`, `log_id`, `judge`; per result `path`, `title`, `type`, `description`, `excerpt`, `section`, `line`, `tags`, `created`, `score`
- `--json --full` prints the full response; the HTTP API is unchanged apart from the three new fields

**Alternatives**:
- A `--compact` flag with full output as default: agents follow the skill, so the default is what they get; the full form is the rare need
- Excerpt by sentence embedding against the query: more accurate on meaning-only matches, but a model call per result; query-word overlap within the already-matched chunk is enough and costs 0.5 ms
- An MCP server (the item's other half): left until something needs it; the CLI works for every current caller

**Consequences**:
- `relative_path` is `path` in compact output; anything parsing `--json` for other fields needs `--full`
- An agent can open a note at the excerpt's `line` instead of reading it whole
- Excerpts for meaning-only matches fall back to the chunk's first substantial paragraph, which may not be the most relevant one

**See Also**: DEC-121, Entry 141

## DEC-128: Semantic Reserve in Hybrid's Pool; Fused Rank Blended Into the Top Order (2026-12-07)

**Status**: Accepted (Philip's go-ahead, 2026-12-07). Live since 2026-12-07 (42e7d14)

**Context**:
- The backlog item from `docs/archive/qmd-pipeline-improvements.md`: hybrid buries good semantic results; proposed fix, position-aware blending of RRF and reranker scores over the whole list
- Entry 143 found two separate losses: the pool cut by fused rank (22 relevant notes, 16 the cross-encoder would have put in the top 10) and the rerank itself (25)

**Decision**:
- `hybrid_search` keeps semantic retrieval's top `search.hybrid_semantic_floor` notes (default 15) in the pool it returns; the rest fill by fused rank
- A `BlendStage` after time boost reorders hybrid's top `limit` by `w × rrf / max_rrf + (1 − w) × sigmoid(cross_encoder_score)`, `w` = `search.rank_blend` (default 0.25). It changes the order of the top results, not which notes they are
- Compact `--json` reports `blend_score` as `score` when it is set

**Alternatives**:
- Larger pool (45, 60): no recall gain, search time ×1.4 to ×2
- The qmd plan's positional blend over the whole list: recall@10 0.681 in the simulation
- Blend over the whole pool: same MRR gain, recall 0.734 to 0.698

**Consequences**:
- Hybrid on 73 judged searches: recall@10 0.729 to 0.739, MRR 0.913 to 0.947, right first 61 to 66, same speed
- The reserve and the weight were chosen on the same 73 searches they are measured on; small sets overfit, so the next batch of judgments should confirm them
- `score` in hybrid output is now on a 0 to 1 scale

**See Also**: DEC-127, Entry 142, Entry 143
