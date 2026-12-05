"""
Main embedding generation pipeline for the Synthesis Project.
"""
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from .engine import EmbeddingEngine
from .vault_reader import VaultReader, VaultContent
from .store import EmbeddingStore
from .models import ModelRegistry

logger = logging.getLogger(__name__)


class EmbeddingPipeline:
    """Main pipeline for processing vault content and generating embeddings."""
    
    def __init__(
        self,
        vault_root: Path,
        storage_dir: Path,
        model_name: str = "all-MiniLM-L6-v2"
    ):
        """Initialize the embedding pipeline.
        
        Args:
            vault_root: Path to Obsidian vault root
            storage_dir: Directory to store embeddings
            model_name: Sentence transformer model name
        """
        self.vault_root = Path(vault_root)
        self.base_storage_dir = Path(storage_dir)
        self.model_name = model_name
        
        # Validate model
        if not ModelRegistry.validate_model(model_name):
            available_models = list(ModelRegistry.list_models().keys())
            raise ValueError(f"Unknown model '{model_name}'. Available models: {available_models}")
        
        from ..storage import model_storage_dir
        actual_storage_dir = model_storage_dir(self.base_storage_dir, model_name)
        
        self.engine = EmbeddingEngine(model_name)
        self.reader = VaultReader(vault_root)
        self.store = EmbeddingStore(actual_storage_dir, vault_path=vault_root)
        
        logger.info(f"Pipeline initialized: {vault_root} -> {actual_storage_dir} (model: {model_name})")

    def clean_stale_entries(self) -> int:
        """
        Remove index entries for files that no longer exist on disk.

        Returns:
            Number of stale entries removed
        """
        if not self.store.exists():
            return 0

        embeddings, metadata, index_info = self.store.load_embeddings()
        if embeddings is None or metadata is None:
            return 0

        # Check which files still exist
        existing_indices = []
        stale_paths = []

        for i, meta in enumerate(metadata):
            file_path = self.vault_root / meta['relative_path']
            if file_path.exists():
                existing_indices.append(i)
            else:
                stale_paths.append(meta['relative_path'])

        stale_count = len(stale_paths)

        if stale_count == 0:
            logger.debug("No stale entries found in index")
            return 0

        # Log stale files
        logger.info(f"Found {stale_count} stale entries in index:")
        for path in stale_paths[:10]:  # Show first 10
            logger.info(f"  - {path}")
        if stale_count > 10:
            logger.info(f"  ... and {stale_count - 10} more")

        # Filter embeddings and metadata to keep only existing files
        filtered_embeddings = embeddings[existing_indices]
        filtered_metadata = [metadata[i] for i in existing_indices]

        # Save filtered index
        self.store.save_embeddings(filtered_embeddings, filtered_metadata, index_info)

        logger.info(f"Cleaned {stale_count} stale entries from index ({len(filtered_metadata)} entries remaining)")
        return stale_count

    def process_vault(self, force_rebuild: bool = False, limit: Optional[int] = None,
                     use_strategic_subset: bool = False, enable_chunking: bool = False,
                     chunk_size: int = 2000, chunk_overlap: int = 400,
                     chunk_threshold: int = 4000) -> bool:
        """Process vault and generate embeddings.

        Args:
            force_rebuild: If True, regenerate even if embeddings exist
            limit: Optional limit on number of files (for testing)
            use_strategic_subset: If True, use strategic ~200 file subset
            enable_chunking: If True, split large files into chunks
            chunk_size: Target size for each chunk in characters (default: 2000)
            chunk_overlap: Number of overlapping characters between chunks (default: 400)
            chunk_threshold: Minimum file size before chunking is applied (default: 4000)

        Returns:
            True if processing completed successfully
        """
        # Clean stale entries before checking if we need to rebuild
        if self.store.exists():
            stale_count = self.clean_stale_entries()
            if stale_count > 0:
                logger.info(f"Removed {stale_count} stale file(s) from index")

        if self.store.exists() and not force_rebuild:
            logger.info("Embeddings already exist. Use force_rebuild=True to regenerate.")
            return True

        if force_rebuild:
            logger.info("Force rebuild requested - existing embeddings will be replaced on save")

        logger.info("Starting vault processing...")
        if enable_chunking:
            logger.info(f"Chunking enabled: size={chunk_size}, overlap={chunk_overlap}, threshold={chunk_threshold}")

        if use_strategic_subset:
            logger.info("Using strategic subset selection")
            strategic_files = self.reader.get_strategic_subset()
            vault_content = []
            if enable_chunking:
                for file_path in strategic_files:
                    chunks = self.reader.read_file_chunked(
                        file_path,
                        chunk_size=chunk_size,
                        chunk_overlap=chunk_overlap,
                        chunk_threshold=chunk_threshold
                    )
                    vault_content.extend(chunks)
            else:
                for file_path in strategic_files:
                    content = self.reader.read_file(file_path)
                    if content and content.content.strip():
                        vault_content.append(content)
        else:
            vault_content = self.reader.read_vault(
                limit=limit,
                enable_chunking=enable_chunking,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                chunk_threshold=chunk_threshold
            )

        if not vault_content:
            logger.error("No content found in vault")
            return False

        logger.info(f"Processing {len(vault_content)} content items")

        texts = [content.content for content in vault_content]
        embeddings = self.engine.embed_texts(texts, show_progress=True)

        metadata = []
        for content in vault_content:
            meta = {
                "relative_path": content.relative_path,
                "title": content.title,
                "tags": content.tags,
                "created_date": content.created_date,
                "modified_date": content.modified_date,
                "content_length": len(content.content),
                "frontmatter": content.frontmatter,
                # Chunk metadata
                "is_chunk": content.is_chunk,
                "chunk_index": content.chunk_index,
                "chunk_total": content.chunk_total,
                "chunk_start": content.chunk_start,
                "chunk_end": content.chunk_end
            }
            metadata.append(meta)

        model_info = {
            "model_name": self.engine.model_name,
            "embedding_dim": embeddings.shape[1] if len(embeddings.shape) > 1 else 0,
            "chunking_enabled": enable_chunking,
            "chunk_size": chunk_size if enable_chunking else None,
            "chunk_overlap": chunk_overlap if enable_chunking else None,
            "chunk_threshold": chunk_threshold if enable_chunking else None
        }

        self.store.save_embeddings(embeddings, metadata, model_info)

        logger.info("Vault processing completed successfully")
        return True
    
    def find_similar(
        self,
        query_text: str,
        top_k: int = 10,
        file_filter: Optional[List[str]] = None,
        query_embedding: Optional[np.ndarray] = None,
    ) -> List[Dict]:
        """Find content similar to query text.

        Args:
            query_text: Text to search for
            top_k: Number of results to return
            file_filter: Optional list of relative paths to search.
                        If provided, only search these files.
            query_embedding: query_text already embedded (hybrid search
                        embeds it once for both of its uses)

        Returns:
            List of result dicts with similarity scores and metadata
        """
        embeddings, metadata, index_info = self.store.load_embeddings()
        if embeddings is None:
            logger.error("No embeddings found. Run process_vault() first.")
            return []

        # NEW: Apply file filter if provided
        if file_filter is not None:
            # Convert file_filter to set for O(1) lookup
            allowed_paths = set(file_filter)

            # Filter embeddings and metadata
            filtered_indices = [
                i for i, meta in enumerate(metadata)
                if meta.get('relative_path') in allowed_paths
            ]

            if not filtered_indices:
                logger.warning(f"File filter matched 0 files out of {len(metadata)} total")
                return []

            logger.info(f"File filter: searching {len(filtered_indices)} files (filtered from {len(metadata)} total)")

            # Create filtered views
            embeddings = embeddings[filtered_indices]
            metadata = [metadata[i] for i in filtered_indices]

        if query_embedding is None:
            query_embedding = self.engine.embed_text(query_text)

        # Score every entry, then keep the best-scoring chunk per file so
        # top_k counts distinct notes rather than chunks.
        all_scores = self.engine.similarities(query_embedding, embeddings)
        best_per_path: Dict[Any, Tuple[int, float]] = {}
        for idx, sim in enumerate(all_scores):
            path = metadata[idx].get("relative_path", idx)
            sim_f = float(sim)
            prev = best_per_path.get(path)
            if prev is None or sim_f > prev[1]:
                best_per_path[path] = (idx, sim_f)

        similar_indices = sorted(
            best_per_path.values(), key=lambda x: x[1], reverse=True
        )[:top_k]

        results = []
        for idx, similarity in similar_indices:
            result = metadata[idx].copy()
            result["similarity_score"] = float(similarity)

            # The frontmatter description, from the index. Without one the
            # description stays None: run_search fills it for the results it
            # returns, and content reranking for the notes it reads anyway
            fm_description = (result.get("frontmatter") or {}).get("description")
            result["description"] = fm_description or None

            results.append(result)

        return results

    def get_stats(self) -> Dict:
        """Get statistics about the embedding store."""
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
                    "directories": len(set(Path(m["relative_path"]).parent.as_posix() for m in metadata))
                })
        
        return stats


SNIPPET_SOURCE_CHARS = 20000  # clean at most this much body for a 150-char snippet


def content_snippet(content: str, max_length: int = 150) -> str:
    """The start of cleaned note text, cut at a sentence or word boundary."""
    content = content.strip()
    if len(content) <= max_length:
        return content
    truncated = content[:max_length]
    if '.' in truncated:
        last_sentence = truncated.rfind('.')
        if last_sentence > max_length * 0.5:
            return truncated[:last_sentence + 1]
    elif ' ' in truncated:
        last_space = truncated.rfind(' ')
        return truncated[:last_space] + "..."
    else:
        return truncated + "..."
    # A period in the first half and none later: empty, as before 2026-12-04
    # (kept so the cross-encoder's input did not change with this refactor)
    return ""


def body_snippet(body: str, max_length: int = 150) -> str:
    """Description for a note without a frontmatter one: the start of its body.

    Only the start is cleaned; a whole book is not read for 150 characters.
    """
    from .vault_reader import VaultReader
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
