"""
The index client: owns the embedding engine, vault reader, embedding store
and BM25 index for one vault, and runs semantic, BM25 and hybrid retrieval
and indexing over them. The model stays loaded between searches.
"""
import logging
import threading
import numpy as np
from datetime import datetime, date
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from urllib.parse import quote

from .bm25_index import BM25Index, reciprocal_rank_fusion
from .exceptions import SearchError

logger = logging.getLogger(__name__)


def serialize_datetime_values(obj: Any) -> Any:
    """
    Recursively convert datetime/date objects to ISO format strings for JSON serialization.

    Args:
        obj: Object to serialize (dict, list, or primitive)

    Returns:
        Object with datetime/date values converted to ISO strings
    """
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    elif isinstance(obj, dict):
        return {k: serialize_datetime_values(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [serialize_datetime_values(item) for item in obj]
    else:
        return obj


def extract_relevant_snippet(content: str, query: str, snippet_length: int = 150) -> str:
    """
    Extract a snippet from content that contains query terms.

    Falls back to beginning of content if no query terms found.

    Args:
        content: Full document content
        query: Search query
        snippet_length: Target snippet length in characters

    Returns:
        Extracted snippet with query context
    """
    if not content or not query:
        return content[:snippet_length] if content else ""

    # Clean query and split into terms
    query_terms = query.lower().split()
    content_lower = content.lower()

    # Find first occurrence of any query term
    best_pos = -1

    for term in query_terms:
        # Skip very short terms
        if len(term) < 3:
            continue

        pos = content_lower.find(term)
        if pos != -1 and (best_pos == -1 or pos < best_pos):
            best_pos = pos

    # If no query terms found, return beginning
    if best_pos == -1:
        snippet = content[:snippet_length].strip()
        if len(content) > snippet_length:
            snippet += "..."
        return snippet

    # Extract snippet around the found term
    # Try to center the term in the snippet
    half_length = snippet_length // 2
    start = max(0, best_pos - half_length)
    end = min(len(content), start + snippet_length)

    # Adjust start if we're at the end
    if end == len(content) and end - start < snippet_length:
        start = max(0, end - snippet_length)

    # Try to break at word boundaries
    snippet = content[start:end]

    # Add ellipsis if we're not at the start/end
    if start > 0:
        # Find first space to start cleanly
        first_space = snippet.find(' ')
        if first_space > 0 and first_space < 30:
            snippet = "..." + snippet[first_space:]
        else:
            snippet = "..." + snippet

    if end < len(content):
        # Find last space to end cleanly
        last_space = snippet.rfind(' ')
        if last_space > len(snippet) - 30:
            snippet = snippet[:last_space] + "..."
        else:
            snippet = snippet + "..."

    return snippet.strip()


def deduplicate_chunks(
    results: List[Dict[str, Any]],
    max_chunks_per_file: int = 1,
    merge_mode: str = "best"
) -> List[Dict[str, Any]]:
    """
    Deduplicate search results when multiple chunks from the same file appear.

    Strategy:
    - Group results by file path (relative_path)
    - For each file with multiple chunks:
      - If merge_mode="best": Keep only the highest-scoring chunk
      - If merge_mode="all": Keep all chunks but add chunk_count metadata
    - Preserve original order based on best score

    Args:
        results: List of search results (may include chunks)
        max_chunks_per_file: Maximum chunks to keep per file (default: 1)
        merge_mode: How to handle multiple chunks:
                   "best" - keep only highest scoring chunk
                   "all" - keep all chunks with metadata

    Returns:
        Deduplicated list of results
    """
    if not results:
        return results

    # Group by file path
    files_to_chunks: Dict[str, List[Dict[str, Any]]] = {}

    for result in results:
        rel_path = result.get('relative_path', '')

        # For chunked files, the relative_path is the same across chunks
        # We need to identify the base file (without chunk info)
        base_path = rel_path

        if base_path not in files_to_chunks:
            files_to_chunks[base_path] = []

        files_to_chunks[base_path].append(result)

    # Determine which score key to use for sorting
    score_key = None
    if results:
        for key in ['rrf_score', 'similarity_score', 'bm25_score']:
            if key in results[0]:
                score_key = key
                break

    # Process each file's chunks
    deduplicated = []

    for base_path, chunks in files_to_chunks.items():
        if len(chunks) == 1:
            # Single result for this file, keep as is
            deduplicated.append(chunks[0])
            continue

        # Multiple chunks from same file
        # Sort by score (descending) using the score_key we found
        if score_key:
            chunks.sort(key=lambda x: x.get(score_key, 0), reverse=True)

        if merge_mode == "best":
            # Keep only the highest-scoring chunk
            best_chunk = chunks[0].copy()

            # Add metadata about multiple matches
            if len(chunks) > 1:
                best_chunk['matched_chunks'] = len(chunks)
                best_chunk['is_chunked_file'] = True

                # Add chunk position info if available
                if 'chunk_index' in best_chunk:
                    best_chunk['best_chunk_index'] = best_chunk['chunk_index']
                    best_chunk['total_file_chunks'] = best_chunk.get('chunk_total', len(chunks))

            deduplicated.append(best_chunk)

        elif merge_mode == "all":
            # Keep up to max_chunks_per_file chunks
            for chunk in chunks[:max_chunks_per_file]:
                chunk_copy = chunk.copy()
                chunk_copy['matched_chunks'] = len(chunks)
                chunk_copy['is_chunked_file'] = True
                deduplicated.append(chunk_copy)

    # Re-sort by original score to maintain ranking
    if deduplicated and score_key:
        deduplicated.sort(key=lambda x: x.get(score_key, 0), reverse=True)

    return deduplicated


def keep_semantic_floor(fused: List[Dict[str, Any]], semantic: List[Dict[str, Any]],
                        floor: int, limit: int) -> List[Dict[str, Any]]:
    """The first ``limit`` fused results, with semantic's top ``floor`` notes always among them.

    Fused rank alone let keyword hits push notes out of the reranker's pool
    that it would have put in the top 10 (Entry 143). Kept notes stay in fused
    order; the reranker sets the final order.
    """
    if floor <= 0:
        return fused[:limit]
    keep = []
    for r in semantic:
        path = r.get('relative_path')
        if path not in keep:
            keep.append(path)
        if len(keep) >= min(floor, limit):
            break
    kept = set(keep)
    for r in fused:
        if len(kept) >= limit:
            break
        kept.add(r.get('relative_path'))
    return [r for r in fused if r.get('relative_path') in kept][:limit]


def _to_bm25_documents(vault_content) -> List[Dict[str, Any]]:
    """Convert whole-file VaultContent objects to BM25 document dicts."""
    return [
        {
            "relative_path": content_obj.relative_path,
            "title": content_obj.title,
            "content": content_obj.content,
            "tags": content_obj.tags,
            "frontmatter": content_obj.frontmatter,
        }
        for content_obj in vault_content
    ]


def _entry_metadata(content) -> Dict[str, Any]:
    """The index metadata stored for one VaultContent (a note or one of its chunks)."""
    return {
        "relative_path": content.relative_path,
        "title": content.title,
        "tags": content.tags,
        "created_date": content.created_date,
        "modified_date": content.modified_date,
        "content_length": len(content.content),
        "frontmatter": content.frontmatter,
        "is_chunk": content.is_chunk,
        "chunk_index": content.chunk_index,
        "chunk_total": content.chunk_total,
        "chunk_start": content.chunk_start,
        "chunk_end": content.chunk_end,
    }


class SynthesisError(SearchError):
    """Synthesis operation failed"""
    pass


class SynthesisClient:
    """
    One vault's index: embedding engine, vault reader, embedding store and BM25.

    The model loads on first use and stays in memory, so the server's
    searches after the first skip the load. The name is historical: the
    engine came from the standalone Synthesis project.
    """

    def __init__(
        self,
        vault_path: Path,
        model: str = "all-MiniLM-L6-v2",
        *,
        storage_dir: Path
    ):
        """
        Initialize the embedding engine client.

        Args:
            vault_path: Path to Obsidian vault
            model: Model name to load (default: all-MiniLM-L6-v2)
            storage_dir: Where embeddings are stored

        Raises:
            SynthesisError: If the engine cannot be imported or initialized
        """
        self.vault_path = vault_path.resolve()
        self.vault_name = vault_path.name
        self.model_name = model
        self.storage_dir = storage_dir
        # Held for the length of a server reindex, so two never run at once
        self.reindex_lock = threading.Lock()

        logger.info(f"Initializing engine: vault={vault_path}, model={model}")

        # Lazy import: loading the engine package pulls in sentence_transformers,
        # which is slow — keep it out of module import time
        try:
            from .engine import EmbeddingEngine, EmbeddingStore, ModelRegistry, VaultReader
            from .storage import model_storage_dir
        except ImportError as e:
            raise SynthesisError(f"Could not import embedding engine: {e}")

        spec = ModelRegistry.get_model(model)
        if spec is None:
            available = list(ModelRegistry.list_models().keys())
            raise SynthesisError(f"Unknown model '{model}'. Available models: {available}")

        # The model itself loads on first use (EmbeddingEngine.model)
        try:
            self.engine = EmbeddingEngine(model, query_prompt=spec.query_prompt,
                                          document_prompt=spec.document_prompt,
                                          max_tokens=spec.max_tokens)
            self.reader = VaultReader(self.vault_path)
            self.store = EmbeddingStore(model_storage_dir(self.storage_dir, model),
                                        vault_path=self.vault_path)
        except (ImportError, RuntimeError, IOError, OSError, ValueError) as e:
            raise SynthesisError(f"Failed to initialize embedding engine: {e}")

        # Initialize BM25 index (for hybrid search)
        try:
            self.bm25_index = BM25Index(storage_dir=self.storage_dir)
            logger.debug("BM25 index initialized")
        except Exception as e:
            logger.warning(f"Could not initialize BM25 index: {e}")
            self.bm25_index = None

    def search(
        self,
        query: str,
        limit: Optional[int] = None,
        file_filter: Optional[List[str]] = None,
        query_embedding: Optional[np.ndarray] = None,
    ) -> Dict[str, Any]:
        """
        Perform semantic search using loaded model.

        This is FAST (~400ms) because model is already in memory.

        Args:
            query: Search query string
            limit: Optional result limit (default: return all)
            file_filter: Optional list of relative paths to search.
                        If provided, only search these files.

        Returns:
            Dict with 'results' key containing search matches:
            {
                "query": str,
                "results": [
                    {
                        "title": str,
                        "relative_path": str,
                        "similarity_score": float,
                        "description": str,
                        "tags": List[str],
                        "obsidian_uri": str,
                        "wiki_link": str,
                        "file_path": str,
                        ...
                    },
                    ...
                ],
                "total": int,
                "model": str
            }

        Raises:
            SynthesisError: If search fails
        """
        try:
            logger.debug(f"Searching: query='{query}', limit={limit}")

            # Default to 10 if no limit specified
            top_k = limit if limit else 10

            # Perform search with optional file filter
            results = self.find_similar(
                query,
                top_k=top_k,
                file_filter=file_filter,
                query_embedding=query_embedding,
            )

            if not results:
                logger.warning(f"No results found for query: {query}")
                return {
                    "query": query,
                    "results": [],
                    "total": 0,
                    "model": self.model_name
                }

            # Enhance results with Obsidian URIs, links, and better snippets
            enhanced_results = []
            for result in results:
                rel_path = result['relative_path']

                # Remove .md extension for URI and wiki link
                path_no_ext = rel_path.rsplit('.md', 1)[0] if rel_path.endswith('.md') else rel_path
                title = result.get('title', path_no_ext.split('/')[-1])

                enhanced_result = dict(result)  # Copy original result

                enhanced_result.update({
                    "obsidian_uri": f"obsidian://vault/{self.vault_name}/{quote(path_no_ext)}",
                    "wiki_link": f"[[{title}]]",
                    "file_path": str(self.vault_path / rel_path)
                })

                # Use frontmatter description if available, otherwise extract snippet
                # This preserves curated descriptions from gleanings
                frontmatter = result.get('frontmatter', {})
                if frontmatter and frontmatter.get('description'):
                    # Use curated description from frontmatter (gleanings have this)
                    enhanced_result['description'] = frontmatter['description']
                elif 'content' in result and result['content']:
                    # No frontmatter description, extract query-aware snippet from content
                    try:
                        better_snippet = extract_relevant_snippet(
                            result['content'],
                            query,
                            snippet_length=200
                        )
                        enhanced_result['description'] = better_snippet
                    except Exception as e:
                        logger.debug(f"Could not extract snippet: {e}")
                        # Keep original description on error

                enhanced_results.append(enhanced_result)

            logger.debug(f"Found {len(enhanced_results)} results")

            # Deduplicate chunks from the same file (keep best-scoring chunk)
            deduplicated_results = deduplicate_chunks(enhanced_results, max_chunks_per_file=1, merge_mode="best")
            logger.debug(f"After deduplication: {len(deduplicated_results)} results")

            # Serialize datetime values to ISO strings for JSON compatibility
            response = {
                "query": query,
                "results": deduplicated_results,
                "total": len(deduplicated_results),
                "model": self.model_name
            }
            return serialize_datetime_values(response)

        except Exception as e:
            logger.error(f"Search failed: {e}", exc_info=True)
            raise SynthesisError(f"Search failed: {e}")

    def bm25_search(
        self,
        query: str,
        limit: Optional[int] = None,
        file_filter: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Perform BM25 keyword search only (for debugging).

        Args:
            query: Search query string
            limit: Optional result limit (default: 10)

        Returns:
            Dict with BM25 results

        Raises:
            SynthesisError: If BM25 not available
        """
        if self.bm25_index is None:
            raise SynthesisError("BM25 index not available. Run 'temoa index' to build it.")

        if limit is None:
            limit = 10

        try:
            bm25_results = self.bm25_index.search(query, limit=limit, file_filter=file_filter)

            # Enhance with Obsidian URIs
            for result in bm25_results:
                rel_path = result['relative_path']
                path_no_ext = rel_path.rsplit('.md', 1)[0] if rel_path.endswith('.md') else rel_path
                title = result.get('title', path_no_ext.split('/')[-1])

                result.update({
                    "obsidian_uri": f"obsidian://vault/{self.vault_name}/{quote(path_no_ext)}",
                    "wiki_link": f"[[{title}]]",
                    "file_path": str(self.vault_path / rel_path)
                })

            response = {
                "query": query,
                "results": bm25_results,
                "total": len(bm25_results),
                "model": self.model_name,
                "search_mode": "bm25"
            }
            return serialize_datetime_values(response)

        except Exception as e:
            logger.error(f"BM25 search failed: {e}", exc_info=True)
            raise SynthesisError(f"BM25 search failed: {e}")

    def hybrid_search(
        self,
        query: str,
        limit: Optional[int] = None,
        file_filter: Optional[List[str]] = None,
        semantic_floor: int = 0,
    ) -> Dict[str, Any]:
        """
        Perform hybrid search combining semantic and keyword (BM25) search.

        This combines the strengths of both approaches:
        - Semantic search: Finds conceptually similar content
        - Keyword (BM25): Finds exact mentions and term matches

        Results are merged using Reciprocal Rank Fusion (RRF).

        Args:
            query: Search query string
            limit: Optional result limit (default: 10)
            file_filter: Optional list of relative paths to search.
                        If provided, only search these files.

        Returns:
            Dict with merged results:
            {
                "query": str,
                "results": [...],  # Merged results with rrf_score
                "total": int,
                "model": str,
                "search_mode": "hybrid"
            }

        Raises:
            SynthesisError: If hybrid search fails or BM25 not available
        """
        if self.bm25_index is None:
            raise SynthesisError(
                "BM25 index not available. Run 'temoa index' to build it."
            )

        try:
            logger.debug(f"Hybrid search: query='{query}', limit={limit}")

            # Default limit
            if limit is None:
                limit = 10

            # Get more results from each to ensure good coverage after merging
            fetch_limit = limit * 3

            # Perform both searches (hybrid always runs semantic + BM25 and
            # fuses them via RRF; client-side re-blending happens downstream).
            semantic_results = []
            bm25_results = []

            # Semantic search. The query is embedded once, here, and reused
            # below to score BM25-only hits
            query_embedding = self.engine.embed_text(query)
            semantic_data = self.search(query, limit=fetch_limit, file_filter=file_filter,
                                        query_embedding=query_embedding)
            semantic_results = semantic_data.get('results', [])
            logger.debug(f"Semantic search found {len(semantic_results)} results")

            # Keyword (BM25) search
            if self.bm25_index.exists():
                bm25_results = self.bm25_index.search(query, limit=fetch_limit, file_filter=file_filter)
                logger.debug(f"BM25 search found {len(bm25_results)} results")

                # Enhance BM25 results with same format as semantic results
                for result in bm25_results:
                    rel_path = result['relative_path']
                    path_no_ext = rel_path.rsplit('.md', 1)[0] if rel_path.endswith('.md') else rel_path
                    title = result.get('title', path_no_ext.split('/')[-1])

                    result.update({
                        "obsidian_uri": f"obsidian://vault/{self.vault_name}/{quote(path_no_ext)}",
                        "wiki_link": f"[[{title}]]",
                        "file_path": str(self.vault_path / rel_path)
                    })

            # Merge using Reciprocal Rank Fusion
            merged_results = reciprocal_rank_fusion([semantic_results, bm25_results])

            # IMPORTANT: Boost top BM25 results that don't appear in semantic results
            # RRF penalizes documents that only appear in one list, but high BM25 matches
            # (exact keyword mentions) should still rank well even without semantic match
            semantic_paths = {r.get('relative_path') for r in semantic_results}

            # Get max RRF score to understand the scale
            max_rrf = max((r.get('rrf_score', 0) for r in merged_results), default=0.1)

            # Get max BM25 score for relative scoring
            max_bm25 = bm25_results[0].get('bm25_score', 1.0) if bm25_results else 1.0

            # Apply conservative boost for top-10 BM25-only results so strong
            # exact-keyword hits aren't buried by RRF when absent from semantic.
            for bm25_result in bm25_results[:10]:
                path = bm25_result.get('relative_path')
                if path not in semantic_paths:
                    bm25_score = bm25_result.get('bm25_score', 0)
                    for merged_result in merged_results:
                        if merged_result.get('relative_path') == path:
                            score_ratio = bm25_score / max_bm25
                            boost_multiplier = score_ratio * 0.95  # Conservative: 0 to 0.95
                            merged_result['rrf_score'] = max_rrf * boost_multiplier
                            break

            # Re-sort by RRF score
            merged_results.sort(key=lambda x: x.get('rrf_score', 0), reverse=True)

            # Each result gets both scores. A BM25-only hit gets its semantic
            # similarity from its note's first chunk, found in one pass over
            # the metadata for all of them
            semantic_by_path = {}
            for r in semantic_results:
                semantic_by_path.setdefault(r.get('relative_path'), r)
            bm25_by_path = {}
            for r in bm25_results:
                bm25_by_path.setdefault(r.get('relative_path'), r)

            bm25_only = {r.get('relative_path') for r in merged_results} - semantic_by_path.keys()
            first_index = {}
            embeddings_array = None
            if bm25_only:
                embeddings_array, metadata_list, _ = self.store.load_embeddings()
                if metadata_list is not None:
                    for idx, meta in enumerate(metadata_list):
                        path = meta.get('relative_path')
                        if path in bm25_only and path not in first_index:
                            first_index[path] = idx
                            if len(first_index) == len(bm25_only):
                                break

            for result in merged_results:
                path = result.get('relative_path')
                semantic_match = semantic_by_path.get(path)
                if semantic_match is not None:
                    result['similarity_score'] = semantic_match.get('similarity_score', 0.0)
                elif embeddings_array is not None and path in first_index:
                    similarity = self.engine.similarity(query_embedding, embeddings_array[first_index[path]])
                    result['similarity_score'] = float(similarity)
                else:
                    # Not in the embedding index (shouldn't happen)
                    result['similarity_score'] = 0.0

                bm25_match = bm25_by_path.get(path)
                result['bm25_score'] = bm25_match.get('bm25_score', 0.0) if bm25_match is not None else 0.0

            logger.debug(f"Hybrid search merged {len(merged_results)} results (before dedup)")

            # Deduplicate chunks from the same file (keep best-scoring chunk)
            deduplicated_results = deduplicate_chunks(merged_results, max_chunks_per_file=1, merge_mode="best")
            logger.debug(f"After deduplication: {len(deduplicated_results)} results")

            # Limit final results, keeping semantic's best notes in the pool
            deduplicated_results = keep_semantic_floor(
                deduplicated_results, semantic_results, semantic_floor, limit)

            # Add descriptions (frontmatter if available, otherwise content snippet)
            for result in deduplicated_results:
                if 'description' not in result or not result['description']:
                    frontmatter = result.get('frontmatter', {})
                    if frontmatter and frontmatter.get('description'):
                        result['description'] = frontmatter['description']
                    elif 'content' in result and result['content']:
                        try:
                            result['description'] = extract_relevant_snippet(
                                result['content'], query, snippet_length=200
                            )
                        except Exception:
                            pass

            response = {
                "query": query,
                "results": deduplicated_results,
                "total": len(deduplicated_results),
                "model": self.model_name,
                "search_mode": "hybrid"
            }
            return serialize_datetime_values(response)

        except Exception as e:
            logger.error(f"Hybrid search failed: {e}", exc_info=True)
            raise SynthesisError(f"Hybrid search failed: {e}")

    def find_similar(
        self,
        query_text: str,
        top_k: int = 10,
        file_filter: Optional[List[str]] = None,
        query_embedding: Optional[np.ndarray] = None,
    ) -> List[Dict]:
        """Semantic retrieval: the top_k notes most similar to query_text.

        Args:
            query_text: Text to search for
            top_k: Number of distinct notes to return
            file_filter: Optional list of relative paths to search
            query_embedding: query_text already embedded (hybrid search
                embeds it once for both of its uses)

        Returns:
            Result dicts: a copy of the best chunk's metadata per note, with
            similarity_score and the frontmatter description (or None)
        """
        embeddings, metadata, _ = self.store.load_embeddings()
        if embeddings is None:
            logger.error("No embeddings found. Run temoa index first.")
            return []

        if query_embedding is None:
            query_embedding = self.engine.embed_text(query_text)

        # Score every entry; a file filter masks out the rest rather than
        # copying the allowed rows out of the embedding matrix
        all_scores = self.engine.similarities(query_embedding, embeddings)
        if file_filter is not None:
            allowed_paths = set(file_filter)
            mask = np.fromiter((meta.get('relative_path') in allowed_paths for meta in metadata),
                               dtype=bool, count=len(metadata))
            if not mask.any():
                logger.warning(f"File filter matched 0 files out of {len(metadata)} total")
                return []
            logger.info(f"File filter: searching {int(mask.sum())} of {len(metadata)} entries")
        else:
            mask = None

        # Keep the best-scoring chunk per file so top_k counts distinct
        # notes rather than chunks.
        best_per_path: Dict[Any, Tuple[int, float]] = {}
        for idx, sim in enumerate(all_scores):
            if mask is not None and not mask[idx]:
                continue
            path = metadata[idx].get("relative_path", idx)
            sim_f = float(sim)
            prev = best_per_path.get(path)
            if prev is None or sim_f > prev[1]:
                best_per_path[path] = (idx, sim_f)

        similar = sorted(best_per_path.values(), key=lambda x: x[1], reverse=True)[:top_k]

        results = []
        for idx, similarity in similar:
            result = metadata[idx].copy()
            result["similarity_score"] = float(similarity)
            # The frontmatter description, from the index. Without one the
            # description stays None: run_search fills it for the results it
            # returns, and content reranking for the notes it reads anyway
            fm_description = (result.get("frontmatter") or {}).get("description")
            result["description"] = fm_description or None
            results.append(result)

        return results

    def _index_stats(self) -> Dict[str, Any]:
        """Statistics about the embedding store; empty when there is no index."""
        stats = self.store.get_stats() or {}
        if self.store.exists():
            embeddings, metadata, _ = self.store.load_embeddings()
            if embeddings is not None and metadata is not None:
                stats.update({
                    # Notes, not index entries: a chunked note has several
                    # entries (num_embeddings counts those)
                    "total_files": len({m["relative_path"] for m in metadata}),
                    "avg_content_length": np.mean([m.get("content_length", 0) for m in metadata]),
                    "total_tags": len(set(tag for m in metadata for tag in m.get("tags", []))),
                    "directories": len(set(Path(m["relative_path"]).parent.as_posix() for m in metadata)),
                })
        return stats

    def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about indexed vault.

        Returns:
            Dict with vault statistics:
            {
                "file_count": int,
                "model_info": {...},
                "embedding_dim": int,
                ...
            }

        Raises:
            SynthesisError: If stats retrieval fails
        """
        try:
            logger.info(f"Getting stats from storage_dir: {self.storage_dir}")
            stats = self._index_stats()

            if not stats:
                logger.warning("No index stats. Checking if files exist...")
                logger.warning(f"Storage directory: {self.storage_dir}")
                logger.warning(f"Directory exists: {self.storage_dir.exists()}")
                if self.storage_dir.exists():
                    import os
                    files = os.listdir(self.storage_dir)
                    logger.warning(f"Files in storage_dir: {files}")

                return {
                    "file_count": 0,
                    "model_info": {"model_name": self.model_name},
                    "error": "No embeddings found"
                }

            return stats

        except Exception as e:
            logger.error(f"Failed to get stats: {e}", exc_info=True)
            raise SynthesisError(f"Failed to get stats: {e}")

    def _ensure_bm25(self, vault_content, show_progress: bool = False) -> None:
        """Build the keyword index from whole-file content if it doesn't exist
        (first run after the move from rank_bm25 to FTS5, or a deleted file)."""
        if self.bm25_index is None or self.bm25_index.exists():
            return
        if show_progress:
            print("Building BM25 keyword index...")
        try:
            self.bm25_index.build(_to_bm25_documents(vault_content))
        except Exception as e:
            logger.warning(f"BM25 indexing failed: {e}")

    def _find_changed_files(self, show_progress: bool = True) -> Optional[Dict[str, List]]:
        """
        Find new, modified, and deleted files by comparing current vault state
        with file_tracking from the last index.

        Returns:
            Dict with keys "new", "modified", "deleted", "vault_content" containing
            lists of files and the full vault content read during the scan, or None
            if no previous index exists (should do full rebuild).

        Implementation notes:
            - Uses modification dates to detect changes
            - Deleted files are detected by absence from current vault
            - New files are detected by absence from file_tracking
            - vault_content is included so callers can reuse the read without a second scan
        """
        # Load existing index to get file tracking
        _, _, index_info = self.store.load_embeddings()

        if not index_info or "file_tracking" not in index_info:
            # No previous index or no tracking data, must do full rebuild
            logger.info("No file_tracking found, full rebuild required")
            return None

        file_tracking = index_info["file_tracking"]
        logger.info(f"Loaded file_tracking with {len(file_tracking)} files")

        # Read current vault state
        vault_content = self.reader.read_vault(show_progress=show_progress)
        current_files = {c.relative_path: c for c in vault_content}

        new_files = []
        modified_files = []
        deleted_paths = []

        # Find new and modified files
        for path, content in current_files.items():
            if path not in file_tracking:
                # New file - not in previous index
                new_files.append(content)
                logger.debug(f"New file: {path}")
            else:
                # Check if modified by comparing modification dates
                tracked = file_tracking[path]
                current_mtime = content.modified_date
                tracked_mtime = tracked.get("modified_date")

                if current_mtime != tracked_mtime:
                    # File was modified
                    modified_files.append(content)
                    logger.debug(f"Modified file: {path} (old: {tracked_mtime}, new: {current_mtime})")

        # Find deleted files (in tracking but not in current vault)
        for path in file_tracking.keys():
            if path not in current_files:
                deleted_paths.append(path)
                logger.debug(f"Deleted file: {path}")

        logger.info(f"Changes detected: {len(new_files)} new, {len(modified_files)} modified, {len(deleted_paths)} deleted")

        return {
            "new": new_files,
            "modified": modified_files,
            "deleted": deleted_paths,
            "vault_content": list(current_files.values())
        }

    def _merge_embeddings(
        self,
        new_embeddings: np.ndarray,
        new_metadata: List[Dict[str, Any]],
        changes: Dict[str, List]
    ) -> None:
        """
        Merge new/updated embeddings with existing index.

        Every existing entry of a deleted or modified note is removed (a
        chunked note has one entry per chunk); the new entries are appended.

        Args:
            new_embeddings: Embeddings for every entry of the modified and new notes
            new_metadata: Metadata for the same entries, same order
            changes: Dict with "new", "modified" (content objects) and "deleted" (paths)

        Raises:
            SynthesisError: If merge fails
        """
        import numpy as np

        # Load existing embeddings
        old_embeddings, old_metadata, index_info = self.store.load_embeddings()

        if old_embeddings is None or old_metadata is None:
            # No existing index, just save new ones
            logger.info("No existing embeddings, saving new embeddings directly")
            model_info = {
                "model_name": self.engine.model_name,
                "embedding_dim": new_embeddings.shape[1] if len(new_embeddings.shape) > 1 else 0
            }
            self.store.save_embeddings(new_embeddings, new_metadata, model_info)
            return

        logger.info(f"Merging: {len(old_embeddings)} existing + {len(changes['new'])} new + {len(changes['modified'])} modified - {len(changes['deleted'])} deleted")

        # A note can have several entries (one per chunk). Drop every entry of
        # each deleted or modified note, keep everything else in order, then
        # append the fresh entries for modified and new notes, whatever their
        # number. (The previous position-based merge assumed one entry per
        # note: it deleted one chunk of a deleted note and overwrote one chunk
        # of a modified note, leaving stale chunks behind.)
        replaced = set(changes["deleted"])
        replaced.update(c.relative_path for c in changes["modified"])

        embeddings_list = []
        metadata_list = []
        for emb, meta in zip(old_embeddings, old_metadata):
            if meta["relative_path"] in replaced:
                continue
            embeddings_list.append(emb)
            metadata_list.append(meta)

        for emb, meta in zip(new_embeddings, new_metadata):
            embeddings_list.append(emb)
            metadata_list.append(meta)

        # Convert back to numpy array
        merged_embeddings = np.array(embeddings_list)

        logger.info(f"Merge complete: {len(merged_embeddings)} total files in index")

        # Save merged result (save_embeddings will rebuild file_tracking with correct positions)
        model_info = {
            "model_name": self.engine.model_name,
            "embedding_dim": merged_embeddings.shape[1] if len(merged_embeddings.shape) > 1 else 0
        }
        self.store.save_embeddings(merged_embeddings, metadata_list, model_info)

    def reindex(
        self,
        force: bool = True,
        enable_chunking: bool = False,
        chunk_size: int = 2000,
        chunk_overlap: int = 400,
        chunk_threshold: int = 4000,
        show_progress: bool = True
    ) -> Dict[str, Any]:
        """
        Trigger re-indexing of the vault.

        When force=False (incremental mode):
        - Only processes new/modified files
        - Detects deletions and removes them from index
        - Much faster for daily use (seconds vs minutes)
        - Falls back to full rebuild if no previous index exists

        When force=True (full rebuild):
        - Processes ALL files from scratch
        - Use for first-time indexing, model changes, or troubleshooting

        Args:
            force: Force full rebuild (default: True)
            enable_chunking: Enable adaptive chunking for large files (default: False)
            chunk_size: Target size for each chunk in characters (default: 2000)
            chunk_overlap: Number of overlapping characters between chunks (default: 400)
            chunk_threshold: Minimum file size before chunking is applied (default: 4000)

        Returns:
            Dict with reindexing results:
            {
                "status": "success",
                "files_indexed": int,
                "files_new": int (incremental only),
                "files_modified": int (incremental only),
                "files_deleted": int (incremental only),
                "model": str,
                "chunking_enabled": bool,
                "total_chunks": int (if chunking enabled)
            }

        Raises:
            SynthesisError: If reindexing fails
        """
        try:
            logger.info(f"Starting vault reindex (force={force})...")

            # Check if incremental reindex is possible
            if not force:
                changes = self._find_changed_files(show_progress=show_progress)

                if changes is None:
                    # No previous index, fall back to full rebuild
                    logger.info("No existing index found, performing full rebuild")
                    force = True
                elif not changes["new"] and not changes["modified"] and not changes["deleted"]:
                    # No changes detected
                    logger.info("No changes detected, index is up to date")
                    self._ensure_bm25(changes["vault_content"], show_progress)
                    return {
                        "status": "success",
                        "files_indexed": 0,
                        "files_new": 0,
                        "files_modified": 0,
                        "files_deleted": 0,
                        "model": self.model_name,
                        "message": "No changes detected, index already up to date"
                    }

            # Full rebuild path
            if force:
                logger.info("Performing full rebuild...")
                if enable_chunking:
                    logger.info(f"Chunking enabled: size={chunk_size}, overlap={chunk_overlap}, threshold={chunk_threshold}")

                # Read vault content
                logger.info("Reading vault files...")
                vault_content = self.reader.read_vault(
                    enable_chunking=enable_chunking,
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                    chunk_threshold=chunk_threshold,
                    show_progress=show_progress
                )

                if not vault_content:
                    logger.error("No content found in vault")
                    raise SynthesisError("No content found in vault")

                logger.info(f"Read {len(vault_content)} files from vault")

                # Build BM25 index from whole files (same granularity as incremental
                # reindex, even when semantic embeddings are chunked).
                if self.bm25_index is not None:
                    logger.info("Building BM25 keyword index...")
                    if show_progress:
                        print(f"Building BM25 keyword index...")
                    try:
                        bm25_content = (
                            self.reader.read_vault(enable_chunking=False, show_progress=False)
                            if enable_chunking
                            else vault_content
                        )
                        documents = _to_bm25_documents(bm25_content)
                        self.bm25_index.build(documents)
                        logger.info(f"✓ BM25 index built: {len(documents)} documents")
                        if show_progress:
                            print(f"✓ BM25 index built")
                    except Exception as e:
                        logger.warning(f"BM25 indexing failed: {e}")

                # Build semantic embeddings (slow - takes minutes).
                # Keep the previous index on disk until save_embeddings() swaps
                # the new files into place atomically, so search stays live.
                logger.info("Building semantic embeddings (this may take several minutes)...")
                if show_progress:
                    print(f"Loading embedding model ({self.model_name}) and preparing {len(vault_content)} items...")

                texts = [content.content for content in vault_content]
                embeddings = self.engine.embed_texts(texts, show_progress=show_progress)

                metadata = [_entry_metadata(content) for content in vault_content]

                model_info = {
                    "model_name": self.engine.model_name,
                    "embedding_dim": embeddings.shape[1] if len(embeddings.shape) > 1 else 0,
                    "vault_path": str(self.vault_path.resolve()),
                    "vault_name": self.vault_path.name,
                    "indexed_at": datetime.now().isoformat(),
                    "chunking_enabled": enable_chunking,
                    "chunk_size": chunk_size if enable_chunking else None,
                    "chunk_overlap": chunk_overlap if enable_chunking else None,
                    "chunk_threshold": chunk_threshold if enable_chunking else None,
                    "chunk_strategy": self.reader.chunk_strategy if enable_chunking else None,
                }

                self.store.save_embeddings(embeddings, metadata, model_info)

                files_indexed = len(vault_content)
                num_chunks = sum(1 for c in vault_content if c.is_chunk)
                num_files = len(set(c.relative_path for c in vault_content))

                if enable_chunking and num_chunks > 0:
                    logger.info(f"✓ Semantic indexing complete: {num_files} files → {files_indexed} content items ({num_chunks} chunks)")
                else:
                    logger.info(f"✓ Semantic indexing complete: {files_indexed} files indexed")

                logger.info(f"✓ Full reindexing complete")

                result = {
                    "status": "success",
                    "files_indexed": files_indexed,
                    "model": self.model_name,
                    "chunking_enabled": enable_chunking
                }

                if enable_chunking and num_chunks > 0:
                    result["total_files"] = num_files
                    result["total_chunks"] = num_chunks
                    result["message"] = f"Successfully reindexed {num_files} files ({num_chunks} chunks, {files_indexed - num_chunks} whole files)"
                else:
                    result["message"] = f"Successfully reindexed {files_indexed} files"

                return result

            # Incremental rebuild path
            else:
                logger.info(f"Performing incremental reindex: {len(changes['new'])} new, {len(changes['modified'])} modified, {len(changes['deleted'])} deleted")
                if enable_chunking:
                    logger.info(f"Chunking enabled: size={chunk_size}, overlap={chunk_overlap}, threshold={chunk_threshold}")

                # Keyword index: replace the changed notes, drop the deleted
                # ones. _find_changed_files read whole files, one BM25
                # document each, whatever the semantic chunking
                if self.bm25_index is not None:
                    try:
                        if self.bm25_index.exists():
                            self.bm25_index.update(_to_bm25_documents(changes["modified"] + changes["new"]),
                                                   changes["deleted"])
                        else:
                            self._ensure_bm25(changes["vault_content"], show_progress)
                    except Exception as e:
                        logger.warning(f"BM25 indexing failed: {e}")

                # Embed only changed files; with chunking, a long note becomes
                # several entries, read again through the chunking reader
                changed_files = changes["modified"] + changes["new"]
                if enable_chunking:
                    expanded = []
                    for content in changed_files:
                        expanded.extend(self.reader.read_file_chunked(
                            self.vault_path / content.relative_path,
                            chunk_size=chunk_size,
                            chunk_overlap=chunk_overlap,
                            chunk_threshold=chunk_threshold,
                        ) or [content])
                    changed_files = expanded

                if changed_files:
                    logger.info(f"Embedding {len(changed_files)} changed files...")
                    if show_progress:
                        print(f"Loading embedding model ({self.model_name}) and preparing {len(changed_files)} items...")
                    texts = [content.content for content in changed_files]
                    embeddings = self.engine.embed_texts(texts, show_progress=show_progress)

                    metadata = [_entry_metadata(content) for content in changed_files]

                    # Merge with existing embeddings
                    self._merge_embeddings(embeddings, metadata, changes)
                    logger.info(f"✓ Incremental reindexing complete")
                else:
                    # Only deletions, no new embeddings to create
                    logger.info("Processing deletions only...")
                    self._merge_embeddings(np.array([]), [], changes)

                return {
                    "status": "success",
                    "files_indexed": len(changed_files),
                    "files_new": len(changes["new"]),
                    "files_modified": len(changes["modified"]),
                    "files_deleted": len(changes["deleted"]),
                    "model": self.model_name,
                    "message": f"Incremental reindex: {len(changes['new'])} new, {len(changes['modified'])} modified, {len(changes['deleted'])} deleted"
                }

        except Exception as e:
            logger.error(f"Reindexing failed: {e}", exc_info=True)
            raise SynthesisError(f"Reindexing failed: {e}")

    def __repr__(self) -> str:
        return (
            f"SynthesisClient(vault={self.vault_name}, "
            f"model={self.model_name})"
        )
