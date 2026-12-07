"""The passage of a note that matched a search, for agents to act on without a Read.

For a heading chunk the passage comes from the chunk's text (its offsets point
into the raw body, DEC-121); for a whole note or a keyword-only hit, from the
whole body. Within that region the paragraph holding the most query words wins,
a paragraph of 80 characters or more beating a shorter one (a byline, a date);
with no query word (a semantic match on meaning alone), the first such paragraph.
"""
import logging
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

EXCERPT_CHARS = 300

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "what", "how", "why", "when", "where", "who", "which", "about", "into",
    "not", "but", "you", "your", "its", "our", "has", "have", "had", "can",
}
_PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n")
_HEADING_LINE = re.compile(r"^#{1,6}[ \t]+\S")
SUBSTANTIAL_CHARS = 80  # a paragraph shorter than this (a byline, a date) loses ties


def query_terms(query: str) -> list:
    """Distinct lowercase words of three letters or more, minus stopwords."""
    seen = []
    for word in re.findall(r"\w+", query.lower()):
        if len(word) >= 3 and word not in _STOPWORDS and word not in seen:
            seen.append(word)
    return seen


def clean(text: str) -> str:
    """Markdown to readable text on one line (as the index cleans it)."""
    text = re.sub(r"<!--.*?(?:-->|$)", "", text, flags=re.DOTALL)
    text = re.sub(r"</?[A-Za-z][^>]*>", "", text)
    text = re.sub(r"!?\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"!?\[\[([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"(?<!\w)\*([^*]+)\*(?!\w)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def _hits(text: str, terms: list) -> tuple:
    """(distinct terms present, total occurrences); a term matches at a word start."""
    lower = text.lower()
    distinct = total = 0
    for term in terms:
        n = len(re.findall(r"\b" + re.escape(term), lower))
        if n:
            distinct += 1
            total += n
    return distinct, total


def _trim(text: str, terms: list, max_chars: int) -> str:
    """At most max_chars of text, around the first query word, cut at word boundaries."""
    if len(text) <= max_chars:
        return text
    lower = text.lower()
    positions = [m.start() for t in terms for m in [re.search(r"\b" + re.escape(t), lower)] if m]
    start = max(0, min(positions) - max_chars // 3) if positions else 0
    start = min(start, len(text) - max_chars)
    piece = text[start:start + max_chars]
    if start > 0:
        piece = "..." + piece.split(" ", 1)[-1]
    if start + max_chars < len(text):
        piece = piece.rsplit(" ", 1)[0] + "..."
    return piece


def _paragraphs(region: str, offset: int):
    """(offset into body, raw text) of each paragraph with words besides a heading or HTML."""
    pos = 0
    for part in _PARAGRAPH_BREAK.split(region):
        at = region.find(part, pos)
        pos = at + len(part)
        lines = [ln for ln in part.splitlines() if ln.strip()]
        if not lines or all(_HEADING_LINE.match(ln) for ln in lines):
            continue
        if lines[0].lstrip().startswith("<"):  # HTML block or comment: dashboards, embeds
            continue
        yield offset + at, part


def excerpt_of(body: str, query: str, chunk_start: Optional[int] = None,
               chunk_end: Optional[int] = None, max_chars: int = EXCERPT_CHARS) -> Optional[dict]:
    """The matching passage of a note body: excerpt text, heading path and body offset.

    Returns None when the body has no text outside headings.
    """
    from .engine.chunking import split_sections

    # Whole lines: offsets of a long section split by the sliding window are
    # approximate and can fall inside a word
    start = body.rfind("\n", 0, chunk_start) + 1 if chunk_start else 0
    end = len(body) if chunk_end is None else body.find("\n", chunk_end)
    end = len(body) if end < 0 else end
    terms = query_terms(query)

    best = None  # ((distinct, substantial, total), offset, raw)
    for offset, raw in _paragraphs(body[start:end], start):
        distinct, total = _hits(raw, terms)
        score = (distinct, len(clean(raw)) >= SUBSTANTIAL_CHARS, total)
        if best is None or score > best[0]:
            best = (score, offset, raw)
    if best is None:
        return None
    _, offset, raw = best

    path = []
    for section_start, section_path, _ in split_sections(body):
        if section_start > offset:
            break
        path = section_path
    return {
        "excerpt": _trim(clean(raw), terms, max_chars),
        "section": " > ".join(path) or None,
        "offset": offset,
    }


def add_excerpt(result: dict, vault_path: Path, query: str) -> None:
    """Set excerpt, section and line on a search result from its note on disk.

    line is the 1-based line in the file where the passage starts. Leaves the
    result alone if the note can't be read or has no body.
    """
    try:
        from nahuatl_frontmatter import parse_content
        path = Path(vault_path) / result.get("relative_path", "")
        if not path.is_file():
            return
        text = path.read_text(encoding="utf-8", errors="ignore")
        _, body = parse_content(text)
        body = body or ""
        chunked = result.get("is_chunk")
        found = excerpt_of(body, query,
                           result.get("chunk_start") if chunked else None,
                           result.get("chunk_end") if chunked else None)
        if found is None:
            return
        body_at = text.find(body[:200]) if body else -1
        result["excerpt"] = found["excerpt"]
        result["section"] = found["section"]
        if body_at >= 0:
            result["line"] = text.count("\n", 0, body_at + found["offset"]) + 1
    except Exception as e:
        logger.debug(f"No excerpt for {result.get('relative_path')}: {e}")
