"""Descriptions for notes that have no frontmatter one: the start of the body."""
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

SNIPPET_SOURCE_CHARS = 20000  # clean at most this much body for a 150-char snippet


def content_snippet(content: str, max_length: int = 150) -> str:
    """The start of cleaned note text, cut at a sentence or word boundary."""
    content = content.strip()
    if len(content) <= max_length:
        return content
    truncated = content[:max_length]
    last_sentence = truncated.rfind('.')
    if last_sentence > max_length * 0.5:
        return truncated[:last_sentence + 1]
    last_space = truncated.rfind(' ')
    if last_space > 0:
        return truncated[:last_space] + "..."
    return truncated + "..."


def body_snippet(body: str, max_length: int = 150) -> str:
    """Description for a note without a frontmatter one: the start of its body.

    Only the start is cleaned; a whole book is not read for 150 characters.
    """
    # Lazy: importing temoa.engine loads sentence_transformers
    from .engine.vault_reader import VaultReader
    return content_snippet(VaultReader.clean_content(body[:SNIPPET_SOURCE_CHARS]), max_length)


def read_description(vault_root: Path, relative_path: str, max_length: int = 150) -> str:
    """body_snippet() of a note on disk; empty if it can't be read."""
    try:
        from nahuatl_frontmatter import parse_content
        path = Path(vault_root) / relative_path
        if not path.is_file():
            return ""
        _, body = parse_content(path.read_text(encoding="utf-8"))
        return body_snippet(body or "", max_length)
    except Exception as e:
        logger.debug(f"Failed to get description for {relative_path}: {e}")
        return ""
