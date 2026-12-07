"""The matched passage of a note: excerpt, section and line."""
from temoa.excerpts import add_excerpt, clean, excerpt_of, query_terms

BODY = """Intro paragraph about nothing in particular.

## Bread

### Starter

Feed the sourdough starter twice a day with flour and water, and keep it warm.

Andrej Karpathy, 2026

## Weather

It rained again. The starter did not care about the weather at all, which is fine.
"""


def test_query_terms_drop_short_words_and_stopwords():
    assert query_terms("How do I feed the sourdough starter? starter!") == ["feed", "sourdough", "starter"]


def test_clean_removes_markdown_links_and_html():
    text = "<!-- dash --><pre>x</pre> See [[Note|the note]] and [site](http://x) **bold** `code`\n- item"
    assert clean(text) == "x See the note and site bold code item"


def test_paragraph_with_most_query_words_wins_and_has_its_section():
    found = excerpt_of(BODY, "feeding a sourdough starter")
    assert found["excerpt"].startswith("Feed the sourdough starter")
    assert found["section"] == "Bread > Starter"
    assert BODY[found["offset"]:].startswith("Feed the sourdough")


def test_chunk_offsets_limit_the_region():
    start = BODY.index("## Weather")
    found = excerpt_of(BODY, "sourdough starter", chunk_start=start, chunk_end=len(BODY))
    assert found["excerpt"].startswith("It rained again")
    assert found["section"] == "Weather"


def test_offset_inside_a_word_widens_to_the_line():
    start = BODY.index("rained")
    found = excerpt_of(BODY, "weather", chunk_start=start, chunk_end=len(BODY))
    assert found["excerpt"].startswith("It rained again")


def test_no_query_word_takes_the_first_substantial_paragraph():
    assert excerpt_of(BODY, "zzz qqq")["excerpt"].startswith("It rained again")
    assert excerpt_of("Short.\n\nAlso short.\n", "zzz")["excerpt"] == "Short."


def test_short_paragraph_loses_a_tie():
    body = "Karpathy Karpathy\n\nKarpathy wrote at length about building wikis with LLMs, and what the agent does with them over time.\n"
    assert excerpt_of(body, "karpathy")["excerpt"].startswith("Karpathy wrote")


def test_long_paragraph_trimmed_around_the_match():
    body = ("filler " * 100) + "the sourdough starter is here " + ("filler " * 100)
    excerpt = excerpt_of(body, "sourdough", max_chars=120)["excerpt"]
    assert "sourdough" in excerpt and excerpt.startswith("...") and excerpt.endswith("...")
    assert len(excerpt) <= 126


def test_headings_only_body_has_no_excerpt():
    assert excerpt_of("# Title\n\n## Sub\n", "title") is None


def test_add_excerpt_sets_line_in_the_file(tmp_path):
    note = tmp_path / "n.md"
    note.write_text("---\ntitle: N\ntags: [a]\n---\n\n" + BODY, encoding="utf-8")
    result = {"relative_path": "n.md"}
    add_excerpt(result, tmp_path, "sourdough starter feed")
    lines = note.read_text(encoding="utf-8").splitlines()
    assert lines[result["line"] - 1].startswith("Feed the sourdough")
    assert result["section"] == "Bread > Starter"


def test_add_excerpt_missing_file_leaves_result_alone(tmp_path):
    result = {"relative_path": "gone.md"}
    add_excerpt(result, tmp_path, "anything")
    assert result == {"relative_path": "gone.md"}
