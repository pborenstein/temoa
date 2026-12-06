"""Query filters: run on index metadata before retrieval, and on results after."""
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def _prop_matches(fm: dict, spec: dict) -> bool:
    """Case-insensitive match; a list property matches if any item does."""
    value = fm.get(spec["prop"])
    if value is None:
        return False
    items = value if isinstance(value, list) else [value]
    want = str(spec["value"]).lower()
    return any(str(item).lower() == want for item in items)


def filter_by_properties(results, include_props=None, exclude_props=None):
    if not include_props and not exclude_props:
        return results, 0
    include_props = [f for f in include_props or [] if f.get("prop") and f.get("value")]
    exclude_props = [f for f in exclude_props or [] if f.get("prop") and f.get("value")]
    filtered = []
    for result in results:
        fm = result.get("frontmatter") or {}
        if include_props and not any(_prop_matches(fm, f) for f in include_props):
            continue
        if exclude_props and any(_prop_matches(fm, f) for f in exclude_props):
            continue
        filtered.append(result)
    return filtered, len(results) - len(filtered)


def filter_by_tags(results, include_tags=None, exclude_tags=None):
    if not include_tags and not exclude_tags:
        return results, 0
    filtered = []
    for result in results:
        tags = (result.get("frontmatter") or {}).get("tags") or []
        if isinstance(tags, str):
            tags = [tags]
        tags = [str(t).lstrip("#").lower() for t in tags]
        if include_tags:
            if not any(t.lstrip("#").lower() in tags for t in include_tags):
                continue
        if exclude_tags:
            if any(t.lstrip("#").lower() in tags for t in exclude_tags):
                continue
        filtered.append(result)
    return filtered, len(results) - len(filtered)


def filter_by_paths(results, include_paths=None, exclude_paths=None):
    if not include_paths and not exclude_paths:
        return results, 0
    filtered = []
    for result in results:
        # vault-relative, so patterns never match the folders above the vault
        p = result.get("relative_path", "")
        if include_paths and not any(pat in p for pat in include_paths):
            continue
        if exclude_paths and any(pat in p for pat in exclude_paths):
            continue
        filtered.append(result)
    return filtered, len(results) - len(filtered)


def filter_by_files(results, include_files=None, exclude_files=None):
    if not include_files and not exclude_files:
        return results, 0
    filtered = []
    for result in results:
        name = Path(result.get("relative_path") or result.get("file_path", "")).name
        if include_files and not any(pat in name for pat in include_files):
            continue
        if exclude_files and any(pat in name for pat in exclude_files):
            continue
        filtered.append(result)
    return filtered, len(results) - len(filtered)


def filter_by_type(results, include_types=None, exclude_types=None):
    if not include_types and not exclude_types:
        return results, 0
    from nahuatl_frontmatter import normalize_type
    filtered = []
    for result in results:
        types = normalize_type(result.get("frontmatter") or {})
        if include_types and not any(t in include_types for t in types):
            continue
        if exclude_types and any(t in exclude_types for t in types):
            continue
        filtered.append(result)
    return filtered, len(results) - len(filtered)


FILTER_FIELDS = ("include_types", "exclude_types", "include_props", "exclude_props",
                 "include_tags", "exclude_tags", "include_paths", "exclude_paths",
                 "include_files", "exclude_files")


def has_filters(options) -> bool:
    return any(getattr(options, f, None) for f in FILTER_FIELDS)


HIDDEN_STATUSES = ("inactive", "hidden")


def is_hidden(frontmatter: Optional[dict]) -> bool:
    """A note whose frontmatter status is inactive or hidden; no frontmatter is visible."""
    return frontmatter is not None and frontmatter.get("status", "active") in HIDDEN_STATUSES


def prefilter_paths(metadata: list[dict], options) -> Optional[list[str]]:
    """Vault-relative paths of the indexed notes that pass every query filter
    and the status filter, or None when that is every note.

    Runs the same filter functions as the post-retrieval stage, over the
    index metadata (one entry per note; a note's chunks share its
    frontmatter), so retrieval only scores notes that can be returned.
    Hidden and inactive notes leave every search's pool (DEC-119).
    """
    notes: dict[str, dict] = {}
    for m in metadata:
        notes.setdefault(m.get("relative_path"), m)
    results = [m for m in notes.values() if not is_hidden(m.get("frontmatter"))]
    if not has_filters(options):
        return None if len(results) == len(notes) else [r["relative_path"] for r in results]
    results, _ = filter_by_type(results, options.include_types, options.exclude_types)
    results, _ = filter_by_properties(results, options.include_props, options.exclude_props)
    results, _ = filter_by_tags(results, options.include_tags, options.exclude_tags)
    results, _ = filter_by_paths(results, options.include_paths, options.exclude_paths)
    results, _ = filter_by_files(results, options.include_files, options.exclude_files)
    logger.info(f"Pre-filter: {len(results)} of {len(notes)} notes pass")
    return [r["relative_path"] for r in results]
