"""
BM25 keyword search index for hybrid search.

BM25 is a statistical ranking algorithm that scores documents based on:
- Term frequency (how often query terms appear)
- Inverse document frequency (rarity of terms)
- Document length normalization

This complements semantic search by catching exact mentions that might be
diluted in document-level embeddings.
"""
import logging
import os
import pickle
import re
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional
from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)

# Strip possessive "'s" / "’s" before splitting on word boundaries so "Josiah's"
# and "Josiah’s" index as "josiah" without a stray "s" token. Remove remaining
# word-internal apostrophes so contractions and names ("don't", "O'Malley")
# stay single tokens regardless of straight vs curly apostrophe.
_POSSESSIVE_RE = re.compile(r"['’]s\b")
_INNER_APOSTROPHE_RE = re.compile(r"(?<=\w)['’](?=\w)")
_WORD_RE = re.compile(r"[^\W_]+")


class BM25Index:
    """BM25 keyword search index for vault documents."""

    def __init__(self, storage_dir: Path):
        """
        Initialize BM25 index.

        Args:
            storage_dir: Directory to store BM25 index files
        """
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)

        self.index_file = self.storage_dir / "bm25_index.pkl"
        self.metadata_file = self.storage_dir / "bm25_metadata.pkl"

        self.bm25: Optional[BM25Okapi] = None
        self.documents: List[Dict[str, Any]] = []
        # Guards loading and swapping bm25/documents, so a search on one
        # server thread never pairs one index's scores with another's documents
        self._lock = threading.RLock()
        # (mtime_ns, size) of both files when last loaded or saved; a long-lived
        # process (the server) reloads when this no longer matches the disk
        self._loaded_stamp: Optional[tuple] = None

        logger.info(f"BM25Index initialized at: {self.storage_dir}")

    def tokenize(self, text: str) -> List[str]:
        """
        Word-boundary tokenization for BM25.

        Lowercases, strips possessive "'s"/"’s", removes word-internal
        apostrophes (so "don't"/"don’t" and "O'Malley" stay single tokens),
        and splits on punctuation, whitespace, and underscores.

        Args:
            text: Text to tokenize

        Returns:
            List of tokens
        """
        if not text:
            return []

        cleaned = _POSSESSIVE_RE.sub("", text.lower())
        cleaned = _INNER_APOSTROPHE_RE.sub("", cleaned)
        return _WORD_RE.findall(cleaned)

    def build(self, documents: List[Dict[str, Any]]) -> None:
        """
        Build BM25 index from documents.

        Args:
            documents: List of document dicts with 'content' and metadata
                Expected keys: 'content', 'relative_path', 'title', etc.
        """
        if not documents:
            logger.warning("No documents provided for BM25 indexing")
            return

        logger.info(f"Building BM25 index for {len(documents)} documents...")

        # Tokenize all documents
        corpus = []
        for doc in documents:
            # Combine title, tags, description, and content for better matching
            # Convert to string explicitly to handle any type (date, list, None, etc.)
            title_raw = doc.get('title')
            content_raw = doc.get('content')
            tags_raw = doc.get('tags', [])

            # Get description from frontmatter if present
            frontmatter = doc.get('frontmatter', {})
            description_raw = frontmatter.get('description') if frontmatter else None

            title = str(title_raw) if title_raw is not None else ''
            content = str(content_raw) if content_raw is not None else ''
            description = str(description_raw) if description_raw is not None else ''

            # Include tags in indexed text so they can be matched by BM25
            # Repeat tags to give them extra weight in BM25 scoring
            tags_text = ''
            if tags_raw and isinstance(tags_raw, list):
                # Convert tags to strings and join with spaces
                # Repeat each tag twice to increase BM25 term frequency
                tag_strings = [str(tag) for tag in tags_raw]
                tags_text = ' '.join(tag_strings * 2)  # Repeat for emphasis

            # Build indexed text: title + tags + description + content
            # Description is a curated summary and should be weighted heavily
            # Repeat description 2x to give it similar weight to tags
            description_text = (description + ' ' + description) if description else ''

            text = title + ' ' + tags_text + ' ' + description_text + ' ' + content
            tokens = self.tokenize(text)
            corpus.append(tokens)

        # Build BM25 index; swap scores and documents in together
        bm25 = BM25Okapi(corpus)
        with self._lock:
            self.bm25, self.documents = bm25, documents

        # Save to disk
        self.save()

        logger.info(f"✓ BM25 index built: {len(documents)} documents")

    def search(
        self,
        query: str,
        limit: int = 10,
        min_score: float = 0.0,
        tag_boost: float = 1.0,
        file_filter: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search using BM25 ranking.

        Tags are already weighted 2x in the indexed text so BM25 IDF weights
        them naturally. An optional post-hoc multiplier (tag_boost > 1.0)
        boosts exact token-to-tag matches.

        Args:
            query: Search query
            limit: Maximum number of results
            min_score: Minimum BM25 score threshold
            tag_boost: Optional multiplier for exact token-to-tag matches (default: 1.0, off)
            file_filter: Optional list of relative paths to search.
                        If provided, only search these files.

        Returns:
            List of results with BM25 scores
        """
        with self._lock:
            if self.bm25 is None:
                if not self.load():
                    logger.warning("No BM25 index available")
                    return []
            else:
                self.reload_if_changed()
            # One consistent pair for this search, even if a reload follows
            bm25, documents = self.bm25, self.documents

        # Tokenize query
        query_tokens = self.tokenize(query)

        if not query_tokens:
            logger.warning("Empty query after tokenization")
            return []

        # Get BM25 scores for all documents
        scores = bm25.get_scores(query_tokens)

        # NEW: Apply file filter if provided
        allowed_paths_set = None
        if file_filter is not None:
            allowed_paths_set = set(file_filter)
            logger.info(f"BM25 file filter: limiting to {len(allowed_paths_set)} files")

        # Create results with scores and apply tag boosting
        query_set = set(query_tokens)
        results = []
        for idx, score in enumerate(scores):
            # Apply file filter first (before min_score check for efficiency)
            if allowed_paths_set is not None:
                doc_path = documents[idx].get('relative_path')
                if doc_path not in allowed_paths_set:
                    continue  # Skip this document

            if score > min_score:
                result = documents[idx].copy()
                base_score = float(score)

                # Apply tag boost on exact token-to-tag match only.
                # Substring matching misfired on common words ("in" -> "data-modeling",
                # "a"/"i" -> most tags, "art" -> "parthian", "1" -> "1944").
                final_score = base_score
                tags_matched = []

                if tag_boost > 1.0:
                    tags = result.get('tags', [])
                    if tags and isinstance(tags, list):
                        tag_set = {str(tag).lower() for tag in tags}
                        tags_matched = sorted(query_set & tag_set)

                        if tags_matched:
                            final_score = base_score * tag_boost
                            logger.debug(f"Tag boost applied to {result.get('title', 'unknown')}: "
                                       f"matched tags {tags_matched}, "
                                       f"score {base_score:.3f} → {final_score:.3f}")

                result['bm25_score'] = final_score
                result['bm25_base_score'] = base_score  # Preserve original for debugging
                if tags_matched:
                    result['tags_matched'] = tags_matched

                results.append(result)

        # Sort by score (descending) and limit
        results.sort(key=lambda x: x['bm25_score'], reverse=True)
        results = results[:limit]

        logger.debug(f"BM25 search: query='{query}', results={len(results)}, "
                    f"boosted={sum(1 for r in results if 'tags_matched' in r)}")

        return results

    def _stamp(self) -> Optional[tuple]:
        """(mtime_ns, size) of both index files, or None if either is missing."""
        try:
            a, b = self.index_file.stat(), self.metadata_file.stat()
        except FileNotFoundError:
            return None
        return (a.st_mtime_ns, a.st_size, b.st_mtime_ns, b.st_size)

    def reload_if_changed(self) -> bool:
        """Reload if another process rewrote the index files since we loaded.

        Returns True if a new index was loaded. On a failed or inconsistent
        load (a reindex mid-write), the current index stays in use.
        """
        stamp = self._stamp()
        if stamp is None or stamp == self._loaded_stamp:
            return False
        logger.info("BM25 index changed on disk, reloading")
        return self.load()

    def save(self) -> None:
        """Save BM25 index and metadata to disk.

        Each file is written to a temp name and renamed into place, so a
        reader never sees a half-written pickle.
        """
        try:
            for path, obj in ((self.index_file, self.bm25), (self.metadata_file, self.documents)):
                tmp = path.with_name(path.name + ".tmp")
                with open(tmp, 'wb') as f:
                    pickle.dump(obj, f)
                os.replace(tmp, path)
            self._loaded_stamp = self._stamp()
            logger.debug(f"BM25 index saved to {self.storage_dir}")
        except Exception as e:
            logger.error(f"Failed to save BM25 index: {e}")
            raise

    def load(self) -> bool:
        """
        Load BM25 index from disk.

        Loads into locals and swaps in only when both files load and agree
        (document count == corpus size), so a reload during a reindex keeps
        the old index instead of a mismatched pair.

        Returns:
            True if loaded successfully, False otherwise
        """
        stamp = self._stamp()
        if stamp is None:
            logger.debug("BM25 index files not found")
            return False

        try:
            with open(self.index_file, 'rb') as f:
                bm25 = pickle.load(f)
            with open(self.metadata_file, 'rb') as f:
                documents = pickle.load(f)
        except Exception as e:
            logger.error(f"Failed to load BM25 index: {e}")
            return False

        corpus_size = getattr(bm25, "corpus_size", len(documents))
        if corpus_size != len(documents) or self._stamp() != stamp:
            logger.warning("BM25 index files changed during load or disagree; keeping current index")
            return False

        with self._lock:
            self.bm25, self.documents, self._loaded_stamp = bm25, documents, stamp
        logger.info(f"BM25 index loaded: {len(self.documents)} documents")
        return True

    def exists(self) -> bool:
        """Check if BM25 index exists on disk."""
        return self.index_file.exists() and self.metadata_file.exists()

    def clear(self) -> None:
        """Remove BM25 index files."""
        for file_path in [self.index_file, self.metadata_file]:
            if file_path.exists():
                file_path.unlink()

        with self._lock:
            self.bm25 = None
            self.documents = []
            self._loaded_stamp = None

        logger.info("BM25 index cleared")


def reciprocal_rank_fusion(
    results_lists: List[List[Dict[str, Any]]],
    k: int = 60
) -> List[Dict[str, Any]]:
    """
    Merge multiple result lists using Reciprocal Rank Fusion (RRF).

    RRF is a simple but effective way to combine rankings from different
    search systems. It gives each result a score based on its rank position
    in each list, then combines scores.

    Formula: RRF(doc) = sum(1 / (k + rank)) for each list where doc appears

    Args:
        results_lists: List of result lists (e.g., [semantic_results, bm25_results])
        k: Constant for RRF formula (default: 60, standard value)

    Returns:
        Merged and re-ranked results
    """
    # Collect all unique documents by path
    doc_scores: Dict[str, float] = {}
    doc_data: Dict[str, Dict[str, Any]] = {}

    for results in results_lists:
        for rank, result in enumerate(results, start=1):
            path = result.get('relative_path', result.get('file_path', ''))

            if not path:
                continue

            # Calculate RRF score contribution from this ranking
            rrf_score = 1.0 / (k + rank)

            # Accumulate scores
            doc_scores[path] = doc_scores.get(path, 0.0) + rrf_score

            # Store document data (prefer first occurrence for metadata)
            if path not in doc_data:
                doc_data[path] = result

    # Create merged results
    merged = []
    for path, rrf_score in doc_scores.items():
        result = doc_data[path].copy()
        result['rrf_score'] = rrf_score
        merged.append(result)

    # Sort by RRF score (descending)
    merged.sort(key=lambda x: x['rrf_score'], reverse=True)

    return merged
