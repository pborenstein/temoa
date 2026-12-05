"""Description snippets for notes without a frontmatter description."""
from temoa.engine.pipeline import SNIPPET_SOURCE_CHARS, body_snippet, content_snippet, read_description


def test_short_text_whole():
    assert content_snippet("  Short note.  ") == "Short note."


def test_cut_at_last_sentence():
    text = "First sentence is here and long enough to count. " * 2 + "x" * 200
    assert content_snippet(text) == text[:content_snippet(text).__len__()]
    assert content_snippet(text).endswith(".")


def test_cut_at_word_without_period():
    text = "word " * 60
    s = content_snippet(text)
    assert s.endswith("...") and len(s) <= 153


def test_early_period_cuts_at_word():
    # was empty until 2026-12-04
    assert content_snippet("Hi. " + "word " * 60).startswith("Hi. word word")
    assert content_snippet("Hi. " + "word " * 60).endswith("...")


def test_body_snippet_cleans_markdown():
    assert body_snippet("## Heading\n\nSee [[Other Note]] and **bold**.") == "Heading See Other Note and bold."


def test_body_snippet_reads_only_the_start():
    huge = "Start of the book. " + "y " * SNIPPET_SOURCE_CHARS * 5
    assert body_snippet(huge) == body_snippet(huge[:SNIPPET_SOURCE_CHARS])


def test_read_description_missing_file(tmp_path):
    assert read_description(tmp_path, "nope.md") == ""


def test_read_description_skips_frontmatter(tmp_path):
    (tmp_path / "n.md").write_text("---\ntags: [x]\n---\nBody text.")
    assert read_description(tmp_path, "n.md") == "Body text."
