"""Time-aware scoring with recency boost for search results."""

from datetime import datetime
from typing import List, Dict, Any
from pathlib import Path
import os
import logging

logger = logging.getLogger(__name__)


class TimeAwareScorer:
    """Applies time-decay boost to search results based on file modification time."""

    def __init__(
        self,
        half_life_days: int = 90,
        max_boost: float = 0.2,
        enabled: bool = True
    ):
        """Initialize time-aware scorer.

        Args:
            half_life_days: Number of days for boost to decay by 50%
            max_boost: Maximum boost factor for most recent docs (e.g., 0.2 = 20% boost)
            enabled: Whether to apply time-aware scoring
        """
        self.half_life_days = half_life_days
        self.max_boost = max_boost
        self.enabled = enabled
        logger.info(
            f"TimeAwareScorer initialized: "
            f"half_life={half_life_days}d, max_boost={max_boost:.1%}, enabled={enabled}"
        )

    def apply_boost(
        self,
        results: List[Dict[str, Any]],
        vault_path: Path
    ) -> List[Dict[str, Any]]:
        """Apply time-decay boost to results based on file modification time.

        boost = max_boost * (0.5 ** (days_old / half_life_days))

        The boosted score is the one that sets the final order:
        - cross_encoder_score (reranked results): score + boost. The score is
          a signed logit, so adding keeps the nudge upward for negative scores
          too; +0.2 multiplies the odds by about 1.22
        - rrf_score (hybrid, not reranked): score * (1 + boost)
        - similarity_score (semantic, not reranked): score * (1 + boost)

        Args:
            results: Search results with similarity_score or rrf_score field
            vault_path: Path to vault (to get file modification times)

        Returns:
            Results with boosted scores, re-sorted by boosted score
        """
        if not self.enabled or not results:
            return results

        # Boost whichever score sets the final order
        if any('cross_encoder_score' in r for r in results):
            score_field, additive = 'cross_encoder_score', True
        elif any('rrf_score' in r for r in results):
            score_field, additive = 'rrf_score', False
        else:
            score_field, additive = 'similarity_score', False
        logger.debug(f"Time boost on {score_field} ({'additive' if additive else 'multiplicative'})")

        now = datetime.now()
        boosted_count = 0

        for result in results:
            # Get file modification time
            relative = Path(result['relative_path'])

            # The path must name a place inside the vault: no "..", not
            # absolute. Checked on the text, not the resolved path, so a
            # symlinked note the index follows gets its boost too.
            if relative.is_absolute() or ".." in relative.parts:
                logger.warning(f"Path outside the vault: {result['relative_path']}")
                continue
            try:
                file_path_resolved = (vault_path / relative).resolve()
            except Exception as e:
                logger.warning(f"Path resolution failed for {result['relative_path']}: {e}")
                continue

            if not file_path_resolved.exists():
                logger.debug(f"File not found for time boost: {file_path_resolved}")
                continue

            try:
                modified_time = datetime.fromtimestamp(os.path.getmtime(file_path_resolved))
                days_old = max(0, (now - modified_time).days)

                # Calculate boost factor using exponential decay
                # Recent docs get higher boost, old docs get minimal boost
                decay_factor = 0.5 ** (days_old / self.half_life_days)
                boost = self.max_boost * decay_factor

                # Apply boost to the appropriate score field
                original_score = result.get(score_field, 0)
                boosted_score = original_score + boost if additive else original_score * (1 + boost)

                # Store both original and boosted scores for transparency
                result[f'original_{score_field}'] = original_score
                result['time_boost'] = boost
                result[score_field] = boosted_score
                result['days_old'] = days_old

                boosted_count += 1

            except Exception as e:
                logger.warning(f"Failed to apply time boost to {file_path_resolved}: {e}")
                continue

        if boosted_count > 0:
            logger.debug(f"Applied time boost to {boosted_count}/{len(results)} results")

        # Re-sort by the boosted score
        results.sort(key=lambda x: x.get(score_field, 0), reverse=True)

        return results
