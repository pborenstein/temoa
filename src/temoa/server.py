"""Temoa search server — pure JSON API, no UI."""
import logging
import math
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from .__version__ import __version__
from .client_cache import ClientCache
from .config import Config, ConfigError
from .query_expansion import QueryExpander
from .rate_limiter import RateLimiter
from .reranker import CrossEncoderReranker
from .fingerprint import HEADER as FINGERPRINT_HEADER, code_fingerprint
from .search_core import SearchOptions, SearchServices, build_time_scorer, run_search
from .search_log import SearchLog, search_log_path
from .storage import derive_storage_dir, get_vault_metadata
from .synthesis import SynthesisClient, SynthesisError

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


# --------------------------------------------------------------------------- #
# JSON safety
# --------------------------------------------------------------------------- #

def sanitize_unicode(obj):
    """Recursively replace Unicode surrogates and non-finite floats."""
    if isinstance(obj, str):
        return obj.encode("utf-8", errors="replace").decode("utf-8")
    elif isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    elif isinstance(obj, dict):
        return {k: sanitize_unicode(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [sanitize_unicode(item) for item in obj]
    elif isinstance(obj, tuple):
        return tuple(sanitize_unicode(item) for item in obj)
    return obj


# --------------------------------------------------------------------------- #
# Rate limiting (module-level singleton)
# --------------------------------------------------------------------------- #

rate_limiter = RateLimiter()


def _check_rate_limit(request: Request, action: str, config: Config) -> None:
    rate_limits = config._config.get("rate_limits", {})
    defaults = {"search": 1000, "reindex": 5}
    max_req = rate_limits.get(f"{action}_per_hour", defaults.get(action, 100))
    ip = request.client.host if request.client else "unknown"
    if not rate_limiter.check_limit(ip, action, max_requests=max_req):
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded for {action}. Max {max_req}/hour.",
        )


# --------------------------------------------------------------------------- #
# Lifespan
# --------------------------------------------------------------------------- #

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=" * 60)
    logger.info("Temoa server starting...")

    try:
        config = Config()
        logger.info("  ✓ Configuration loaded")

        cache_size = config._config.get("server", {}).get("client_cache_size", 3)
        client_cache = ClientCache(max_size=cache_size)
        logger.info(f"  ✓ Client cache initialized (max_size={cache_size})")

        # Pre-warm default vault
        logger.info("  ⏳ Pre-warming default vault (may take 10-20s)...")
        default_vault = config.get_default_vault()
        default_vault_path = Path(default_vault["path"]).expanduser().resolve()
        default_storage_dir = derive_storage_dir(
            default_vault_path, config.vault_path, config.storage_dir
        )
        client_cache.get(
            vault_path=default_vault_path,
            model=default_vault.get("model") or config.default_model,
            storage_dir=default_storage_dir,
        )
        logger.info("  ✓ Default vault client ready")

        logger.info("  ⏳ Loading cross-encoder model (may take 2-3s)...")
        reranker = CrossEncoderReranker()
        logger.info("  ✓ Cross-encoder reranker ready")

        query_expander = QueryExpander(max_expansion_terms=3)
        logger.info("  ✓ Query expander initialized")

        time_scorer = build_time_scorer(config)
        logger.info(f"  ✓ Code fingerprint {code_fingerprint()}")
        logger.info("  ✓ Time-aware scorer initialized")

        search_log = SearchLog(search_log_path(default_storage_dir))
        await search_log.init()
        logger.info("  ✓ Search log initialized")

        app.state.config = config
        app.state.client_cache = client_cache
        app.state.reranker = reranker
        app.state.query_expander = query_expander
        app.state.time_scorer = time_scorer
        app.state.search_log = search_log

        logger.info("=" * 60)
        logger.info("Temoa server ready")
        logger.info(f"  Vault:  {config.vault_path}")
        logger.info(f"  Model:  {default_vault.get('model') or config.default_model}")
        logger.info(f"  Server: http://{config.server_host}:{config.server_port}")
        logger.info("=" * 60)

    except (ConfigError, SynthesisError, IOError, OSError, ImportError, RuntimeError) as e:
        logger.error(f"Failed to initialize server: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error during initialization: {e}", exc_info=True)
        raise

    yield

    logger.info("Temoa server shutting down...")


# --------------------------------------------------------------------------- #
# App
# --------------------------------------------------------------------------- #

app = FastAPI(
    title="Temoa",
    description="Local semantic search for Obsidian vaults",
    version=__version__,
    lifespan=lifespan,
)

# --------------------------------------------------------------------------- #
# Vault helper
# --------------------------------------------------------------------------- #

def _get_client(request: Request, vault: Optional[str] = None) -> tuple[SynthesisClient, Path, str]:
    config: Config = request.app.state.config
    client_cache: ClientCache = request.app.state.client_cache

    vault_config = config.find_vault(vault) if vault else config.get_default_vault()
    if vault and vault_config is None:
        raise HTTPException(status_code=404, detail=f"Vault not found: {vault!r}")

    vault_path = Path(vault_config["path"]).expanduser().resolve()
    vault_name = vault_config["name"]
    vault_model = vault_config.get("model") or config.default_model
    storage_dir = derive_storage_dir(vault_path, config.vault_path, config.storage_dir)

    client = client_cache.get(
        vault_path=vault_path,
        model=vault_model,
        storage_dir=storage_dir,
    )
    return client, vault_path, vault_name


# --------------------------------------------------------------------------- #
# Endpoints
# --------------------------------------------------------------------------- #

# Handlers that only do blocking work are plain `def`: FastAPI runs them on
# worker threads, so a slow search or a reindex never stalls the event loop.
# /search stays async for the search log and hands its blocking part to a thread.

@app.get("/health")
def health(request: Request, vault: Optional[str] = None):
    config: Config = request.app.state.config
    try:
        synthesis, vault_path, vault_name = _get_client(request, vault)
        stats = synthesis.get_stats()
        return JSONResponse(content={
            "status": "healthy",
            "synthesis": "connected",
            "model": synthesis.model_name,
            "vault": str(vault_path),
            "vault_name": vault_name,
            "files_indexed": stats.get("total_files") or stats.get("file_count", 0),
            "code_fingerprint": code_fingerprint(),
        })
    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        return JSONResponse(status_code=503, content={
            "status": "unhealthy",
            "synthesis": "error",
            "error": str(e),
        })


@app.get("/vaults")
def list_vaults(request: Request):
    config: Config = request.app.state.config
    vaults = []
    for vc in config.get_all_vaults():
        vault_path = Path(vc["path"]).expanduser().resolve()
        storage_dir = derive_storage_dir(vault_path, config.vault_path, config.storage_dir)
        metadata = get_vault_metadata(storage_dir, vc.get("model") or config.default_model)
        vaults.append({
            "name": vc["name"],
            "path": str(vault_path),
            "is_default": vc.get("is_default", False),
            "indexed": metadata is not None,
            "file_count": metadata.get("file_count", 0) if metadata else 0,
        })
    return JSONResponse(content={
        "vaults": vaults,
        "default_vault": config.get_default_vault()["name"],
    })


@app.get("/config")
def get_config(request: Request):
    config: Config = request.app.state.config
    vaults_config = {}
    for vc in config.get_all_vaults():
        vaults_config[vc["name"]] = {
            "name": vc["name"],
            "path": vc["path"],
            "enable_chunking": vc.get("enable_chunking", False),
            "chunk_size": vc.get("chunk_size", 2000),
            "chunk_overlap": vc.get("chunk_overlap", 400),
            "chunk_threshold": vc.get("chunk_threshold", 4000),
            "is_default": vc.get("is_default", False),
        }
    return JSONResponse(content={
        "vaults": vaults_config,
        "default_vault": config.get_default_vault()["name"],
        "default_model": config.default_model,
        "hybrid_enabled": config.hybrid_search_enabled,
        "version": __version__,
    })


@app.get("/models")
def list_models(request: Request):
    try:
        synthesis, _, _ = _get_client(request)
        return JSONResponse(content={"models": synthesis.list_available_models()})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats")
def stats(request: Request, vault: Optional[str] = None):
    try:
        synthesis, vault_path, vault_name = _get_client(request, vault)
        data = synthesis.get_stats()
        data["vault"] = {"name": vault_name, "path": str(vault_path)}
        return JSONResponse(content=sanitize_unicode(data))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/reindex")
def reindex(
    request: Request,
    vault: Optional[str] = Query(default=None),
    force: bool = Query(default=True),
    enable_chunking: Optional[bool] = Query(default=None, description="Default: index.enable_chunking in config"),
    chunk_size: int = Query(default=2000),
    chunk_overlap: int = Query(default=400),
    chunk_threshold: int = Query(default=4000),
):
    config: Config = request.app.state.config
    _check_rate_limit(request, "reindex", config)
    if enable_chunking is None:
        enable_chunking = bool(config._config.get("index", {}).get("enable_chunking", False))

    try:
        synthesis, vault_path, vault_name = _get_client(request, vault)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    if not synthesis.reindex_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail=f"A reindex of {vault_name!r} is already running")
    try:
        logger.info(f"Reindex: vault={vault_name!r} force={force} chunking={enable_chunking}")

        # Searches keep running meanwhile on the index they loaded; the
        # embedding store and BM25 pick up the new files on their next search,
        # so the cached client (and its loaded model) stays.
        result = synthesis.reindex(
            force=force,
            enable_chunking=enable_chunking,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            chunk_threshold=chunk_threshold,
        )

        result["vault"] = {"name": vault_name, "path": str(vault_path)}
        return JSONResponse(content=result)

    except SynthesisError as e:
        raise HTTPException(status_code=500, detail=f"Reindex failed: {e}")
    except Exception as e:
        logger.error(f"Unexpected reindex error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal error: {e}")
    finally:
        synthesis.reindex_lock.release()


@app.get("/search")
async def search(
    request: Request,
    q: str = Query(..., min_length=1, description="Search query"),
    vault: Optional[str] = Query(default=None),
    limit: Optional[int] = Query(default=None, ge=1, le=1000),
    min_score: float = Query(default=0.3, ge=0.0, le=1.0),
    include_types: Optional[str] = Query(default=None, description='JSON array: ["gleaning","article"]'),
    exclude_types: Optional[str] = Query(default=None, description='JSON array: ["daily"]'),
    include_props: Optional[str] = Query(default=None, description='JSON array: [{"prop":"type","value":"note"}]'),
    exclude_props: Optional[str] = Query(default=None),
    include_tags: Optional[str] = Query(default=None, description='JSON array: ["python","ai"]'),
    exclude_tags: Optional[str] = Query(default=None),
    include_paths: Optional[str] = Query(default=None),
    exclude_paths: Optional[str] = Query(default=None),
    include_files: Optional[str] = Query(default=None),
    exclude_files: Optional[str] = Query(default=None),
    hybrid: Optional[bool] = Query(default=None),
    bm25_only: bool = Query(default=False, description="Keyword search only; skips the post-retrieval pipeline"),
    rerank: bool = Query(default=True),
    expand_query: bool = Query(default=False),
    time_boost: bool = Query(default=True),
    harness: bool = Query(default=False, description="Include per-result score breakdown"),
    pipeline_debug: bool = Query(default=False),
    caller: str = Query(default="http", max_length=64, description="Who is asking, for the search log"),
    session: Optional[str] = Query(default=None, max_length=128, description="Agent session id, for the search log"),
):
    config: Config = request.app.state.config

    # The CLI sends its code fingerprint; refuse (without searching or
    # logging) when it differs, so the CLI falls back to in-process search
    client_fp = request.headers.get(FINGERPRINT_HEADER)
    if client_fp and client_fp != code_fingerprint():
        return JSONResponse(status_code=409, content={
            "detail": "server is running different code; restart it",
            "server_fingerprint": code_fingerprint(),
        })

    _check_rate_limit(request, "search", config)

    import json

    def _parse_json_list(raw: Optional[str]) -> list:
        if not raw:
            return []
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, list) else []
        except (json.JSONDecodeError, ValueError):
            return []

    try:
        synthesis, vault_path, vault_name = await run_in_threadpool(_get_client, request, vault)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    options = SearchOptions(
        limit=limit or config.search_default_limit,
        min_score=min_score,
        hybrid=hybrid if hybrid is not None else config.hybrid_search_enabled,
        bm25_only=bm25_only,
        rerank=rerank,
        expand_query=expand_query,
        time_boost=time_boost,
        include_types=_parse_json_list(include_types),
        exclude_types=_parse_json_list(exclude_types),
        include_props=_parse_json_list(include_props),
        exclude_props=_parse_json_list(exclude_props),
        include_tags=_parse_json_list(include_tags),
        exclude_tags=_parse_json_list(exclude_tags),
        include_paths=_parse_json_list(include_paths),
        exclude_paths=_parse_json_list(exclude_paths),
        include_files=_parse_json_list(include_files),
        exclude_files=_parse_json_list(exclude_files),
        harness=harness,
        pipeline_debug=pipeline_debug,
    )
    services = SearchServices(
        reranker=request.app.state.reranker,
        time_scorer=request.app.state.time_scorer,
        query_expander=request.app.state.query_expander,
    )
    outcome = await run_in_threadpool(
        run_search, synthesis, q, options,
        config=config, vault_path=vault_path, vault_name=vault_name, services=services,
    )

    search_log: SearchLog = request.app.state.search_log
    log_id = await search_log.log_search(**outcome.log_fields(
        query=q, vault=vault_name, options=options,
        caller=caller, session=session, served_by="server",
    ))

    return JSONResponse(content=sanitize_unicode({
        **outcome.response, "served_by": "server", "log_id": log_id,
    }))
