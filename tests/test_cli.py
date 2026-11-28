"""CLI tests for `temoa search`, run against a small vault built in a temp dir.

These pin down what the CLI returns today, so the same expectations can be
checked when the CLI starts asking the warm server first (DEC-105).
"""
import asyncio
import json

import pytest
from click.testing import CliRunner

from temoa.cli import main
from temoa.search_log import SearchLog

NOTES = {
    "L/Formulations/prayer-and-history.md": (
        "formulation",
        "Prayer never worked for me; history and tradition did",
        "Prayer never worked for me. What worked was history, lore and "
        "tradition: how a people remembers itself through stories and study.",
    ),
    "L/Formulations/small-tools.md": (
        "formulation",
        "Small personal tools beat big platforms",
        "I keep building small personal tools instead of adopting big "
        "platforms. Idiolectic software fits one person's habits.",
    ),
    "L/Gleanings/sourdough-starter.md": (
        "gleaning",
        "How to keep a sourdough starter alive",
        "Feed the sourdough starter flour and water daily. Bread baking "
        "depends on a lively starter and a long fermentation.",
    ),
    "L/Gleanings/tailscale-mesh.md": (
        "gleaning",
        "Tailscale mesh VPN setup",
        "Tailscale builds a WireGuard mesh VPN between devices. Networking "
        "without opening ports on the router.",
    ),
    "Daily/2026-11-01.md": (
        "daily",
        "Daily note",
        "Fed the sourdough starter and baked two loaves of bread today.",
    ),
    "Daily/2026-11-02.md": (
        "daily",
        "Daily note",
        "Set up Tailscale on the laptop so the VPN reaches the home server.",
    ),
    "Projects/garden.md": (
        "project",
        "Vegetable garden plan",
        "Plant tomatoes and peppers in spring; turn the compost pile monthly.",
    ),
}

# Extra frontmatter lines per note, for tag and property filters
EXTRA = {
    "L/Gleanings/sourdough-starter.md":
        'tags: [recipes, bread]\nauthor: ["[[Ed Conway]]", "[[Jo Baker]]"]\n',
    "L/Gleanings/tailscale-mesh.md": "tags: networking\nauthor: \"[[A. Writer]]\"\n",
    "Daily/2026-11-01.md": "tags: [bread]\n",
    "Projects/garden.md": "tags:\n",  # null tags must not break tag filters
}


@pytest.fixture(scope="module")
def vault(tmp_path_factory):
    """Write the notes and a config pointing at them, then index once."""
    root = tmp_path_factory.mktemp("cli")
    vault_path = root / "vault"
    for rel, (note_type, description, body) in NOTES.items():
        path = vault_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"---\ntype: {note_type}\ndescription: {description}\n"
            f"{EXTRA.get(rel, '')}---\n\n"
            f"# {path.stem}\n\n{body}\n"
        )
    config_path = root / "config.json"
    config_path.write_text(json.dumps({
        "vault_path": str(vault_path),
        "index_path": None,
        "default_model": "all-MiniLM-L6-v2",
        "search": {"hybrid_enabled": False, "default_limit": 10},
        "server": {"host": "127.0.0.1", "port": 8080},
    }))
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TEMOA_CONFIG_PATH", str(config_path))
        result = CliRunner().invoke(main, ["index"])
        assert result.exit_code == 0, result.output
        yield vault_path


def search(*args):
    """Run `temoa search ... --json --no-rerank` and return parsed output."""
    result = CliRunner().invoke(main, ["search", *args, "--json"])
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def paths(data):
    return [r["relative_path"] for r in data["results"]]


def test_semantic_search_finds_topic(vault):
    data = search("baking bread with a starter", "--no-rerank")
    assert data["search_mode"] == "semantic"
    assert data["query"] == "baking bread with a starter"
    assert paths(data)[0] in {
        "L/Gleanings/sourdough-starter.md", "Daily/2026-11-01.md",
    }


def test_json_results_are_vault_relative_with_description(vault):
    data = search("sourdough starter", "--no-rerank")
    top = data["results"][0]
    assert not top["relative_path"].startswith("/")
    assert (vault / top["relative_path"]).exists()
    assert top["description"]
    assert data["total"] == len(data["results"])


def test_limit(vault):
    data = search("notes", "--no-rerank", "--min-score", "0", "-n", "2")
    assert len(data["results"]) <= 2


def test_path_filter_restricts_results(vault):
    data = search("prayer and tradition", "--no-rerank", "--min-score", "0",
                  "--path", "L/Formulations/")
    assert paths(data)
    assert all(p.startswith("L/Formulations/") for p in paths(data))


def test_path_filter_repeatable(vault):
    data = search("anything", "--no-rerank", "--min-score", "0",
                  "--path", "L/Formulations/", "--path", "Projects/")
    assert set(paths(data)) <= {
        "L/Formulations/prayer-and-history.md",
        "L/Formulations/small-tools.md",
        "Projects/garden.md",
    }
    assert "Projects/garden.md" in paths(data)


def test_path_filter_no_match_is_empty(vault):
    data = search("sourdough", "--no-rerank", "--path", "Nowhere/")
    assert data["results"] == []


def test_type_filter(vault):
    data = search("tailscale vpn", "--no-rerank", "--min-score", "0",
                  "--type", "gleaning")
    assert paths(data)
    assert all(p.startswith("L/Gleanings/") for p in paths(data))


def test_exclude_type(vault):
    data = search("sourdough bread", "--no-rerank", "--min-score", "0",
                  "--exclude-type", "daily")
    assert paths(data)
    assert not any(p.startswith("Daily/") for p in paths(data))


def test_hybrid_mode(vault):
    data = search("tailscale", "--no-rerank", "--hybrid")
    assert data["search_mode"] == "hybrid"
    assert any("tailscale" in p for p in paths(data))


def test_bm25_only(vault):
    data = search("compost", "--bm25-only")
    assert paths(data)[0] == "Projects/garden.md"


def test_rerank_default(vault):
    data = search("how do I keep a starter alive")
    assert paths(data)
    assert "cross_encoder_score" in data["results"][0]


def test_text_output(vault):
    result = CliRunner().invoke(main, ["search", "compost garden", "--no-rerank"])
    assert result.exit_code == 0, result.output
    assert "Search results for:" in result.output
    assert "Projects/garden.md" in result.output


def test_search_is_logged_to_isolated_log(vault, isolated_search_log):
    log = SearchLog(isolated_search_log)
    asyncio.run(log.init())
    search("a query only this test sends", "--no-rerank")
    row = asyncio.run(log.recent(1))[0]
    assert row["query"] == "a query only this test sends"
    assert row["mode"] == "semantic"


def test_search_logs_vault_name_not_path(vault, isolated_search_log):
    log = SearchLog(isolated_search_log)
    search("vault name check", "--no-rerank")
    row = asyncio.run(log.recent(1))[0]
    assert row["query"] == "vault name check"
    assert not row["vault"].startswith("/")


def test_tag_filter(vault):
    data = search("bread", "--no-rerank", "--min-score", "0", "--tag", "recipes")
    assert paths(data) == ["L/Gleanings/sourdough-starter.md"]


def test_tag_filter_comma_and_hash(vault):
    data = search("bread", "--no-rerank", "--min-score", "0", "--tag", "#recipes,bread")
    assert set(paths(data)) == {"L/Gleanings/sourdough-starter.md", "Daily/2026-11-01.md"}


def test_exclude_tag_with_null_tags_in_pool(vault):
    data = search("garden bread", "--no-rerank", "--min-score", "0", "--exclude-tag", "bread")
    assert "Projects/garden.md" in paths(data)
    assert "L/Gleanings/sourdough-starter.md" not in paths(data)
    assert "Daily/2026-11-01.md" not in paths(data)


def test_prop_matches_list_item(vault):
    data = search("bread", "--no-rerank", "--min-score", "0",
                  "--prop", "author=[[ed conway]]")
    assert paths(data) == ["L/Gleanings/sourdough-starter.md"]


def test_prop_repeated_any_match(vault):
    data = search("notes", "--no-rerank", "--min-score", "0",
                  "--prop", "type=project", "--prop", "author=[[A. Writer]]")
    assert set(paths(data)) == {"Projects/garden.md", "L/Gleanings/tailscale-mesh.md"}


def test_exclude_prop(vault):
    data = search("bread", "--no-rerank", "--min-score", "0", "--exclude-prop", "type=daily")
    assert paths(data)
    assert not any(p.startswith("Daily/") for p in paths(data))


def test_prop_without_equals_is_usage_error(vault):
    result = CliRunner().invoke(main, ["search", "x", "--prop", "author"])
    assert result.exit_code == 2
    assert "KEY=VALUE" in result.output


def test_file_filter(vault):
    data = search("starter", "--no-rerank", "--min-score", "0", "--file", "sourdough")
    assert paths(data) == ["L/Gleanings/sourdough-starter.md"]


def test_exclude_file(vault):
    data = search("bread", "--no-rerank", "--min-score", "0", "--exclude-file", "2026-")
    assert paths(data)
    assert not any(p.startswith("Daily/") for p in paths(data))


def test_exclude_path(vault):
    data = search("bread", "--no-rerank", "--min-score", "0", "--exclude-path", "Daily/")
    assert paths(data)
    assert not any(p.startswith("Daily/") for p in paths(data))


def test_exclude_path_ignores_folders_above_vault(vault):
    # the temp vault lives under a folder named "cli0" or similar
    above = vault.parent.name
    data = search("bread", "--no-rerank", "--min-score", "0", "--exclude-path", above)
    assert paths(data)


# --------------------------------------------------------------------------- #
# Parity: CLI and server answer the same query the same way (DEC-105)
# --------------------------------------------------------------------------- #

@pytest.fixture(scope="module")
def server(vault):
    from fastapi.testclient import TestClient
    from temoa.server import app
    with TestClient(app) as c:
        yield c


PARITY_CASES = [
    # (CLI args, server query params)
    (["sourdough bread", "--no-rerank"],
     {"q": "sourdough bread", "rerank": "false"}),
    (["how do I keep a starter alive"],
     {"q": "how do I keep a starter alive"}),
    (["tailscale", "--no-rerank", "--hybrid"],
     {"q": "tailscale", "rerank": "false", "hybrid": "true"}),
    (["prayer", "--no-rerank", "--min-score", "0", "--path", "L/Formulations/"],
     {"q": "prayer", "rerank": "false", "min_score": "0",
      "include_paths": '["L/Formulations/"]'}),
    (["vpn", "--no-rerank", "--min-score", "0", "--type", "gleaning"],
     {"q": "vpn", "rerank": "false", "min_score": "0",
      "include_types": '["gleaning"]'}),
    (["bread", "--no-rerank", "--min-score", "0", "--exclude-type", "daily"],
     {"q": "bread", "rerank": "false", "min_score": "0",
      "exclude_types": '["daily"]'}),
    (["compost", "--bm25-only"],
     {"q": "compost", "bm25_only": "true"}),
    (["bread", "--no-rerank", "--min-score", "0", "--tag", "bread"],
     {"q": "bread", "rerank": "false", "min_score": "0",
      "include_tags": '["bread"]'}),
    (["bread", "--no-rerank", "--min-score", "0", "--prop", "author=[[Ed Conway]]"],
     {"q": "bread", "rerank": "false", "min_score": "0",
      "include_props": '[{"prop": "author", "value": "[[Ed Conway]]"}]'}),
    (["vpn", "--no-rerank", "--min-score", "0", "--file", "tailscale"],
     {"q": "vpn", "rerank": "false", "min_score": "0",
      "include_files": '["tailscale"]'}),
    (["bread", "--no-rerank", "--min-score", "0", "--exclude-path", "Daily/"],
     {"q": "bread", "rerank": "false", "min_score": "0",
      "exclude_paths": '["Daily/"]'}),
]


@pytest.mark.parametrize("cli_args,params", PARITY_CASES)
def test_cli_server_parity(server, cli_args, params):
    cli = search(*cli_args, "-n", "5")
    resp = server.get("/search", params={**params, "limit": 5})
    assert resp.status_code == 200, resp.text
    srv = resp.json()
    assert paths(cli), "parity case should return results, or it proves nothing"
    assert paths(cli) == paths(srv)
    assert cli["search_mode"] == srv["search_mode"]
    assert cli["total"] == srv["total"]


# --------------------------------------------------------------------------- #
# CLI through the warm server (DEC-105 step 5)
# --------------------------------------------------------------------------- #

@pytest.fixture
def via_server(server, monkeypatch):
    """Let the CLI use the server, routing its HTTP calls into the TestClient."""
    import temoa.server_client as sc
    monkeypatch.delenv(sc.NO_SERVER_ENV, raising=False)

    def http_get(url, params, headers):
        resp = server.get("/search", params=params, headers=headers)
        return resp.status_code, resp.json()

    monkeypatch.setattr(sc, "_http_get", http_get)
    return server


def log_count(path):
    log = SearchLog(path)
    asyncio.run(log.init())
    return asyncio.run(log.get_stats())["total_searches"]


@pytest.mark.parametrize("cli_args,params", PARITY_CASES)
def test_cli_via_server_matches_local(via_server, monkeypatch, cli_args, params):
    served = search(*cli_args, "-n", "5")
    assert served["served_by"] == "server"
    local = search(*cli_args, "-n", "5", "--local")
    assert local["served_by"] == "local"
    assert paths(served) and paths(served) == paths(local)
    assert served["search_mode"] == local["search_mode"]


def test_served_search_logged_once(via_server, isolated_search_log):
    before = log_count(isolated_search_log)
    assert search("compost garden", "--no-rerank")["served_by"] == "server"
    assert log_count(isolated_search_log) == before + 1


def test_text_output_via_server(via_server):
    result = CliRunner().invoke(main, ["search", "compost garden", "--no-rerank"])
    assert result.exit_code == 0, result.output
    assert "Projects/garden.md" in result.stdout
    assert result.stderr == ""


def test_falls_back_when_server_not_running(vault, monkeypatch, isolated_search_log):
    import temoa.server_client as sc
    monkeypatch.delenv(sc.NO_SERVER_ENV, raising=False)

    def refused(url, params, headers):
        raise sc.ServerUnavailable("server not running")

    monkeypatch.setattr(sc, "_http_get", refused)
    before = log_count(isolated_search_log)
    result = CliRunner().invoke(main, ["search", "compost", "--no-rerank", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["served_by"] == "local"
    assert "searching locally (server not running)" in result.stderr
    assert log_count(isolated_search_log) == before + 1


def test_falls_back_when_server_runs_other_code(via_server, monkeypatch, isolated_search_log):
    import temoa.server_client as sc
    monkeypatch.setattr(sc, "code_fingerprint", lambda: "0000000000000000")
    before = log_count(isolated_search_log)
    result = CliRunner().invoke(main, ["search", "compost", "--no-rerank", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["served_by"] == "local"
    assert "different code; restart it" in result.stderr
    # the server refused without searching, so only the local search is logged
    assert log_count(isolated_search_log) == before + 1


def test_falls_back_on_server_error(via_server, monkeypatch):
    import temoa.server_client as sc
    monkeypatch.setattr(sc, "_http_get", lambda url, params, headers: (500, {"detail": "boom"}))
    result = CliRunner().invoke(main, ["search", "compost", "--no-rerank", "--json"])
    assert json.loads(result.stdout)["served_by"] == "local"
    assert "server returned 500: boom" in result.stderr


def test_local_flag_skips_server(via_server, monkeypatch):
    import temoa.server_client as sc
    monkeypatch.setattr(sc, "_http_get", lambda *a: pytest.fail("contacted the server"))
    assert search("compost", "--no-rerank", "--local")["served_by"] == "local"


def test_no_server_env_skips_server(via_server, monkeypatch):
    import temoa.server_client as sc
    monkeypatch.setenv(sc.NO_SERVER_ENV, "1")
    monkeypatch.setattr(sc, "_http_get", lambda *a: pytest.fail("contacted the server"))
    assert search("compost", "--no-rerank")["served_by"] == "local"


def test_server_url_rewrites_wildcard_host():
    from types import SimpleNamespace
    from temoa.server_client import server_url
    assert server_url(SimpleNamespace(server_host="0.0.0.0", server_port=8080)) == "http://127.0.0.1:8080"
    assert server_url(SimpleNamespace(server_host="10.0.0.5", server_port=9000)) == "http://10.0.0.5:9000"


def test_http_get_refused_connection_is_not_running():
    import socket
    import temoa.server_client as sc
    with socket.socket() as s:  # grab a free port, then close it so nothing listens
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with pytest.raises(sc.ServerUnavailable, match="server not running"):
        sc._http_get(f"http://127.0.0.1:{port}/search", {}, {})


def test_falls_back_when_server_predates_fingerprints(via_server, monkeypatch):
    """A server from before step 5 ignores the header and omits served_by."""
    import temoa.server_client as sc
    monkeypatch.setattr(sc, "_http_get", lambda url, params, headers: (200, {"results": [], "total": 0}))
    result = CliRunner().invoke(main, ["search", "compost", "--no-rerank", "--json"])
    assert json.loads(result.stdout)["served_by"] == "local"
    assert "different code; restart it" in result.stderr


# --------------------------------------------------------------------------- #
# Search identity in the log: caller, session, served_by, log_id (Phase 1)
# --------------------------------------------------------------------------- #

def row_by_id(path, log_id):
    rows = asyncio.run(SearchLog(path).recent(50))
    return next(r for r in rows if r["id"] == log_id)


@pytest.fixture
def no_session_env(monkeypatch):
    for name in ("TEMOA_SESSION", "CLAUDE_CODE_SESSION_ID", "TEMOA_CALLER"):
        monkeypatch.delenv(name, raising=False)


def test_local_search_identity(vault, isolated_search_log, no_session_env):
    data = search("compost", "--no-rerank", "--session", "sess-local")
    row = row_by_id(isolated_search_log, data["log_id"])
    assert row["query"] == "compost"
    assert (row["caller"], row["session"], row["served_by"]) == ("cli", "sess-local", "local")


def test_served_search_identity(via_server, isolated_search_log, no_session_env):
    data = search("compost", "--no-rerank", "--session", "sess-served")
    assert data["served_by"] == "server"
    row = row_by_id(isolated_search_log, data["log_id"])
    assert (row["caller"], row["session"], row["served_by"]) == ("cli", "sess-served", "server")


def test_session_from_claude_code_env(vault, isolated_search_log, no_session_env, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc-123")
    row = row_by_id(isolated_search_log, search("compost", "--no-rerank")["log_id"])
    assert row["session"] == "cc-123"


def test_temoa_session_beats_claude_code_env(vault, isolated_search_log, no_session_env, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc-123")
    monkeypatch.setenv("TEMOA_SESSION", "mine")
    row = row_by_id(isolated_search_log, search("compost", "--no-rerank")["log_id"])
    assert row["session"] == "mine"


def test_no_session_is_null(vault, isolated_search_log, no_session_env):
    row = row_by_id(isolated_search_log, search("compost", "--no-rerank")["log_id"])
    assert row["session"] is None


def test_temoa_caller_override(vault, isolated_search_log, no_session_env, monkeypatch):
    monkeypatch.setenv("TEMOA_CALLER", "resonance")
    row = row_by_id(isolated_search_log, search("compost", "--no-rerank")["log_id"])
    assert row["caller"] == "resonance"


def test_direct_http_caller_defaults_to_http(server, isolated_search_log):
    resp = server.get("/search", params={"q": "compost", "rerank": "false"})
    row = row_by_id(isolated_search_log, resp.json()["log_id"])
    assert (row["caller"], row["served_by"]) == ("http", "server")


def test_text_output_shows_search_id(vault, isolated_search_log, no_session_env):
    result = CliRunner().invoke(main, ["search", "compost", "--no-rerank"])
    assert result.exit_code == 0, result.output
    last_id = asyncio.run(SearchLog(isolated_search_log).recent(1))[0]["id"]
    assert f"[search {last_id}]" in result.stdout


def test_log_command_shows_id_and_filters_by_session(vault, isolated_search_log, no_session_env):
    a = search("compost", "--no-rerank", "--session", "log-a")["log_id"]
    b = search("tailscale", "--no-rerank", "--session", "log-b")["log_id"]
    result = CliRunner().invoke(main, ["log", "--session", "log-a"])
    assert result.exit_code == 0, result.output
    assert str(a) in result.stdout and "compost" in result.stdout
    assert "tailscale" not in result.stdout
    assert "cli/local" in result.stdout
    data = json.loads(CliRunner().invoke(main, ["log", "--session", "log-b", "--json"]).stdout)
    assert [r["id"] for r in data] == [b]
