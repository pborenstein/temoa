"""temoa review: sheet in, ticks out, judgments recorded under "philip"."""
import asyncio
import json
import sqlite3

import pytest
from click.testing import CliRunner

from temoa.cli import main
from temoa.review import (Graded, LinkResolver, build_sheet, judgments_from,
                          parse_sheet)
from temoa.search_log import SearchLog

NOTES = {
    "L/altar to siddur.md": "From sacrifice to prayer",
    "Reference/Josiah seal.md": "A seal naming Josiah's official",
    "Reference/Temple Scroll.md": "",
    "Reference/Bible Unearthed.md": "Review of Finkelstein and Silberman",
    "L/unrelated.md": "Sourdough notes",
    "Daily/2026-11-01.md": "",
    "Other/Bible Unearthed.md": "",  # same name as a Reference note
}


@pytest.fixture
def vault(tmp_path):
    root = tmp_path / "vault"
    for rel, desc in NOTES.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        fm = f"---\ndescription: {desc}\n---\n" if desc else ""
        p.write_text(f"{fm}\n# {p.stem}\n")
    return root


def row(**kw):
    return {"search_id": 7, "query": "Josiah reform",
            "returned": ["Reference/Temple Scroll.md", "Reference/Josiah seal.md"],
            "judged": {"Reference/Josiah seal.md", "L/altar to siddur.md"}, **kw}


def test_sheet_lists_returned_and_judged_unlabeled(vault):
    text = build_sheet([row()], vault, "2026-11-29")
    assert "## Search 7" in text and "> Josiah reform" in text
    assert "- [ ] [[Reference/Temple Scroll|Temple Scroll]]" in text
    assert "- [ ] [[Reference/Josiah seal|Josiah seal]] — A seal naming Josiah's official" in text
    assert "- [ ] [[L/altar to siddur|altar to siddur]] — From sacrifice to prayer" in text
    section = text.split("## Search 7")[1]
    assert not any(w in section for w in ("used", "irrelevant", "agent", "harvest"))


def test_sheet_shows_top_five_returned(vault):
    returned = [f"Reference/n{i}.md" for i in range(8)]
    for p in returned:
        (vault / p).write_text("x")
    text = build_sheet([row(returned=returned, judged=set())], vault, "d")
    assert "n4|" in text and "n5|" not in text


def fill(text, tick=(), missed=()):
    lines = []
    for line in text.splitlines():
        if line.startswith("- [ ] ") and any(t in line for t in tick):
            line = line.replace("- [ ] ", "- [x] ", 1)
        if line == "- " and missed:
            line = "\n".join(f"- [[{m}]]" for m in missed)
        lines.append(line)
    return "\n".join(lines)


def test_parse_ticks_and_missed(vault):
    text = fill(build_sheet([row()], vault, "d"), tick=["Josiah seal"], missed=["Bible Unearthed"])
    [g] = parse_sheet(text)
    assert g.search_id == 7
    assert g.relevant == ["Reference/Josiah seal.md"]
    assert set(g.not_relevant) == {"Reference/Temple Scroll.md", "L/altar to siddur.md"}
    assert g.missed == ["Bible Unearthed"]
    assert g.graded


def test_untouched_section_is_skipped(vault):
    [g] = parse_sheet(build_sheet([row()], vault, "d"))
    assert not g.graded
    assert judgments_from(g, set(), LinkResolver(vault)) == ([], [])


def test_none_of_these_grades_all_irrelevant(vault):
    [g] = parse_sheet(fill(build_sheet([row()], vault, "d"), tick=["None of these"]))
    judgments, problems = judgments_from(g, set(row()["returned"]), LinkResolver(vault))
    assert not problems
    assert {(j["path"], j["verdict"]) for j in judgments} == {
        ("Reference/Temple Scroll.md", "irrelevant"), ("Reference/Josiah seal.md", "irrelevant")}


def test_judgments_map_ticks_to_verdicts(vault):
    g = Graded(7, relevant=["Reference/Josiah seal.md", "L/altar to siddur.md"],
               not_relevant=["Reference/Temple Scroll.md", "L/unrelated.md"],
               missed=["Reference/Bible Unearthed"])
    judgments, problems = judgments_from(g, set(row()["returned"]), LinkResolver(vault))
    assert not problems
    assert {(j["path"], j["verdict"]) for j in judgments} == {
        ("Reference/Josiah seal.md", "used"),
        ("L/altar to siddur.md", "missed"),         # ticked, not returned
        ("Reference/Temple Scroll.md", "irrelevant"),
        ("Reference/Bible Unearthed.md", "missed"),
    }  # unticked and not returned (L/unrelated.md): no row


def test_resolver_by_path_name_and_ambiguity(vault):
    r = LinkResolver(vault)
    assert r.resolve("Reference/Bible Unearthed") == ("Reference/Bible Unearthed.md", None)
    assert r.resolve("altar to siddur") == ("L/altar to siddur.md", None)
    assert r.resolve("Bible Unearthed")[0] is None   # two notes have that name
    assert "no such note" in r.resolve("nothing here")[1]


def test_cli_round_trip(vault, tmp_path, monkeypatch):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"vault_path": str(vault), "default_model": "all-MiniLM-L6-v2"}))
    log_path = tmp_path / "log.db"
    monkeypatch.setenv("TEMOA_CONFIG_PATH", str(config))
    monkeypatch.setenv("TEMOA_SEARCH_LOG", str(log_path))

    log = SearchLog(log_path)

    async def seed():
        await log.init()
        sid = await log.log_search(query="Josiah reform", results=[
            {"relative_path": "Reference/Temple Scroll.md", "similarity_score": 0.6},
            {"relative_path": "Reference/Josiah seal.md", "similarity_score": 0.5}])
        await log.judge(sid, [{"path": "Reference/Josiah seal.md", "verdict": "used"},
                              {"path": "L/altar to siddur.md", "verdict": "missed"}], judge="agent")
        return sid
    sid = asyncio.run(seed())

    result = CliRunner().invoke(main, ["review", "sheet"])
    assert result.exit_code == 0, result.output
    sheet = vault / "Utilities" / "temoa-review.md"
    assert f"## Search {sid}" in sheet.read_text()

    again = CliRunner().invoke(main, ["review", "sheet"])
    assert again.exit_code != 0 and "already exists" in again.output

    sheet.write_text(fill(sheet.read_text(), tick=["Josiah seal"], missed=["Reference/Bible Unearthed"]))
    result = CliRunner().invoke(main, ["review", "record"])
    assert result.exit_code == 0, result.output
    assert "Recorded 3 judgments for 1 searches" in result.output
    assert "they said relevant, you didn't: L/altar to siddur.md" in result.output

    rows = sqlite3.connect(log_path).execute(
        "SELECT path, verdict FROM judgments WHERE judge = 'philip'").fetchall()
    assert set(rows) == {("Reference/Josiah seal.md", "used"),
                         ("Reference/Temple Scroll.md", "irrelevant"),
                         ("Reference/Bible Unearthed.md", "missed")}


def test_record_refuses_bad_links(vault, tmp_path, monkeypatch):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"vault_path": str(vault), "default_model": "all-MiniLM-L6-v2"}))
    log_path = tmp_path / "log.db"
    monkeypatch.setenv("TEMOA_CONFIG_PATH", str(config))
    monkeypatch.setenv("TEMOA_SEARCH_LOG", str(log_path))
    log = SearchLog(log_path)

    async def seed():
        await log.init()
        return await log.log_search(query="q", results=[{"relative_path": "L/unrelated.md"}])
    sid = asyncio.run(seed())
    sheet = vault / "Utilities" / "temoa-review.md"
    sheet.parent.mkdir()
    sheet.write_text(f"## Search {sid}\n\n- [x] [[L/unrelated|unrelated]]\n\nMissed:\n- [[Bible Unearthed]]\n")
    result = CliRunner().invoke(main, ["review", "record"])
    assert result.exit_code != 0
    assert "2 notes have that name" in result.output
    assert sqlite3.connect(log_path).execute("SELECT count(*) FROM judgments").fetchone()[0] == 0


def test_link_text_is_the_title(vault):
    (vault / "L/Gleanings").mkdir(parents=True)
    (vault / "L/Gleanings/fbb66a623ead.md").write_text('---\ntitle: "user/repo: [a] tool | x"\n---\n')
    text = build_sheet([row(returned=["L/Gleanings/fbb66a623ead.md"], judged=set())], vault, "d")
    assert "[[L/Gleanings/fbb66a623ead|user/repo: (a) tool - x]]" in text
    [g] = parse_sheet(fill(text, tick=["fbb66a623ead"]))
    assert g.relevant == ["L/Gleanings/fbb66a623ead.md"]
