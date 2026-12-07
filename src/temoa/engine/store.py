"""
Embedding storage and persistence: the vector matrix, its metadata and index info on disk.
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

# Fields that belong to the note, the same in each of its chunks' entries.
# metadata.json stores them once per note (DEC-125)
NOTE_FIELDS = ("relative_path", "title", "tags", "created_date", "modified_date", "frontmatter")
METADATA_FORMAT = 2


def pack_metadata(metadata: List[Dict[str, Any]]) -> Dict[str, Any]:
    """metadata.json's contents: each note's fields once, then one
    [note number, chunk fields] pair per entry, in entry order."""
    notes: List[Dict[str, Any]] = []
    number: Dict[Any, int] = {}
    entries = []
    for meta in metadata:
        path = meta.get("relative_path")
        if path not in number:
            number[path] = len(notes)
            notes.append({k: meta[k] for k in NOTE_FIELDS if k in meta})
        entries.append([number[path], {k: v for k, v in meta.items() if k not in NOTE_FIELDS}])
    return {"format": METADATA_FORMAT, "notes": notes, "entries": entries}


def unpack_metadata(data: Any) -> List[Dict[str, Any]]:
    """One dict per entry from either metadata.json format.

    In the per-note format the entries of one note share its frontmatter,
    tags and title objects (callers must not modify what they get). The
    original format, a plain list of entry dicts, is returned as it is.
    """
    if isinstance(data, list):
        return data
    notes = data["notes"]
    return [{**notes[i], **rest} for i, rest in data["entries"]]


def read_metadata(path: Path) -> List[Dict[str, Any]]:
    """The entry list of a metadata.json file, in either format."""
    with open(path, "r") as f:
        return unpack_metadata(json.load(f))


class EmbeddingStore:
    """Handles storage and retrieval of embeddings with metadata."""
    
    def __init__(self, storage_dir: Path, vault_path: Optional[Path] = None):
        """Initialize embedding store.
        
        Args:
            storage_dir: Directory to store embeddings and metadata
            vault_path: Vault the index belongs to; each save records it in
                index.json for the vault-mismatch check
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
            # float16 halves the file and the memory it takes once loaded;
            # rankings on the judged searches are unchanged (Entry 140).
            with open(tmp_emb, "wb") as f:
                np.save(f, np.asarray(embeddings, dtype=np.float16))
            with open(tmp_meta, "w") as f:
                json.dump(pack_metadata(metadata), f, default=str, separators=(",", ":"))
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

            metadata = read_metadata(self.metadata_file)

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
    
