"""One search path for the CLI and the server (DEC-105).

Both front ends build a SearchOptions, get a SynthesisClient their own way
(the server from its cache, the CLI fresh), and call run_search(). Logging
and output stay with the caller; SearchOutcome carries what the log needs.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from .pipeline import RANK_BLEND, SearchContext, default_pipeline

logger = logging.getLogger(__name__)

OVERFETCH = 3               # retrieve at least limit * OVERFETCH candidates...
DEFAULT_CANDIDATE_POOL = 0  # ...and at least search.candidate_pool. Default 0: a
                            # 100 floor was tried 2026-11-28 and temoa eval showed
                            # no gain (SEARCH-QUALITY-PLAN Phase 3)
HYBRID_SEMANTIC_FLOOR = 15  # hybrid's pool keeps semantic's top 15 notes (Entry 143)


DEFAULT_MIN_SCORE = 0.3


def candidate_pool(config, limit: int, override: Optional[int] = None) -> int:
    """How many candidates retrieval hands to the filters and the reranker.

    The pool is limit * 3, raised to search.candidate_pool when that is set
    higher. ``override`` replaces the configured floor; 0 means limit * 3.
    """
    if override is not None:
        return max(limit * OVERFETCH, int(override))
    floor = config._config.get("search", {}).get("candidate_pool", DEFAULT_CANDIDATE_POOL)
    return max(limit * OVERFETCH, int(floor))


@dataclass
class SearchOptions:
    limit: int = 10
    min_score: Optional[float] = None    # None: DEFAULT_MIN_SCORE, or 0 when a query filter is set
    hybrid: bool = False
    bm25_only: bool = False
    rerank: bool = True
    expand_query: bool = False
    time_boost: bool = True
    include_types: list = field(default_factory=list)
    exclude_types: list = field(default_factory=list)
    include_props: list = field(default_factory=list)
    exclude_props: list = field(default_factory=list)
    include_tags: list = field(default_factory=list)
    exclude_tags: list = field(default_factory=list)
    include_paths: list = field(default_factory=list)
    exclude_paths: list = field(default_factory=list)
    include_files: list = field(default_factory=list)
    exclude_files: list = field(default_factory=list)
    harness: bool = False
    pipeline_debug: bool = False
    candidate_pool: Optional[int] = None  # overrides search.candidate_pool (temoa eval)
    rerank_text: Optional[str] = None     # "title" or "content"; overrides search.rerank_text


@dataclass
class SearchServices:
    """Expensive helpers. The server passes warm ones; the CLI passes none and
    run_search builds only what the options need."""
    reranker: Any = None
    time_scorer: Any = None
    query_expander: Any = None


@dataclass
class SearchOutcome:
    response: dict
    results: list
    retrieval_ms: Optional[int]
    total_ms: int
    stages: list

    def log_fields(self, *, query: str, vault: str, options: SearchOptions,
                   caller: Optional[str] = None, session: Optional[str] = None,
                   served_by: Optional[str] = None) -> dict:
        """Keyword arguments for SearchLog.log_search()."""
        return dict(
            caller=caller,
            session=session,
            served_by=served_by,
            query=query,
            vault=vault,
            mode=self.response["search_mode"],
            limit=options.limit,
            rerank=options.rerank,
            expand_query=options.expand_query,
            retrieval_ms=self.retrieval_ms,
            total_ms=self.total_ms,
            results=self.results,
            pipeline_stages=self.stages or None,
        )


def build_time_scorer(config):
    from .time_scoring import TimeAwareScorer
    cfg = config._config.get("search", {}).get("time_decay", {})
    return TimeAwareScorer(
        half_life_days=cfg.get("half_life_days", 90),
        max_boost=cfg.get("max_boost", 0.2),
        enabled=cfg.get("enabled", True),
    )


def run_search(
    client,
    query: str,
    options: SearchOptions,
    *,
    config,
    vault_path: Path,
    vault_name: str,
    services: Optional[SearchServices] = None,
) -> SearchOutcome:
    t_start = time.time()
    services = services or SearchServices()
    original_query = query

    base = {
        "query": original_query,
        "model": getattr(client, "model_name", None) or config.default_model,
        "vault": {"name": vault_name, "path": str(vault_path)},
    }

    # Query expansion (not for keyword-only search)
    expanded_query = None
    if options.expand_query and not options.bm25_only:
        expander = services.query_expander
        if expander is None:
            from .query_expansion import QueryExpander
            expander = QueryExpander(max_expansion_terms=3)
        if expander.should_expand(query):
            seed = client.search(query, limit=5).get("results", [])
            expanded = expander.expand(query, seed, top_k=5)
            if expanded != query:
                expanded_query = query = expanded

    # Query and status filters run on the in-memory index metadata before
    # retrieval, so the candidate pool holds only notes that can be returned
    # (DEC-116, DEC-119)
    file_filter = None
    from .server_filters import has_filters, prefilter_paths
    store = getattr(client, "store", None)
    metadata = store.load_embeddings()[1] if store is not None else None
    if metadata is not None:
        file_filter = prefilter_paths(metadata, options)

    # A filtered search has already narrowed to the notes the caller wants:
    # rank them, don't drop the weak ones (0.3 emptied `type: poem` searches)
    if options.min_score is not None:
        min_score = options.min_score
    else:
        min_score = 0.0 if has_filters(options) else DEFAULT_MIN_SCORE
    base["min_score"] = min_score

    def finish(response, results, retrieval_ms, stages):
        # Internal text fields stay out of the output: hybrid's BM25 hits carry
        # the note's full text, and content reranking adds rerank_text. Agents
        # read description; these only inflate the JSON.
        from .snippets import read_description
        from .excerpts import add_excerpt
        for r in response.get("results", []):
            r.pop("content", None)
            r.pop("rerank_text", None)
            # The passage that matched, so an agent can often skip the Read
            add_excerpt(r, vault_path, original_query)
            # Snippets for returned notes without a frontmatter description
            # (DEC-115): read here, after the limit, not for every candidate
            if "description" in r and r["description"] is None:
                r["description"] = read_description(vault_path, r.get("relative_path", ""))
        if expanded_query:
            response["expanded_query"] = expanded_query
        return SearchOutcome(
            response=response,
            results=results,
            retrieval_ms=retrieval_ms,
            total_ms=round((time.time() - t_start) * 1000),
            stages=stages,
        )

    if file_filter is not None and len(file_filter) == 0:
        mode = "bm25" if options.bm25_only else ("hybrid" if options.hybrid else "semantic")
        response = {**base, "results": [], "total": 0, "search_mode": mode,
                    "filtered_count": {"total_removed": 0}}
        return finish(response, [], None, [])

    # Keyword-only: no post-retrieval pipeline
    if options.bm25_only:
        t0 = time.time()
        results = client.bm25_search(query, limit=options.limit, file_filter=file_filter).get("results", [])
        retrieval_ms = round((time.time() - t0) * 1000)
        response = {**base, "results": results, "total": len(results), "search_mode": "bm25",
                    "filtered_count": {"total_removed": 0}}
        return finish(response, results, retrieval_ms, [])

    # Retrieval
    search_limit = candidate_pool(config, options.limit, options.candidate_pool)
    t0 = time.time()
    if options.hybrid:
        from .synthesis import SynthesisError
        try:
            data = client.hybrid_search(
                query, limit=search_limit, file_filter=file_filter,
                semantic_floor=int(config._config.get("search", {}).get(
                    "hybrid_semantic_floor", HYBRID_SEMANTIC_FLOOR) or 0))
            mode = "hybrid"
        except SynthesisError as e:
            logger.warning(f"Hybrid search failed, falling back to semantic: {e}")
            data = client.search(query, limit=search_limit, file_filter=file_filter)
            mode = "semantic (hybrid fallback)"
    else:
        data = client.search(query, limit=search_limit, file_filter=file_filter)
        mode = "semantic"
    retrieval_ms = round((time.time() - t0) * 1000)

    # Post-retrieval pipeline
    pipeline_services = {}
    if options.rerank:
        if services.reranker is None:
            from .reranker import CrossEncoderReranker, rerank_model_name
            services.reranker = CrossEncoderReranker(rerank_model_name(config))
        pipeline_services["reranker"] = services.reranker
    if options.time_boost:
        pipeline_services["time_scorer"] = services.time_scorer or build_time_scorer(config)

    ctx = SearchContext(
        query=query,
        original_query=original_query,
        vault_path=vault_path,
        vault_name=vault_name,
        limit=options.limit,
        search_mode="hybrid" if options.hybrid else "semantic",
        params={
            "min_score": min_score,
            "rerank": options.rerank,
            "rerank_text": options.rerank_text
                or config._config.get("search", {}).get("rerank_text", "title"),
            "rerank_text_chars": config._config.get("search", {}).get("rerank_text_chars"),
            "time_boost": options.time_boost,
            "rank_blend": config._config.get("search", {}).get("rank_blend", RANK_BLEND),
            "pipeline_debug": options.pipeline_debug,
            "include_types": options.include_types,
            "exclude_types": options.exclude_types,
            "include_props": options.include_props,
            "exclude_props": options.exclude_props,
            "include_tags": options.include_tags,
            "exclude_tags": options.exclude_tags,
            "include_paths": options.include_paths,
            "exclude_paths": options.exclude_paths,
            "include_files": options.include_files,
            "exclude_files": options.exclude_files,
        },
        services=pipeline_services,
        results=data.get("results", []),
    )
    default_pipeline().run(ctx)

    removed = {
        "by_score": ctx.meta.get("score_removed", 0),
        "by_status": ctx.meta.get("status_removed", 0),
        "by_query_filter": ctx.meta.get("query_filter_removed", 0),
    }
    response = {
        **base,
        "model": data.get("model", base["model"]),
        "results": ctx.results,
        "total": len(ctx.results),
        "search_mode": mode,
        "filtered_count": {**removed, "total_removed": sum(removed.values())},
    }

    if options.harness:
        for result in response["results"]:
            result["scores"] = {k: v for k, v in {
                "semantic": result.get("similarity_score"),
                "bm25": result.get("bm25_score"),
                "rrf": result.get("rrf_score"),
                "cross_encoder": result.get("cross_encoder_score"),
                "time_boost": result.get("time_boost", 0),
                "tag_boosted": result.get("tag_boosted", False),
            }.items() if v is not None}
        response["harness"] = {
            "mix": {"semantic_weight": 1.0, "bm25_weight": 1.0,
                    "tag_multiplier": 1.0, "time_weight": 1.0},
            "server": {"hybrid": options.hybrid, "rerank": options.rerank,
                       "expand_query": options.expand_query, "time_boost": options.time_boost},
        }
    if options.pipeline_debug:
        response["pipeline_debug"] = {"stages": ctx.stages_debug, "search_mode": mode}

    return finish(response, ctx.results, retrieval_ms, ctx.stages_debug)
