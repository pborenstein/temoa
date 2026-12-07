"""index.exclude globs and empty notes when reading the vault"""
from types import SimpleNamespace

import pytest

from temoa.config import apply_index_settings
from temoa.engine.vault_reader import VaultReader, glob_match


@pytest.mark.parametrize("path,pattern,expected", [
    ("log/sweep-err.md", "log/**", True),
    ("log/archive/sweep-2026-11-29.md", "log/**", True),
    ("L/log/note.md", "log/**", False),
    ("clauding/CONTEXT.md", "clauding/*.md", True),
    ("clauding/history/history-2026-12-02.md", "clauding/*.md", False),
    ("clauding/last-exchange.txt", "clauding/*.txt", True),
    ("clauding/memory/feedback.md", "clauding/memory/**", True),
    ("a/b/drafts/x.md", "**/drafts/**", True),
    ("drafts/x.md", "**/drafts/**", True),
    ("Reference/x.md", "Reference/?.md", True),
])
def test_glob_match(path, pattern, expected):
    assert glob_match(path, pattern) is expected


def make_vault(tmp_path):
    files = {
        "L/note.md": "a real note about orwell",
        "log/sweep-err.md": "cron output",
        "log/archive/old.md": "old cron output",
        "clauding/CONTEXT.md": "working file",
        "clauding/last-exchange.txt": "state",
        "clauding/history/h.md": "session history",
        "clauding/memory/feedback.md": "agent memory",
        "Daily/empty.md": "",
        "Reference/stub.md": "---\ntitle: Stub\ndescription: a stub with a description\n---\n",
    }
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return tmp_path


def rels(reader, items):
    return sorted(c.relative_path for c in items)


def test_excludes_from_config_and_empty_notes_skipped(tmp_path):
    vault = make_vault(tmp_path)
    reader = VaultReader(vault)
    client = SimpleNamespace(pipeline=SimpleNamespace(reader=reader))
    config = SimpleNamespace(_config={"index": {"chunk_strategy": "headings", "exclude": [
        "log/**", "clauding/*.md", "clauding/*.txt", "clauding/memory/**"]}})

    assert apply_index_settings(client, config) == "headings"
    found = {p.relative_to(vault).as_posix() for p in reader.discover_files()}
    assert found == {"L/note.md", "clauding/history/h.md", "Daily/empty.md", "Reference/stub.md"}

    for chunking in (True, False):
        got = rels(reader, reader.read_vault(enable_chunking=chunking, show_progress=False))
        assert got == ["L/note.md", "Reference/stub.md", "clauding/history/h.md"]


def test_no_exclude_setting_keeps_everything(tmp_path):
    vault = make_vault(tmp_path)
    reader = VaultReader(vault)
    apply_index_settings(SimpleNamespace(pipeline=SimpleNamespace(reader=reader)), SimpleNamespace(_config={}))
    assert reader.extra_excludes == []
    assert len(reader.discover_files()) == 9


def test_body_less_note_embeds_title_and_description(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "Reference/George Orwell.md").write_text(
        "---\ntitle: George Orwell\ndescription: Aw c'mon, you know who he is\n---\n\n")
    reader = VaultReader(vault)
    for chunking in (True, False):
        items = {c.relative_path: c.content for c in reader.read_vault(enable_chunking=chunking, show_progress=False)}
        assert items["Reference/George Orwell.md"] == "George Orwell. Aw c'mon, you know who he is"
        assert items["Reference/stub.md"] == "Stub. a stub with a description"
        assert items["L/note.md"] == "a real note about orwell"   # notes with a body are unchanged


def test_compose_keeps_body_notes_unchanged():
    assert VaultReader.compose_embedding_content("desc", "body", "T") == "desc. body"
    assert VaultReader.compose_embedding_content(None, "body", "T") == "body"
    assert VaultReader.compose_embedding_content(None, "", "T") == ""
