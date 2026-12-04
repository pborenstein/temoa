"""
Embedding storage and persistence for the Synthesis Project.
"""
import json
import logging
import os
import time
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import numpy as np
from datetime import datetime

logger = logging.getLogger(__name__)


class EmbeddingStore:
    """Handles storage and retrieval of embeddings with metadata."""
    
    def __init__(self, storage_dir: Path):
        """Initialize embedding store.
        
        Args:
            storage_dir: Directory to store embeddings and metadata
        """
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        
        self.embeddings_file = self.storage_dir / "embeddings.npy"
        self.metadata_file = self.storage_dir / "metadata.json"
        self.index_file = self.storage_dir / "index.json"
        
        logger.info(f"EmbeddingStore initialized at: {self.storage_dir}")
    
    def save_embeddings(
        self,
        embeddings: np.ndarray,
        metadata: List[Dict[str, Any]],
        model_info: Dict[str, str]
    ) -> None:
        """Save embeddings and metadata to disk.
        
        Args:
            embeddings: Array of embeddings
            metadata: List of metadata dicts (one per embedding)
            model_info: Information about the model used
        """
        if len(embeddings) != len(metadata):
            raise ValueError("Embeddings and metadata must have same length")

        # Build file tracking map for incremental indexing
        file_tracking = {}
        for i, meta in enumerate(metadata):
            file_tracking[meta["relative_path"]] = {
                "modified_date": meta.get("modified_date"),
                "content_length": meta.get("content_length"),
                "index_position": i
            }

        index_data = {
            "model_info": model_info,
            "created_at": datetime.now().isoformat(),
            "num_embeddings": len(embeddings),
            "embedding_dim": embeddings.shape[1] if len(embeddings.shape) > 1 else 0,
            "file_tracking": file_tracking,
            "files": {
                "embeddings": str(self.embeddings_file.name),
                "metadata": str(self.metadata_file.name)
            }
        }

        # Write all three files to temp names first, then swap into place with
        # os.replace so concurrent readers never see half-written JSON or npy
        # files and a failed write leaves the existing index untouched.
        tmp_emb = self.embeddings_file.with_name(self.embeddings_file.name + ".tmp")
        tmp_meta = self.metadata_file.with_name(self.metadata_file.name + ".tmp")
        tmp_index = self.index_file.with_name(self.index_file.name + ".tmp")
        tmps = (tmp_emb, tmp_meta, tmp_index)
        try:
            # Pass a file object to np.save so it doesn't append a second ".npy".
            with open(tmp_emb, "wb") as f:
                np.save(f, embeddings)
            with open(tmp_meta, "w") as f:
                json.dump(metadata, f, indent=2, default=str)
            with open(tmp_index, "w") as f:
                json.dump(index_data, f, indent=2)

            os.replace(tmp_emb, self.embeddings_file)
            os.replace(tmp_meta, self.metadata_file)
            os.replace(tmp_index, self.index_file)
        except Exception:
            for tmp in tmps:
                try:
                    if tmp.exists():
                        tmp.unlink()
                except OSError:
                    pass
            raise

        logger.info(f"Saved {len(embeddings)} embeddings to {self.storage_dir}")
    
    def load_embeddings(self) -> Tuple[Optional[np.ndarray], Optional[List[Dict]], Optional[Dict]]:
        """Load embeddings and metadata from disk.
        
        Returns:
            Tuple of (embeddings_array, metadata_list, index_info)
            Returns (None, None, None) if no saved data exists
        """
        if not self.embeddings_file.exists() or not self.metadata_file.exists():
            logger.info("No saved embeddings found")
            return None, None, None

        for attempt in range(2):
            try:
                embeddings = np.load(self.embeddings_file)

                with open(self.metadata_file, 'r') as f:
                    metadata = json.load(f)

                if len(embeddings) != len(metadata):
                    if attempt == 0:
                        time.sleep(0.05)
                        continue
                    logger.error(
                        f"Embeddings ({len(embeddings)}) and metadata ({len(metadata)}) length mismatch"
                    )
                    return None, None, None

                index_info = None
                if self.index_file.exists():
                    with open(self.index_file, 'r') as f:
                        index_info = json.load(f)

                logger.info(f"Loaded {len(embeddings)} embeddings from {self.storage_dir}")
                return embeddings, metadata, index_info

            except Exception as e:
                if attempt == 0:
                    time.sleep(0.05)
                    continue
                logger.error(f"Failed to load embeddings: {e}")
                return None, None, None

        return None, None, None
    
    def exists(self) -> bool:
        """Check if embeddings exist on disk."""
        return self.embeddings_file.exists() and self.metadata_file.exists()
    
    def get_stats(self) -> Optional[Dict]:
        """Get statistics about stored embeddings."""
        if not self.exists():
            return None
        
        try:
            with open(self.index_file, 'r') as f:
                index_info = json.load(f)
            return index_info
        except:
            return {"error": "Could not load index information"}
    
    def clear(self) -> None:
        """Remove all stored embeddings."""
        for file_path in [self.embeddings_file, self.metadata_file, self.index_file]:
            if file_path.exists():
                file_path.unlink()
        logger.info("Cleared all stored embeddings")
    
    def backup(self, backup_name: str = None) -> Path:
        """Create a backup of current embeddings.
        
        Args:
            backup_name: Optional name for backup. If None, uses timestamp.
            
        Returns:
            Path to backup directory
        """
        if backup_name is None:
            backup_name = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        backup_dir = self.storage_dir.parent / f"backups/embeddings_{backup_name}"
        backup_dir.mkdir(parents=True, exist_ok=True)
        
        if self.embeddings_file.exists():
            np.save(backup_dir / "embeddings.npy", np.load(self.embeddings_file))
        
        for file_path in [self.metadata_file, self.index_file]:
            if file_path.exists():
                with open(file_path, 'r') as src, open(backup_dir / file_path.name, 'w') as dst:
                    dst.write(src.read())
        
        logger.info(f"Created backup at: {backup_dir}")
        return backup_dir