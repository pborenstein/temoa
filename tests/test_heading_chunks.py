"""Chunks cut at headings (index.chunk_strategy = "headings")."""
from temoa.engine.chunking import chunk_by_headings, split_sections
from temoa.engine.vault_reader import VaultReader

BODY = """Intro paragraph.

# Part One

First part text.

## Detail

Detail text.

```
# not a heading
```

# Part Two

Second part text.
"""


def test_split_sections_paths_and_offsets():
    sections = split_sections(BODY)
    assert [path for _, path, _ in sections] == [[], ["Part One"], ["Part One", "Detail"], ["Part Two"]]
    for offset, _, text in sections:
        assert BODY[offset:offset + len(text)] == text
    assert "# not a heading" in sections[2][2]  # fenced code stays in its section


def test_small_sections_merge_and_continuations_carry_title():
    clean = VaultReader.clean_content
    sections = "".join(f"# S{i}\n\n" + ("word " * 150) + "\n\n" for i in range(6))
    chunks = chunk_by_headings(sections, clean, "My Note", "A description", "n.md", chunk_size=2000)
    assert len(chunks) > 1
    assert chunks[0].content.startswith("A description. S0")
    for c in chunks[1:]:
        assert c.content.startswith("My Note > S")
        assert sections[c.start_offset:].startswith("# S")  # offset is a raw heading start
    assert all(len(c.content) < 2000 + 50 for c in chunks)


def test_long_section_is_windowed_with_offsets_in_range():
    body = "# Only\n\n" + ("sentence here. " * 600)
    chunks = chunk_by_headings(body, VaultReader.clean_content, "T", None, "n.md", chunk_size=2000, chunk_overlap=400)
    assert len(chunks) >= 4
    assert chunks[0].start_offset == 0
    assert all(0 <= c.start_offset < len(body) for c in chunks)
    assert [c.start_offset for c in chunks] == sorted(c.start_offset for c in chunks)
    assert chunks[1].content.startswith("T > Only. ")


def test_reader_uses_strategy(tmp_path):
    note = tmp_path / "long.md"
    note.write_text("---\ntitle: Long\n---\n" + "".join(f"## H{i}\n\n" + ("text " * 300) + "\n\n" for i in range(4)))
    reader = VaultReader(tmp_path)
    window = reader.read_file_chunked(note)
    reader.chunk_strategy = "headings"
    headings = reader.read_file_chunked(note)
    assert len(window) > 1 and len(headings) > 1
    assert headings[1].content.startswith("Long > H")
    assert not window[1].content.startswith("Long")


def test_windowed_pieces_keep_whole_words():
    body = "# Only\n\n" + " ".join(f"word{i}" for i in range(1200))
    chunks = chunk_by_headings(body, VaultReader.clean_content, "T", None, "n.md", chunk_size=2000, chunk_overlap=400)
    words = set(VaultReader.clean_content(body).split())
    for c in chunks[1:]:
        text = c.content.split(". ", 1)[1]
        assert set(text.split()) <= words
