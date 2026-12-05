"""
Embedding storage and persistence for the Synthesis Project.
"""
import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import numpy as np
from datetime import datetime

logger = logging.getLogger(__name__)


class EmbeddingStore:
    """Handles storage and retrieval of embeddings with metadata."""
    
    def __init__(self, storage_dir: Path, vault_path: Optional[Path] = None):
        """Initialize embedding store.
        
        Args:
            storage_dir: Directory to store embeddings and metadata
            vault_path: Vault the index belongs to; each save records it in
                index.json for the vault-mismatch check and /vaults
        """
        self.storage_dir = Path(storage_dir)
        self.vault_path = Path(vault_path).expanduser().resolve() if vault_path else None
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        
        self.embeddings_file = self.storage_dir / "embeddings.npy"
        self.metadata_file = self.storage_dir / "metadata.json"
        self.index_file = self.storage_dir / "index.json"
        
        # (stamp, (embeddings, metadata, index_info)) of the last index that
        # loaded; None until one has, and after a save or a clear
        self._index: Optional[tuple] = None
        # Guards _index: a server thread checks, loads and replaces it while
        # another saves. The arrays are replaced, never changed in place, so a
        # search keeps the snapshot it got after the lock is released.
        self._lock = threading.Lock()
        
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
        if self.vault_path is not None:
            index_data["vault_path"] = str(self.vault_path)
            index_data["vault_name"] = self.vault_path.name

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

        # The next load reads the new files instead of serving the old index
        with self._lock:
            self._index = None

        logger.info(f"Saved {len(embeddings)} embeddings to {self.storage_dir}")
    
    def load_embeddings(self) -> Tuple[Optional[np.ndarray], Optional[List[Dict]], Optional[Dict]]:
        """Load embeddings and metadata from disk.

        The index stays in memory until its files change on disk, so a
        long-lived process reads it once per reindex instead of once per
        search. The same objects come back each time: callers must not modify
        them.
        
        Returns:
            Tuple of (embeddings_array, metadata_list, index_info)
            Returns (None, None, None) if no saved data exists
        """
        with self._lock:
            return self._load_locked()

    def _load_locked(self) -> Tuple[Optional[np.ndarray], Optional[List[Dict]], Optional[Dict]]:
        stamp = self._stamp()
        if stamp is None:
            logger.info("No saved embeddings found")
            self._index = None
            return None, None, None
        
        if self._index is not None and stamp == self._index[0]:
            return self._index[1]

        read = self._read_index()
        if read is None and self._index is None:
            # Nothing to fall back on and a reindex may be mid-write
            time.sleep(0.05)
            read = self._read_index()

        if read is None:
            # A reindex caught mid-write, or a damaged index: keep serving the
            # last one that loaded
            return self._index[1] if self._index is not None else (None, None, None)

        self._index = read
        return read[1]

    def _stamp(self) -> Optional[tuple]:
        """(mtime_ns, size) of each index file, or None if embeddings or metadata is missing."""
        def file_stamp(path: Path) -> Optional[tuple]:
            try:
                s = path.stat()
            except FileNotFoundError:
                return None
            return (s.st_mtime_ns, s.st_size)

        emb, meta, idx = (file_stamp(p) for p in
                          (self.embeddings_file, self.metadata_file, self.index_file))
        return None if emb is None or meta is None else (emb, meta, idx)

    def _read_index(self) -> Optional[tuple]:
        """Read the three index files.

        Returns (stamp, (embeddings, metadata, index_info)), or None if the
        files are missing, disagree, or change while being read.
        """
        stamp = self._stamp()
        if stamp is None:
            return None
        try:
            embeddings = np.load(self.embeddings_file)

            with open(self.metadata_file, 'r') as f:
                metadata = json.load(f)

            if len(embeddings) != len(metadata):
                raise ValueError(
                    f"Embeddings ({len(embeddings)}) and metadata ({len(metadata)}) length mismatch"
                )

            index_info = None
            if self.index_file.exists():
                with open(self.index_file, 'r') as f:
                    index_info = json.load(f)
        except Exception as e:
            logger.error(f"Failed to load embeddings: {e}")
            return None

        if self._stamp() != stamp:
            logger.warning("Embedding index files changed during load")
            return None

        logger.info(f"Loaded {len(embeddings)} embeddings from {self.storage_dir}")
        return stamp, (embeddings, metadata, index_info)
    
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
        with self._lock:
            self._index = None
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