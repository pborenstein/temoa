"""Review sheet: grade judged searches in Obsidian instead of with `temoa judge`.

`temoa review sheet` writes a Markdown note listing searches other judges
(agents, the transcript harvest) have judged. Each search shows its query and
a checkbox per note: the top results it returned plus every note another
judge marked, unlabeled and in one list, so their verdicts can't steer yours.
Tick what is relevant, add missed notes as wikilinks, then
`temoa review record` stores the marks as judgments under judge "philip" and
reports where they agree with the others.
"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

TOP_RESULTS = 5
DESCRIPTION_CHARS = 160

SECTION_RE = re.compile(r"^## Search (\d+)\s*$", re.MULTILINE)
CHECKBOX_RE = re.compile(r"^\s*- \[(.)\]\s*(.*)$")
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
NONE_LABEL = "None of these"

INSTRUCTIONS = f"""\
Tick each note that is relevant to the search's query; leave the others empty.
Under **Missed**, link relevant notes that aren't listed (type `[[` to find them).
If nothing listed is relevant, tick **{NONE_LABEL}**.
A search with nothing ticked and no missed links is skipped; so is a deleted section.
When done, run `temoa review record`."""


def note_meta(vault: Path, rel: str) -> tuple[str, str]:
    """(frontmatter title, description cut to one line); '' when missing."""
    try:
        from nahuatl_frontmatter import parse_content
        meta, _ = parse_content((vault / rel).read_text(encoding="utf-8", errors="ignore"))
        meta = meta or {}
    except Exception:
        return "", ""
    title = " ".join(str(meta.get("title") or "").split())
    text = " ".join(str(meta.get("description") or "").split())
    if len(text) > DESCRIPTION_CHARS:
        text = text[:DESCRIPTION_CHARS - 1] + "…"
    return title, text


def link(rel: str, title: str = "") -> str:
    """Wikilink to the path, shown as the title (gleanings are named by hash)."""
    target = rel[:-3] if rel.endswith(".md") else rel
    alias = (title or Path(target).name).replace("|", "-").replace("]", ")").replace("[", "(")
    return f"[[{target}|{alias}]]"


def build_sheet(rows: list[dict], vault: Path, title_date: str) -> str:
    """rows: one per search, with ``search_id``, ``query``, ``returned``
    (ranked paths) and ``judged`` (paths other judges marked)."""
    out = ["---", "type: temoa-review", f"created: {title_date}", "---", "",
           f"# Temoa review {title_date}", "", INSTRUCTIONS, ""]
    for row in rows:
        listed = list(dict.fromkeys(row["returned"][:TOP_RESULTS]))
        listed += sorted(p for p in row["judged"] if p not in listed)
        listed = [p for p in listed if (vault / p).is_file()]
        out += [f"## Search {row['search_id']}", "", f"> {row['query']}", ""]
        for p in listed:
            title, desc = note_meta(vault, p)
            if desc and desc.rstrip("…") in title:
                desc = ""
            out.append(f"- [ ] {link(p, title)}" + (f" — {desc}" if desc else ""))
        out += [f"- [ ] {NONE_LABEL}", "", "Missed:", "- ", ""]
    return "\n".join(out)


@dataclass
class Graded:
    search_id: int
    relevant: list[str] = field(default_factory=list)      # ticked listed notes
    not_relevant: list[str] = field(default_factory=list)  # unticked listed notes
    missed: list[str] = field(default_factory=list)        # wikilink targets, unresolved
    none_ticked: bool = False

    @property
    def graded(self) -> bool:
        return bool(self.relevant or self.missed or self.none_ticked)


def parse_sheet(text: str) -> list[Graded]:
    """Read ticks and missed links per search section. Listed notes keep the
    vault path the sheet wrote; missed links are returned as typed."""
    parts = SECTION_RE.split(text)
    graded = []
    for sid, body in zip(parts[1::2], parts[2::2]):
        g = Graded(int(sid))
        in_missed = False
        for line in body.splitlines():
            if line.strip().lower().startswith("missed:"):
                in_missed = True
                g.missed += WIKILINK_RE.findall(line)
                continue
            if in_missed:
                g.missed += WIKILINK_RE.findall(line)
                continue
            m = CHECKBOX_RE.match(line)
            if not m:
                continue
            ticked = m.group(1).strip().lower() == "x"
            if m.group(2).strip().startswith(NONE_LABEL):
                g.none_ticked = ticked
                continue
            links = WIKILINK_RE.findall(m.group(2))
            if links:
                path = links[0].strip() + ".md"
                (g.relevant if ticked else g.not_relevant).append(path)
        g.missed = [t.strip() for t in g.missed if t.strip()]
        graded.append(g)
    return graded


class LinkResolver:
    """Wikilink target -> vault-relative path, the way Obsidian resolves it:
    an exact path first, then a unique file name."""

    def __init__(self, vault: Path):
        self.vault = vault
        self._by_name: Optional[dict[str, list[str]]] = None

    def resolve(self, target: str) -> tuple[Optional[str], Optional[str]]:
        """(path, None) or (None, problem)."""
        for cand in (target, target + ".md"):
            if (self.vault / cand).is_file():
                return cand, None
        if self._by_name is None:
            self._by_name = {}
            for f in self.vault.rglob("*.md"):
                rel = f.relative_to(self.vault)
                if not any(part.startswith(".") for part in rel.parts):
                    self._by_name.setdefault(f.stem.lower(), []).append(str(rel))
        hits = self._by_name.get(Path(target).name.lower(), [])
        if len(hits) == 1:
            return hits[0], None
        if not hits:
            return None, f"[[{target}]]: no such note"
        return None, f"[[{target}]]: {len(hits)} notes have that name; use the full path"


def judgments_from(g: Graded, returned: set[str], resolver: LinkResolver) -> tuple[list[dict], list[str]]:
    """Judgments for one graded search, with any problems. Ticked returned
    notes are used, unticked returned notes irrelevant, ticked notes the search
    didn't return are missed. An unticked note it didn't return gets no row:
    the log can't say 'not relevant' about a note the search never showed."""
    judgments, problems = [], []
    if not g.graded:
        return [], []
    for p in g.relevant:
        verdict = "used" if p in returned else "missed"
        judgments.append({"path": p, "verdict": verdict,
                          "found_by": "temoa" if verdict == "used" else "other"})
    for p in g.not_relevant:
        if p in returned:
            judgments.append({"path": p, "verdict": "irrelevant", "found_by": None})
    seen = {j["path"] for j in judgments}
    for target in g.missed:
        path, problem = resolver.resolve(target)
        if problem:
            problems.append(f"search {g.search_id}: {problem}")
        elif path not in seen:
            verdict = "used" if path in returned else "missed"
            judgments.append({"path": path, "verdict": verdict,
                              "found_by": "temoa" if verdict == "used" else "other"})
            seen.add(path)
    return judgments, problems


def agreement(g: Graded, others: dict[str, str]) -> dict[str, int]:
    """Compare one graded search with other judges' verdicts on the same
    listed notes. ``others`` maps path -> 'relevant' or 'irrelevant'."""
    mine = {p: "relevant" for p in g.relevant} | {p: "irrelevant" for p in g.not_relevant}
    counts = {"both_relevant": 0, "both_irrelevant": 0, "only_them": 0, "only_me": 0}
    for p, theirs in others.items():
        if p not in mine:
            continue
        if mine[p] == theirs:
            counts["both_relevant" if theirs == "relevant" else "both_irrelevant"] += 1
        else:
            counts["only_them" if theirs == "relevant" else "only_me"] += 1
    return counts


def returned_paths(row: dict) -> list[str]:
    return [r.get("path") for r in json.loads(row.get("results") or "[]") if r.get("path")]
