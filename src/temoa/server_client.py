"""CLI side of the warm-cache server (DEC-105).

search_via_server() sends one /search request carrying this process's code
fingerprint. Anything short of a matching 200 raises ServerUnavailable with
a reason, and the CLI searches in-process instead.
"""
from __future__ import annotations

import json
import os
from typing import Optional

from .fingerprint import HEADER, code_fingerprint
from .search_core import SearchOptions

CONNECT_TIMEOUT = 0.2   # seconds; refused connections fail at once anyway
READ_TIMEOUT = 60.0     # a reranked search on a warm server takes ~1 s
NO_SERVER_ENV = "TEMOA_NO_SERVER"


class ServerUnavailable(Exception):
    """The server could not be used; str(e) says why."""


def server_disabled() -> bool:
    return os.environ.get(NO_SERVER_ENV, "") not in ("", "0")


def server_url(config) -> str:
    host = config.server_host
    if host in ("0.0.0.0", "::", ""):
        host = "127.0.0.1"
    return f"http://{host}:{config.server_port}"


def to_params(query: str, options: SearchOptions, vault: Optional[str],
              caller: Optional[str] = None, session: Optional[str] = None) -> dict:
    """SearchOptions -> /search query params (lists as JSON, bools as text)."""
    params = {
        "q": query,
        "limit": options.limit,
        "min_score": options.min_score,
        "hybrid": options.hybrid,
        "bm25_only": options.bm25_only,
        "rerank": options.rerank,
        "expand_query": options.expand_query,
        "time_boost": options.time_boost,
    }
    for name in ("include_types", "exclude_types", "include_props", "exclude_props",
                 "include_tags", "exclude_tags", "include_paths", "exclude_paths",
                 "include_files", "exclude_files"):
        value = getattr(options, name)
        if value:
            params[name] = json.dumps(value)
    if vault:
        params["vault"] = vault
    if caller:
        params["caller"] = caller
    if session:
        params["session"] = session
    return {k: (str(v).lower() if isinstance(v, bool) else v) for k, v in params.items()}


def _http_get(url: str, params: dict, headers: dict):
    """Returns (status_code, json body or None). Tests replace this."""
    import requests
    try:
        resp = requests.get(url, params=params, headers=headers,
                            timeout=(CONNECT_TIMEOUT, READ_TIMEOUT))
    except requests.ConnectionError:
        raise ServerUnavailable("server not running")
    except requests.Timeout:
        raise ServerUnavailable("server timed out")
    except requests.RequestException as e:
        raise ServerUnavailable(f"server request failed: {e}")
    try:
        body = resp.json()
    except ValueError:
        body = None
    return resp.status_code, body


def search_via_server(config, query: str, options: SearchOptions,
                      vault: Optional[str] = None, caller: Optional[str] = None,
                      session: Optional[str] = None) -> dict:
    status, body = _http_get(
        server_url(config) + "/search",
        to_params(query, options, vault, caller, session),
        {HEADER: code_fingerprint()},
    )
    if status == 409:
        raise ServerUnavailable("server is running different code; restart it")
    if status != 200 or not isinstance(body, dict):
        detail = body.get("detail") if isinstance(body, dict) else None
        raise ServerUnavailable(f"server returned {status}" + (f": {detail}" if detail else ""))
    if body.get("served_by") != "server":
        # predates fingerprint checks, so it may be running anything
        raise ServerUnavailable("server is running different code; restart it")
    return body
