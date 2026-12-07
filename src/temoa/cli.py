#!/usr/bin/env python3
"""Temoa CLI - Command-line interface for Temoa semantic search server"""
import json
import logging
import sys
from pathlib import Path
import click
import uvicorn

from .__version__ import __version__

logging.basicConfig(level=logging.WARNING, format="%(message)s")
logging.getLogger("temoa.synthesis").setLevel(logging.WARNING)
logging.getLogger("src.embeddings").setLevel(logging.WARNING)
logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
logging.getLogger("nahuatl_frontmatter").setLevel(logging.ERROR)


@click.group()
@click.version_option(version=__version__)
def main():
    """Local semantic search for Obsidian vaults.

    \b
    Setup:
      temoa index               # build embedding index (first run)
      temoa server              # warm server; normally run by launchd

    \b
    Daily use:
      temoa search "query"      # uses the server if running, else searches locally
      temoa reindex             # pick up new and changed files
      temoa log                 # recent searches with their ids

    \b
    Reference: docs/CLI.md
    """
    pass


@main.command()
@click.option('--host', default=None, help='Server host (default: from config)')
@click.option('--port', default=None, type=int, help='Server port (default: from config)')
@click.option('--reload', is_flag=True, help='Enable auto-reload for development')
@click.option('--log-level', default='info',
              type=click.Choice(['critical', 'error', 'warning', 'info', 'debug']),
              help='Logging level')
def server(host, port, reload, log_level):
    """Start the search API server."""
    import socket
    from .config import Config

    config = Config()
    server_host = host or config.server_host
    server_port = port or config.server_port

    addresses = []
    try:
        import netifaces
        addresses.append("localhost")
        for interface in netifaces.interfaces():
            addrs = netifaces.ifaddresses(interface)
            if netifaces.AF_INET in addrs:
                for addr_info in addrs[netifaces.AF_INET]:
                    ip = addr_info.get('addr')
                    if ip and ip != '127.0.0.1':
                        addresses.append(ip)
    except Exception:
        try:
            addrs = socket.getaddrinfo(socket.gethostname(), None)
            for addr in addrs:
                if addr[0] == socket.AF_INET:
                    ip = addr[4][0]
                    if ip != "127.0.0.1":
                        addresses.append(ip)
        except Exception:
            pass

    if not addresses:
        addresses = ["localhost"]

    log_config = uvicorn.config.LOGGING_CONFIG
    log_config["formatters"]["default"]["fmt"] = '%(asctime)s %(levelprefix)s %(message)s'
    log_config["formatters"]["default"]["datefmt"] = '%Y-%m-%d %H:%M:%S'
    log_config["formatters"]["access"]["fmt"] = '%(asctime)s %(levelprefix)s %(client_addr)s - "%(request_line)s" %(status_code)s'
    log_config["formatters"]["access"]["datefmt"] = '%Y-%m-%d %H:%M:%S'

    addr_str = " or ".join([f"http://{addr}:{server_port}/" for addr in addresses])
    click.echo(f"Temoa server starting at {addr_str}")

    uvicorn.run(
        "temoa.server:app",
        host=server_host,
        port=server_port,
        reload=reload,
        log_level=log_level,
        log_config=log_config
    )


def _parse_props(ctx, param, values):
    """KEY=VALUE pairs -> [{"prop": KEY, "value": VALUE}]."""
    props = []
    for raw in values:
        key, sep, value = raw.partition("=")
        if not sep or not key.strip() or not value.strip():
            raise click.BadParameter(f"expected KEY=VALUE, got {raw!r}")
        props.append({"prop": key.strip(), "value": value.strip()})
    return props


def _split_repeated(values):
    """Repeatable option whose values may also be comma-separated."""
    return [v.strip() for raw in values for v in raw.split(",") if v.strip()]


def _resolve_vault(config, vault):
    """--vault (a folder; None for the configured vault) as a VaultTarget."""
    from .exceptions import ConfigError
    from .storage import resolve_vault
    try:
        return resolve_vault(config, vault)
    except ConfigError as e:
        raise click.BadParameter(str(e), param_hint="--vault")


COMPACT_TOP = ("query", "total", "search_mode", "expanded_query", "served_by", "log_id", "judge")


def _ranking_score(result: dict):
    """The score that set the result's order: blend, reranker, fused rank, similarity, or keyword."""
    for key in ("blend_score", "cross_encoder_score", "rrf_score", "similarity_score", "bm25_score"):
        if result.get(key) is not None:
            return round(float(result[key]), 3)
    return None


def compact_result(result: dict) -> dict:
    """The fields an agent acts on: where the note is, what it is, and what matched."""
    fm = result.get("frontmatter") or {}
    created = fm.get("created") or result.get("created_date")
    out = {
        "path": result.get("relative_path"),
        "title": result.get("title"),
        "type": fm.get("type"),
        "description": result.get("description"),
        "excerpt": result.get("excerpt"),
        "section": result.get("section"),
        "line": result.get("line"),
        "tags": result.get("tags") or None,
        "created": str(created)[:10] if created else None,
        "score": _ranking_score(result),
    }
    if out["excerpt"] and out["description"]:
        # A gleaning's body often repeats its description; say it once
        from .excerpts import clean
        head = clean(out["excerpt"]).lstrip(".")[:60]
        if head and head in clean(out["description"]):
            out["excerpt"] = None
    return {k: v for k, v in out.items() if v not in (None, "")}


def compact_response(data: dict) -> dict:
    """Search response for --json: the top-level fields an agent uses, compact results."""
    out = {k: data[k] for k in COMPACT_TOP if data.get(k) is not None}
    out["results"] = [compact_result(r) for r in data.get("results", [])]
    return out


@main.command()
@click.argument('query')
@click.option('--limit', '-n', default=10, type=int, help='Number of results (default: 10)')
@click.option('--min-score', '-s', default=None, type=float, help='Minimum similarity score for semantic search (0.0-1.0; default 0.3, or 0 with a filter)')
@click.option('--type', '-t', 'include_types', default=None, help='Include only these types (comma-separated, e.g. "gleaning,article")')
@click.option('--exclude-type', '-x', 'exclude_types', default=None, help='Exclude these types (comma-separated, e.g. "daily")')
@click.option('--path', '-p', 'include_paths', multiple=True, help='Search only files whose vault-relative path contains this text; repeatable. Filters before search, unlike --type')
@click.option('--exclude-path', 'exclude_paths', multiple=True, help='Drop results whose vault-relative path contains this text; repeatable')
@click.option('--file', 'include_files', multiple=True, help='Search only files whose name contains this text; repeatable. Filters before search')
@click.option('--exclude-file', 'exclude_files', multiple=True, help='Drop results whose file name contains this text; repeatable')
@click.option('--tag', 'include_tags', multiple=True, help='Keep only results with any of these frontmatter tags; repeatable or comma-separated. Filters after retrieval, like --type')
@click.option('--exclude-tag', 'exclude_tags', multiple=True, help='Drop results with any of these frontmatter tags; repeatable or comma-separated')
@click.option('--prop', 'include_props', multiple=True, callback=_parse_props, metavar='KEY=VALUE', help='Keep only results whose frontmatter KEY equals VALUE (case-insensitive; list properties match any item); repeatable, any match keeps. Filters after retrieval')
@click.option('--exclude-prop', 'exclude_props', multiple=True, callback=_parse_props, metavar='KEY=VALUE', help='Drop results whose frontmatter KEY equals VALUE; repeatable')
@click.option('--hybrid/--semantic', default=None, help='Hybrid (BM25 + semantic, the default) or semantic only')
@click.option('--rerank/--no-rerank', default=True, help='Use cross-encoder re-ranking (default: enabled)')
@click.option('--expand/--no-expand', 'expand_query', default=False, help='Expand short queries with TF-IDF terms')
@click.option('--time-boost/--no-time-boost', 'time_boost', default=True, help='Boost recent documents')
@click.option('--bm25-only', is_flag=True, help='Use BM25 keyword search only')
@click.option('--json', 'output_json', is_flag=True, help='Output as JSON: per result path, title, type, description, excerpt, section, line, tags, created, score')
@click.option('--full', 'full_json', is_flag=True, help='With --json: every field, including full frontmatter and each score')
@click.option('--local', is_flag=True, help='Search in this process; skip the warm server (also TEMOA_NO_SERVER=1)')
@click.option('--session', default=None, help='Session id for the search log (default: TEMOA_SESSION, then CLAUDE_CODE_SESSION_ID)')
@click.option('--vault', default=None, type=click.Path(exists=True, file_okay=False), help='Another folder of notes (default: the configured vault)')
def search(query, limit, min_score, include_types, exclude_types, include_paths, exclude_paths,
           include_files, exclude_files, include_tags, exclude_tags, include_props, exclude_props, hybrid, rerank, expand_query, time_boost, bm25_only, output_json, full_json, local, session, vault):
    """Search the vault by meaning.

    Uses the warm server when it is running the same code, otherwise
    searches in this process (and says why on stderr).

    \b
    Examples:
      temoa search "semantic search"
      temoa search "tailscale networking" --hybrid
      temoa search "saved articles" --type gleaning
      temoa search "topic" --exclude-type daily
      temoa search "prayer" --path L/Formulations/
      temoa search "bread" --tag recipes --exclude-path Daily/
      temoa search "essays" --prop author="[[Ed Conway]]"
      temoa search "agent" --file CLAUDE
      temoa search "AI tools" --min-score 0.5
      temoa search "obsidian" --json
    """
    from .config import Config
    from .synthesis import SynthesisClient
    from .search_core import SearchOptions, run_search
    from .server_client import ServerUnavailable, search_via_server, server_disabled

    config = Config()
    target = _resolve_vault(config, vault)
    vault_path, storage_dir, vault_name = target.path, target.storage_dir, target.name

    def split_list(raw):
        return [t.strip() for t in raw.split(",") if t.strip()] if raw else []

    # For the search log: who asked, and which agent session (links to its transcript)
    import os
    caller = os.environ.get("TEMOA_CALLER") or "cli"
    session = session or os.environ.get("TEMOA_SESSION") or os.environ.get("CLAUDE_CODE_SESSION_ID") or None

    try:
        options = SearchOptions(
            limit=limit,
            min_score=min_score,
            hybrid=hybrid if hybrid is not None else config.hybrid_search_enabled,
            bm25_only=bm25_only,
            rerank=rerank,
            expand_query=expand_query,
            time_boost=time_boost,
            include_types=split_list(include_types),
            exclude_types=split_list(exclude_types),
            include_paths=list(include_paths),
            exclude_paths=list(exclude_paths),
            include_files=list(include_files),
            exclude_files=list(exclude_files),
            include_tags=_split_repeated(include_tags),
            exclude_tags=_split_repeated(exclude_tags),
            include_props=include_props,
            exclude_props=exclude_props,
        )
        # Warm server first (DEC-105); it logs the searches it answers.
        # It serves only the configured vault (DEC-114); another folder searches here.
        result_data = None
        if not local and not server_disabled() and target.is_configured:
            try:
                result_data = search_via_server(config, query, options,
                                                caller=caller, session=session)
            except ServerUnavailable as e:
                click.echo(f"temoa: searching locally ({e})", err=True)

        if result_data is None:
            client = SynthesisClient(
                vault_path=vault_path,
                model=target.model,
                storage_dir=storage_dir
            )
            outcome = run_search(
                client, query, options,
                config=config, vault_path=vault_path, vault_name=vault_name,
            )
            from .search_log import SearchLog as _SearchLog, search_log_path as _search_log_path
            _log = _SearchLog(_search_log_path(storage_dir))
            _log.init()
            log_id = _log.log_search(**outcome.log_fields(
                query=query, vault=vault_name, options=options,
                caller=caller, session=session, served_by="local",
            ))
            result_data = {**outcome.response, "served_by": "local", "log_id": log_id}

        results = result_data.get('results', [])
        original_query = query
        expanded_query_str = result_data.get('expanded_query')

        # Agents run `temoa search` directly, without the skill that asks for
        # judgments, so the output itself says how to record one
        log_id = result_data.get('log_id')
        judge_cmd = (f"temoa judge {log_id} --used PATH --irrelevant PATH --missed PATH"
                     if log_id is not None else None)

        if output_json:
            if judge_cmd:
                result_data = {**result_data, "judge": judge_cmd}
            if not full_json:
                result_data = compact_response(result_data)
            click.echo(json.dumps(result_data, indent=2, ensure_ascii=False))
        else:
            search_mode_str = result_data.get('search_mode', 'semantic')
            id_str = f" [search {log_id}]" if log_id is not None else ""
            if expanded_query_str:
                click.echo(f"\nSearch results for: {click.style(original_query, fg='cyan', bold=True)}{id_str}")
                click.echo(click.style(f"Expanded to: {expanded_query_str}", dim=True))
            else:
                click.echo(f"\nSearch results for: {click.style(query, fg='cyan', bold=True)} ({search_mode_str}){id_str}")
            if judge_cmd:
                click.echo(click.style(f"Once you know what helped, record it: {judge_cmd}", dim=True))
            click.echo()

            if not results:
                click.echo("No results found.")
                return

            for i, result in enumerate(results, 1):
                click.echo(f"{i}. {click.style(result.get('title', 'Untitled'), fg='green', bold=True)}")
                click.echo(f"   {result.get('relative_path', 'Unknown path')}")

                sim_score = result.get('similarity_score')
                bm25_score = result.get('bm25_score')

                if sim_score is not None and bm25_score is not None:
                    click.echo(f"   Semantic: {sim_score:.3f} | BM25: {bm25_score:.3f}")
                elif bm25_score is not None:
                    click.echo(f"   BM25: {bm25_score:.3f}")
                elif sim_score is not None:
                    click.echo(f"   Similarity: {sim_score:.3f}")

                if result.get('description'):
                    click.echo(f"   {click.style(result['description'].strip(), dim=True)}")
                if result.get('excerpt'):
                    where = f"line {result['line']}" if result.get('line') else ""
                    if result.get('section'):
                        where = f"{result['section']}, {where}" if where else result['section']
                    click.echo(f"   Match ({where}): {result['excerpt']}" if where
                               else f"   Match: {result['excerpt']}")

                if result.get('tags'):
                    tags_str = ', '.join(str(tag) for tag in result['tags'])
                    click.echo(f"   Tags: {tags_str}")
                click.echo()

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.option('--json', 'output_json', is_flag=True, help='Output as JSON')
@click.option('--vault', default=None, type=click.Path(exists=True, file_okay=False), help='Another folder of notes (default: the configured vault)')
def stats(output_json, vault):
    """Show index statistics."""
    from .config import Config
    from .synthesis import SynthesisClient

    config = Config()

    target = _resolve_vault(config, vault)
    vault_path, storage_dir = target.path, target.storage_dir

    try:
        client = SynthesisClient(
            vault_path=vault_path,
            model=target.model,
            storage_dir=storage_dir
        )

        statistics = client.get_stats()

        if output_json:
            click.echo(json.dumps(statistics, indent=2))
        else:
            click.echo("\nVault Statistics\n")
            click.echo(f"Vault path: {click.style(str(vault_path), fg='cyan')}")
            click.echo(f"Storage: {click.style(str(storage_dir), fg='cyan')}")

            total_files = statistics.get('total_files', 0)
            total_embeddings = statistics.get('num_embeddings', 0)
            has_error = 'error' in statistics

            if has_error or total_files == 0:
                click.echo(f"\nNo index found")
                click.echo("Run 'temoa index' to build the embedding index for your vault.")
            elif total_embeddings == 0 and total_files > 0:
                click.echo(f"\nIndex incomplete")
                click.echo(f"Files scanned: {total_files}")
                click.echo(f"Embeddings generated: 0")
                click.echo("\nRun 'temoa index' to generate embeddings for your vault.")
            else:
                model_name = statistics.get('model_info', {}).get('model_name', 'Unknown')
                click.echo(f"Model: {click.style(model_name, fg='green')}")
                click.echo(f"Files indexed: {click.style(str(total_files), fg='yellow')}")
                click.echo(f"Index entries: {click.style(str(total_embeddings), fg='green')} (chunks and whole notes)")

                if 'avg_content_length' in statistics:
                    click.echo(f"Avg content length: {statistics['avg_content_length']:.0f} chars")
                if 'total_tags' in statistics:
                    click.echo(f"Total tags: {statistics['total_tags']}")
                if 'directories' in statistics:
                    click.echo(f"Directories: {statistics['directories']}")

            click.echo()

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.option('--vault', default=None, type=click.Path(exists=True, file_okay=False), help='Another folder of notes (default: the configured vault)')
@click.option('--force', is_flag=True, help='Force overwrite if storage mismatch (DANGER)')
@click.option('--model', '-m', default=None, help='Embedding model to use (default: from config)')
@click.option('--enable-chunking/--no-chunking', default=None, help='Chunk large files (default: index.enable_chunking in config, else off)')
@click.option('--chunk-size', default=2000, type=int, help='Target chunk size in characters (default: 2000)')
@click.option('--chunk-overlap', default=400, type=int, help='Overlapping characters between chunks (default: 400)')
@click.option('--chunk-threshold', default=4000, type=int, help='Minimum file size before chunking (default: 4000)')
def index(vault, force, model, enable_chunking, chunk_size, chunk_overlap, chunk_threshold):
    """Build the full embedding index (first-time setup)."""
    from .config import Config
    from .synthesis import SynthesisClient
    from .storage import validate_storage_safe

    config = Config()
    if enable_chunking is None:
        enable_chunking = bool(config._config.get("index", {}).get("enable_chunking", False))

    target = _resolve_vault(config, vault)
    vault_path, storage_dir = target.path, target.storage_dir

    embedding_model = model or target.model

    validate_storage_safe(storage_dir, vault_path, "index", force, model=embedding_model)

    click.echo(f"Building index for: {vault_path}")
    click.echo(f"Storage directory: {storage_dir}")
    click.echo(f"Model: {embedding_model}")
    click.echo(click.style("This may take a few minutes for large vaults...", fg='yellow'))
    click.echo()

    try:
        client = SynthesisClient(
            vault_path=vault_path,
            model=embedding_model,
            storage_dir=storage_dir
        )
        from .config import apply_index_settings
        strategy = apply_index_settings(client, config)

        if enable_chunking:
            click.echo(f"Chunking: {strategy}, size={chunk_size}, overlap={chunk_overlap}, threshold={chunk_threshold}")
            click.echo()

        with click.progressbar(length=100, label='Indexing') as bar:
            result = client.reindex(
                force=True,
                enable_chunking=enable_chunking,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                chunk_threshold=chunk_threshold
            )
            bar.update(100)

        click.echo(f"\nIndex built successfully")
        click.echo(f"Files indexed: {result.get('total_files', result.get('files_indexed', 'Unknown'))}")
        click.echo(f"Index entries: {result.get('files_indexed', 'Unknown')}")
        if enable_chunking and result.get('total_chunks'):
            click.echo(f"Chunks: {result.get('total_chunks', 'Unknown')}")
        click.echo(f"Model: {result.get('model', 'Unknown')}")

    except Exception as e:
        click.echo(f"\nError: {e}", err=True)
        sys.exit(1)


@main.command()
@click.option('--vault', default=None, type=click.Path(exists=True, file_okay=False), help='Another folder of notes (default: the configured vault)')
@click.option('--force', is_flag=True, help='Force overwrite if storage mismatch (DANGER)')
@click.option('--model', '-m', default=None, help='Embedding model to use (default: from config)')
@click.option('--enable-chunking/--no-chunking', default=None, help='Chunk large files (default: index.enable_chunking in config, else off)')
@click.option('--chunk-size', default=2000, type=int, help='Target chunk size in characters (default: 2000)')
@click.option('--chunk-overlap', default=400, type=int, help='Overlapping characters between chunks (default: 400)')
@click.option('--chunk-threshold', default=4000, type=int, help='Minimum file size before chunking (default: 4000)')
@click.option('--log-format', is_flag=True, help='Output a single timestamped markdown line (for cron logs)')
def reindex(vault, force, model, enable_chunking, chunk_size, chunk_overlap, chunk_threshold, log_format):
    """Update the index incrementally (new and modified files only)."""
    from .config import Config
    from .synthesis import SynthesisClient
    from .storage import validate_storage_safe

    config = Config()
    if enable_chunking is None:
        enable_chunking = bool(config._config.get("index", {}).get("enable_chunking", False))

    target = _resolve_vault(config, vault)
    vault_path, storage_dir = target.path, target.storage_dir

    embedding_model = model or target.model

    validate_storage_safe(storage_dir, vault_path, "reindex", force, model=embedding_model)

    if not log_format:
        click.echo(f"Re-indexing vault: {vault_path}")
        click.echo(f"Storage directory: {storage_dir}")
        click.echo(f"Model: {embedding_model}")
        click.echo("Running incremental reindex (only changed files)...")
        if enable_chunking:
            click.echo(f"Chunking: size={chunk_size}, overlap={chunk_overlap}, threshold={chunk_threshold}")

    try:
        client = SynthesisClient(
            vault_path=vault_path,
            model=embedding_model,
            storage_dir=storage_dir
        )
        from .config import apply_index_settings
        apply_index_settings(client, config)

        if log_format:
            result = client.reindex(
                force=False,
                enable_chunking=enable_chunking,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                chunk_threshold=chunk_threshold,
                show_progress=False
            )
        else:
            with click.progressbar(length=100, label='Re-indexing') as bar:
                result = client.reindex(
                    force=False,
                    enable_chunking=enable_chunking,
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                    chunk_threshold=chunk_threshold,
                    show_progress=True
                )
                bar.update(100)

        new_f = result.get('files_new', 0)
        mod_f = result.get('files_modified', 0)
        del_f = result.get('files_deleted', 0)

        if log_format:
            import datetime
            ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            if 'files_new' in result:
                file_stats = f"+{new_f} new, ~{mod_f} modified, -{del_f} deleted"
            else:
                file_stats = f"{result.get('files_indexed', '?')} indexed"
            click.echo(f"## {ts} | reindex\n{file_stats}")
        else:
            click.echo(f"\nRe-indexing complete")
            if 'files_new' in result:
                click.echo(f"New files: {new_f}")
                click.echo(f"Modified files: {mod_f}")
                click.echo(f"Deleted files: {del_f}")
            else:
                click.echo(f"Files indexed: {result.get('files_indexed', 'Unknown')}")

    except Exception as e:
        if log_format:
            import datetime
            ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            click.echo(f"## {ts} | reindex | ERROR: {e}")
        else:
            click.echo(f"\nError: {e}", err=True)
        sys.exit(1)


@main.command()
def config():
    """Show current configuration."""
    from .config import Config

    try:
        cfg = Config()

        click.echo("\nTemoa Configuration\n")
        click.echo(f"Config file: {click.style(str(cfg.config_path), fg='cyan')}")
        click.echo()
        click.echo("Paths:")
        click.echo(f"  Vault: {cfg.vault_path}")
        click.echo(f"  Index: {cfg.index_path}")
        click.echo()
        click.echo("Server:")
        click.echo(f"  Host: {cfg.server_host}")
        click.echo(f"  Port: {cfg.server_port}")
        click.echo()
        click.echo("Search:")
        click.echo(f"  Default model: {cfg.default_model}")
        click.echo(f"  Default limit: {cfg.search_default_limit}")
        click.echo(f"  Max limit: {cfg.search_max_limit}")
        click.echo(f"  Timeout: {cfg.search_timeout}s")
        click.echo()

    except Exception as e:
        click.echo(f"Error loading config: {e}", err=True)
        sys.exit(1)


REVIEW_SHEET = Path("Utilities") / "temoa-review.md"  # Utilities/ is not indexed


def _review_context():
    """(vault root, search log) for the review commands."""
    from .config import Config
    from .search_log import SearchLog, search_log_path

    config = Config()
    log_path = search_log_path(config.storage_dir)
    if not log_path.exists():
        raise click.ClickException(f"no search log at {log_path}")
    return config.vault_path.expanduser().resolve(), log_path, SearchLog(log_path)


@main.group()
def review():
    """Grade judged searches in Obsidian, as judge "philip".

    \b
    temoa review sheet    # write Utilities/temoa-review.md in the vault
    (tick relevant notes in Obsidian, link missed ones)
    temoa review record   # store the marks, compare with the agents
    """


@review.command("sheet")
@click.option("--all", "include_done", is_flag=True, help="Include searches you have already graded")
@click.option("--force", is_flag=True, help="Overwrite an existing sheet")
def review_sheet(include_done, force):
    """Write the review sheet: searches other judges marked, unlabeled."""
    import sqlite3
    from datetime import date
    from .review import build_sheet, returned_paths

    vault, log_path, _ = _review_context()
    sheet = vault / REVIEW_SHEET
    if sheet.exists() and not force:
        raise click.ClickException(
            f"{REVIEW_SHEET} already exists; run 'temoa review record' first, or --force to replace it")

    db = sqlite3.connect(log_path)
    db.row_factory = sqlite3.Row
    done = {r[0] for r in db.execute("SELECT DISTINCT search_id FROM judgments WHERE judge = 'philip'")}
    rows = []
    for (sid,) in db.execute(
            "SELECT DISTINCT search_id FROM judgments WHERE judge != 'philip' ORDER BY search_id").fetchall():
        if sid in done and not include_done:
            continue
        search = db.execute("SELECT * FROM searches WHERE id = ?", (sid,)).fetchone()
        judged = {r[0] for r in db.execute(
            "SELECT path FROM judgments WHERE search_id = ? AND judge != 'philip'", (sid,))}
        rows.append({"search_id": sid, "query": search["query"],
                     "returned": returned_paths(dict(search)), "judged": judged})
    db.close()
    if not rows:
        click.echo("Nothing to review: every judged search is already graded (--all to redo).")
        return

    sheet.parent.mkdir(parents=True, exist_ok=True)
    sheet.write_text(build_sheet(rows, vault, date.today().isoformat()), encoding="utf-8")
    click.echo(f"Wrote {REVIEW_SHEET} with {len(rows)} searches. Open it in Obsidian, then run 'temoa review record'.")


@review.command("record")
@click.option("--dry-run", is_flag=True, help="Report without recording")
def review_record(dry_run):
    """Store the sheet's marks as "philip" judgments and compare with the others."""
    import sqlite3
    from .review import LinkResolver, agreement, judgments_from, parse_sheet, returned_paths

    vault, log_path, search_log = _review_context()
    sheet = vault / REVIEW_SHEET
    if not sheet.exists():
        raise click.ClickException(f"no {REVIEW_SHEET}; run 'temoa review sheet' first")

    db = sqlite3.connect(log_path)
    db.row_factory = sqlite3.Row
    resolver = LinkResolver(vault)
    totals = {"both_relevant": 0, "both_irrelevant": 0, "only_them": 0, "only_me": 0}
    to_record, problems, skipped, disagreements = [], [], 0, []
    for g in parse_sheet(sheet.read_text(encoding="utf-8")):
        if not g.graded:
            skipped += 1
            continue
        search = db.execute("SELECT * FROM searches WHERE id = ?", (g.search_id,)).fetchone()
        if search is None:
            problems.append(f"search {g.search_id}: not in the search log")
            continue
        judgments, probs = judgments_from(g, set(returned_paths(dict(search))), resolver)
        problems += probs
        to_record.append((g.search_id, judgments))
        others = {}
        for r in db.execute("SELECT path, verdict FROM judgments WHERE search_id = ? AND judge != 'philip'",
                            (g.search_id,)):
            # any other judge calling it relevant counts as relevant
            if r["verdict"] != "irrelevant" or r["path"] not in others:
                others[r["path"]] = "irrelevant" if r["verdict"] == "irrelevant" else "relevant"
        for k, v in agreement(g, others).items():
            totals[k] += v
        mine = set(g.relevant)
        for p, theirs in others.items():
            if theirs == "relevant" and p in g.not_relevant:
                disagreements.append(f"search {g.search_id}: they said relevant, you didn't: {p}")
            elif theirs == "irrelevant" and p in mine:
                disagreements.append(f"search {g.search_id}: you said relevant, they didn't: {p}")
    db.close()

    if problems:
        for p in problems:
            click.echo(p, err=True)
        raise click.ClickException("nothing recorded; fix the links above and run again")

    if not dry_run:
        search_log.init()
        for sid, judgments in to_record:
            if judgments:
                search_log.judge(sid, judgments, judge="philip")

    n = sum(len(j) for _, j in to_record)
    verb = "Would record" if dry_run else "Recorded"
    click.echo(f"{verb} {n} judgments for {len(to_record)} searches ({skipped} skipped).")
    compared = sum(totals.values())
    if compared:
        agree = totals["both_relevant"] + totals["both_irrelevant"]
        click.echo(f"\nAgreement with agent and harvest verdicts on {compared} notes: {agree} ({agree / compared:.0%})")
        click.echo(f"  both relevant {totals['both_relevant']}, both irrelevant {totals['both_irrelevant']}, "
                   f"only they said relevant {totals['only_them']}, only you said relevant {totals['only_me']}")
        for d in disagreements:
            click.echo(f"  {d}")


@main.command("judge")
@click.argument("search_id", type=int)
@click.option("--used", multiple=True, metavar="PATH", help="Returned by the search and useful; repeat for each path")
@click.option("--irrelevant", multiple=True, metavar="PATH", help="Returned by the search and not useful; repeat for each path")
@click.option("--missed", multiple=True, metavar="PATH", help="Relevant but not returned; repeat for each path")
@click.option("--found-by", default="grep", type=click.Choice(["grep", "web", "memory", "other"]),
              help="How the --missed paths were found (default: grep)")
@click.option("--judge", "judge_name", default="agent", help="Who is judging (default: agent; use philip for human judgments)")
@click.option("--session", default=None, help="Session id (default: TEMOA_SESSION, then CLAUDE_CODE_SESSION_ID)")
@click.option("--vault", default=None, type=click.Path(exists=True, file_okay=False), help="Another folder of notes (default: the configured vault)")
@click.option("--json", "output_json", is_flag=True, help="Output as JSON")
def judge(search_id, used, irrelevant, missed, found_by, judge_name, session, vault, output_json):
    """Record which results of a search helped.

    SEARCH_ID is the number temoa search prints as [search N] (log_id in
    --json). Paths are vault-relative, as in search results.

    \b
    Examples:
      temoa judge 642 --used "L/about learning.md"
      temoa judge 642 --used a.md --irrelevant b.md --missed c.md
      temoa judge 642 --missed "Daily/2026/06-June/2026-06-13-Sa.md" --found-by grep
    """
    import os
    from .config import Config
    from .search_log import SearchLog, search_log_path

    if not (used or irrelevant or missed):
        raise click.UsageError("give at least one of --used, --irrelevant, --missed")

    config = Config()
    target = _resolve_vault(config, vault)
    vault_path, storage_dir = target.path, target.storage_dir
    session = session or os.environ.get("TEMOA_SESSION") or os.environ.get("CLAUDE_CODE_SESSION_ID") or None

    log_path = search_log_path(storage_dir)
    if not log_path.exists():
        raise click.ClickException(f"no search log at {log_path}")
    search_log = SearchLog(log_path)

    search_log.init()
    row = search_log.get_search(search_id)
    if row is None:
        raise click.ClickException(f"no search with id {search_id}; temoa log lists recent ids")

    returned = {r.get("path") for r in json.loads(row.get("results") or "[]")}
    vault_root = vault_path.expanduser().resolve()

    def normalize(p: str) -> str:
        p = p.strip()
        if p.startswith("./"):
            p = p[2:]
        candidate = Path(p).expanduser()
        if candidate.is_absolute():
            try:
                p = str(candidate.resolve().relative_to(vault_root))
            except ValueError:
                pass
        return p

    judgments, problems = [], []
    for verdict, paths in (("used", used), ("irrelevant", irrelevant), ("missed", missed)):
        for raw in paths:
            p = normalize(raw)
            if not (vault_root / p).is_file():
                problems.append(f"{p}: not a file in the vault")
            elif verdict in ("used", "irrelevant") and p not in returned:
                problems.append(f"{p}: not among this search's results; use --missed if it is relevant")
            elif verdict == "missed" and p in returned:
                problems.append(f"{p}: was returned by this search; use --used or --irrelevant")
            else:
                judgments.append({
                    "path": p,
                    "verdict": verdict,
                    "found_by": "temoa" if verdict == "used" else (found_by if verdict == "missed" else None),
                })
    seen = {}
    for j in judgments:
        if j["path"] in seen and seen[j["path"]] != j["verdict"]:
            problems.append(f"{j['path']}: given two verdicts")
        seen[j["path"]] = j["verdict"]
    if problems:
        raise click.UsageError("nothing recorded:\n  " + "\n  ".join(problems))

    search_log.judge(search_id, judgments, judge=judge_name, session=session)

    if output_json:
        click.echo(json.dumps({"search_id": search_id, "query": row["query"], "judge": judge_name,
                               "recorded": judgments}, indent=2))
    else:
        counts = {v: sum(1 for j in judgments if j["verdict"] == v) for v in ("used", "irrelevant", "missed")}
        summary = ", ".join(f"{n} {v}" for v, n in counts.items() if n)
        click.echo(f"search {search_id} ({row['query']}): recorded {summary}")


@main.command("eval")
@click.option("--mode", type=click.Choice(["semantic", "hybrid", "both"]), default="both",
              help="Search mode(s) to replay (default: both)")
@click.option("--pool", "pools", multiple=True, type=int,
              help="Candidate pool to test; repeat to compare (0 = limit x 3 alone). Default: from config")
@click.option("--rerank/--no-rerank", default=True, help="Cross-encoder reranking (default: on)")
@click.option("--rerank-text", "rerank_texts", multiple=True, type=click.Choice(["title", "content"]),
              help="What the cross-encoder reads; repeat to compare. Default: from config")
@click.option("--rerank-model", "rerank_models", multiple=True,
              help="Cross-encoder to rerank with (Hugging Face name); repeat to compare. Default: from config")
@click.option("--time-boost/--no-time-boost", "time_boost", default=True, help="Recency boost (default: on)")
@click.option("--judge", "judges", multiple=True, help="Use only this judge's verdicts (agent, harvest, philip, claude); repeatable")
@click.option("--detail", is_flag=True, help="Show the rank of every relevant path, per search")
@click.option("--vault", default=None, type=click.Path(exists=True, file_okay=False), help="Another folder of notes (default: the configured vault)")
@click.option("--json", "output_json", is_flag=True, help="Output as JSON")
def eval_cmd(mode, pools, rerank, rerank_texts, rerank_models, time_boost, judges, detail, vault, output_json):
    """Replay judged searches and score how Temoa ranks the relevant notes.

    Each judged search's query runs again against the current index, once
    per configuration (mode x pool). Relevant notes are the search's
    --used and --missed judgments. Reports recall@10, MRR, and the flood
    rate (top 3 all judged irrelevant). Eval searches are not logged.

    \b
    Examples:
      temoa eval                         # semantic and hybrid, configured pool
      temoa eval --mode semantic --pool 0 --pool 100
      temoa eval --judge harvest --detail
      temoa eval --mode hybrid --rerank-model cross-encoder/ms-marco-MiniLM-L-6-v2 --rerank-model BAAI/bge-reranker-base
    """
    from .config import Config
    from .evaluation import K, ConfigScore, EvalConfig, score_query
    from .search_core import SearchOptions, SearchServices, build_time_scorer, run_search
    from .search_log import SearchLog, search_log_path
    from .synthesis import SynthesisClient

    config = Config()
    target = _resolve_vault(config, vault)
    vault_path, storage_dir, vault_name, vault_model = target.path, target.storage_dir, target.name, target.model
    vault_root = Path(vault_path).expanduser().resolve()

    log_path = search_log_path(storage_dir)
    if not log_path.exists():
        raise click.ClickException(f"no search log at {log_path}")
    search_log = SearchLog(log_path)

    search_log.init()
    judged = search_log.judged_searches(list(judges) or None)
    from .engine.vault_reader import glob_match
    excludes = (config._config.get("index", {}) or {}).get("exclude", []) or [] if target.is_configured else []
    gone = 0
    for s in judged:
        # Notes deleted since, or excluded from the index, can't be returned
        kept = {p for p in s["relevant"] if (vault_root / p).is_file()
                and not any(glob_match(p, x) for x in excludes)}
        gone += len(s["relevant"]) - len(kept)
        s["relevant"] = kept
    if not judged:
        raise click.ClickException("no judged searches; record some with temoa judge")

    modes = ["semantic", "hybrid"] if mode == "both" else [mode]
    configs = [EvalConfig(mode=m, pool=p, rerank=rerank, time_boost=time_boost, rerank_text=t, rerank_model=rm)
               for m in modes for p in (pools or [None]) for t in (rerank_texts or [None])
               for rm in (rerank_models or [None])]

    if not output_json:
        click.echo(f"Replaying {len(judged)} judged searches x {len(configs)} configuration(s)...", err=True)
    client = SynthesisClient(vault_path=vault_path, model=vault_model, storage_dir=storage_dir)
    time_scorer = build_time_scorer(config)
    rerankers = {}  # one model load per cross-encoder

    def services_for(cfg):
        if not cfg.rerank:
            return SearchServices(time_scorer=time_scorer)
        from .reranker import CrossEncoderReranker, rerank_model_name
        name = cfg.rerank_model or rerank_model_name(config)
        if name not in rerankers:
            rerankers[name] = CrossEncoderReranker(name)
        return SearchServices(reranker=rerankers[name], time_scorer=time_scorer)

    scores = []
    for cfg in configs:
        cs = ConfigScore(cfg)
        services = services_for(cfg)
        for s in judged:
            options = SearchOptions(limit=K, hybrid=cfg.mode == "hybrid", rerank=cfg.rerank,
                                    time_boost=cfg.time_boost, candidate_pool=cfg.pool,
                                    rerank_text=cfg.rerank_text)
            outcome = run_search(client, s["query"], options, config=config,
                                 vault_path=vault_path, vault_name=vault_name, services=services)
            cs.search_ms.append(outcome.total_ms)
            returned = [r.get("relative_path") for r in outcome.results]
            cs.queries.append(score_query(s["search_id"], s["query"], returned,
                                          s["relevant"], s["irrelevant"]))
        scores.append(cs)

    if output_json:
        click.echo(json.dumps({"searches": len(judged), "judges": sorted(judges) or "all",
                               "relevant_paths_missing": gone,
                               "configs": [c.to_dict() for c in scores]}, indent=2))
        return

    width = max(len(c.config.label()) for c in scores)
    click.echo(f"\n{'Configuration':<{width}}  Searches  recall@{K}   MRR    Flood  Median")
    for c in scores:
        flood = f"{sum(q.flooded for q in c.queries if q.flooded)}/{c.flood_counted}" if c.flood_counted else "-"
        median = f"{c.median_ms / 1000:.2f}s" if c.median_ms is not None else "-"
        click.echo(f"{c.config.label():<{width}}  {c.n:>8}  {c.recall:>9.3f}  {c.mrr:.3f}  {flood:>5}  {median:>6}")
    if gone:
        click.echo(f"\n{gone} judged path(s) deleted from the vault or excluded from the index were left out.")

    if detail:
        for c in scores:
            click.echo(f"\n{c.config.label()}")
            for q in c.queries:
                ranks = ", ".join(f"{r if r else '-'}" for r in q.ranks.values()) or "none relevant"
                click.echo(f"  {q.search_id:>5}  R={q.recall:.2f}  RR={q.rr:.2f}  [{ranks}]  {q.query[:60]}")
    click.echo()


@main.command("log")
@click.option("--vault", default=None, type=click.Path(exists=True, file_okay=False), help="Another folder of notes (default: the configured vault)")
@click.option("--recent", "-n", default=20, type=int, help="Show N most recent searches (default: 20)")
@click.option("--stats", "show_stats", is_flag=True, help="Show aggregate stats instead of recent searches")
@click.option("--detail", is_flag=True, help="Show ranked result paths for each search")
@click.option("--session", default=None, help="Only searches from this session id")
@click.option("--json", "output_json", is_flag=True, help="Output as JSON")
def log(vault, recent, show_stats, detail, session, output_json):
    """Show the search query log.

    \b
    Examples:
      temoa log                        # recent searches
      temoa log --detail               # include ranked result paths
      temoa log --stats                # aggregate stats
      temoa log --recent 50 --json     # last 50 searches as JSON
      temoa log --session "$CLAUDE_CODE_SESSION_ID"   # this session's searches
    """
    from .config import Config
    from .search_log import SearchLog, search_log_path

    config = Config()

    target = _resolve_vault(config, vault)
    storage_dir = target.storage_dir

    log_path = search_log_path(storage_dir)
    if not log_path.exists():
        click.echo(f"No search log found at {log_path}. Start the server and run some searches first.")
        return

    search_log = SearchLog(log_path)

    try:
        search_log.init()
        data = search_log.get_stats() if show_stats else search_log.recent(recent, session=session)

        if output_json:
            click.echo(json.dumps(data, indent=2))
            return

        if show_stats:
            click.echo("\nSearch Log Stats\n")
            click.echo(f"Total searches: {click.style(str(data['total_searches']), fg='yellow')}")
            dr = data.get("date_range", {})
            if dr.get("first"):
                click.echo(f"Date range:     {dr['first']} — {dr['last']}")
            if data.get("by_mode"):
                click.echo("\nBy mode:")
                for mode, count in data["by_mode"].items():
                    click.echo(f"  {mode}: {count}")
            if data.get("timing"):
                t = data["timing"]
                click.echo(f"\nAvg retrieval: {t.get('avg_retrieval_ms', '?')} ms")
                click.echo(f"Avg total:     {t.get('avg_total_ms', '?')} ms")
            click.echo()
        else:
            if not data:
                click.echo("No searches logged yet.")
                return
            click.echo(f"\nRecent searches ({len(data)}):\n")
            for row in data:
                from datetime import datetime
                raw_ts = row.get("timestamp", "")
                try:
                    dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
                    ts = dt.astimezone().strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    ts = raw_ts[:19].replace("T", " ")
                q = row.get("query", "")
                mode = row.get("mode") or "?"
                n = row.get("result_count", 0)
                top = row.get("top_score")
                rt = row.get("retrieval_ms")
                score_str = f"  top={top:.3f}" if top is not None else ""
                rt_str = f"  {rt}ms" if rt is not None else ""
                who = "/".join(x for x in (row.get("caller"), row.get("served_by")) if x)
                who_str = f"  {who}" if who else ""
                if row.get("judged"):
                    who_str += f"  {row['judged']} judged"
                click.echo(f"{row.get('id', '?'):>5}  {ts}  {click.style(q, fg='cyan')}  "
                           f"[{mode}, {n} results{score_str}{rt_str}]{click.style(who_str, dim=True)}")
                if detail and row.get("results"):
                    try:
                        result_list = json.loads(row["results"])
                        for i, r in enumerate(result_list, 1):
                            score = r.get("score")
                            score_fmt = f"{score:.3f}" if score is not None else "?"
                            click.echo(f"  {i:2d}. {click.style(score_fmt, dim=True)}  {r.get('path', '?')}")
                    except Exception:
                        pass
            click.echo()

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
