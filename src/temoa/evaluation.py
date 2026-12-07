"""temoa eval: replay judged searches and score the ranking (search-quality Phase 3).

Each judged search's query is run again against the current index under one
or more configurations. A search's relevant paths are its `used` and
`missed` judgments; its irrelevant paths are the `irrelevant` ones.

| Metric     | Per search                                         | Reported as          |
|:-----------|:---------------------------------------------------|:---------------------|
| recall@k   | relevant paths in the top k / relevant paths        | mean over searches   |
| RR         | 1 / rank of the first relevant path in the top k    | mean (MRR)           |
| flood      | top 3 all judged irrelevant                         | share of searches with irrelevant judgments |
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

K = 10
FLOOD_DEPTH = 3


@dataclass
class EvalConfig:
    mode: str = "semantic"            # semantic | hybrid
    pool: Optional[int] = None        # candidate pool override; None = config
    rerank: bool = True
    time_boost: bool = True
    rerank_text: Optional[str] = None  # None = config
    rerank_model: Optional[str] = None  # None = config

    def label(self) -> str:
        parts = [self.mode, f"pool={self.pool if self.pool is not None else 'config'}"]
        if self.rerank_text:
            parts.append(f"rerank-text={self.rerank_text}")
        if self.rerank_model:
            parts.append(f"reranker={self.rerank_model.rsplit('/', 1)[-1]}")
        if not self.rerank:
            parts.append("no-rerank")
        if not self.time_boost:
            parts.append("no-time-boost")
        return " ".join(parts)


@dataclass
class QueryScore:
    search_id: int
    query: str
    relevant: list[str]
    ranks: dict[str, Optional[int]]   # relevant path -> rank in results (1-based) or None
    recall: float
    rr: float
    flooded: Optional[bool]           # None when the search has no irrelevant judgments


@dataclass
class ConfigScore:
    config: EvalConfig
    queries: list[QueryScore] = field(default_factory=list)
    search_ms: list[int] = field(default_factory=list)

    @property
    def median_ms(self) -> Optional[int]:
        """Median run_search() time; the first search per config pays model warm-up."""
        if not self.search_ms:
            return None
        ordered = sorted(self.search_ms)
        return ordered[len(ordered) // 2]

    @property
    def scored(self) -> list[QueryScore]:
        """Searches with at least one relevant path; recall and MRR average over these."""
        return [q for q in self.queries if q.relevant]

    @property
    def n(self) -> int:
        return len(self.scored)

    @property
    def recall(self) -> float:
        return sum(q.recall for q in self.scored) / self.n if self.n else 0.0

    @property
    def mrr(self) -> float:
        return sum(q.rr for q in self.scored) / self.n if self.n else 0.0

    @property
    def flood_counted(self) -> int:
        return sum(1 for q in self.queries if q.flooded is not None)

    @property
    def flood_rate(self) -> Optional[float]:
        counted = [q for q in self.queries if q.flooded is not None]
        return sum(q.flooded for q in counted) / len(counted) if counted else None

    def to_dict(self) -> dict:
        return {
            "config": self.config.label(),
            "queries": self.n,
            f"recall@{K}": round(self.recall, 4),
            "mrr": round(self.mrr, 4),
            "flood_rate": None if self.flood_rate is None else round(self.flood_rate, 4),
            "flood_counted": self.flood_counted,
            "median_ms": self.median_ms,
            "per_query": [
                {"search_id": q.search_id, "query": q.query, "recall": round(q.recall, 4),
                 "rr": round(q.rr, 4), "ranks": q.ranks, "flooded": q.flooded}
                for q in self.queries
            ],
        }


def score_query(search_id: int, query: str, returned: list[str],
                relevant: set[str], irrelevant: set[str], k: int = K) -> QueryScore:
    """Score one replayed search. ``returned`` is the ranked list of paths."""
    top = returned[:k]
    ranks = {p: (top.index(p) + 1 if p in top else None) for p in sorted(relevant)}
    found = [r for r in ranks.values() if r is not None]
    recall = len(found) / len(relevant) if relevant else 0.0
    rr = 1.0 / min(found) if found else 0.0
    flooded = None
    if irrelevant:
        head = returned[:FLOOD_DEPTH]
        flooded = bool(head) and all(p in irrelevant for p in head)
    return QueryScore(search_id, query, sorted(relevant), ranks, recall, rr, flooded)
