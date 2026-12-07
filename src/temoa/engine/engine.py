"""
Core embedding engine for the Synthesis Project.
"""
import logging
import threading
from pathlib import Path
from typing import List, Dict, Optional
import numpy as np
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

logger = logging.getLogger(__name__)

ENCODE_SLICE = 1024  # texts per encode() call when indexing


def _empty_device_cache() -> None:
    import torch
    if torch.backends.mps.is_available():
        torch.mps.empty_cache()


class EmbeddingEngine:
    """Core engine for generating semantic embeddings of vault content."""
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2",
                 query_prompt: str = "", document_prompt: str = "",
                 max_tokens: Optional[int] = None):
        """Initialize with a sentence transformer model.

        Args:
            model_name: HuggingFace model name. Default is lightweight and fast.
            query_prompt: Prefix for search queries (embed_text)
            document_prompt: Prefix for indexed text (embed_texts)
            max_tokens: Cap on the model's sequence length; None keeps the model's own
        """
        self.model_name = model_name
        self.query_prompt = query_prompt
        self.document_prompt = document_prompt
        self.max_tokens = max_tokens
        self._model = None
        self._load_lock = threading.Lock()
        logger.info(f"EmbeddingEngine initialized with model: {model_name}")
    
    @property
    def model(self) -> SentenceTransformer:
        """Lazy load the model to avoid startup overhead."""
        if self._model is not None:
            return self._model
        with self._load_lock:
            if self._model is not None:
                return self._model
            logger.info(f"Loading sentence transformer model: {self.model_name}")
            try:
                # Try loading from cache first (fast)
                self._model = SentenceTransformer(self.model_name, local_files_only=True)
            except (OSError, ValueError):
                # Cache miss - download the model
                print(f"\nDownloading model '{self.model_name}' from HuggingFace Hub...")
                print("This is a one-time download, subsequent uses will be fast.\n")
                logger.info(f"Model not in cache, downloading: {self.model_name}")
                self._model = SentenceTransformer(self.model_name)
                print(f"\n✓ Model '{self.model_name}' downloaded and cached\n")
            if self.max_tokens and self._model.max_seq_length > self.max_tokens:
                self._model.max_seq_length = self.max_tokens
        return self._model
    
    def embed_text(self, text: str) -> np.ndarray:
        """Embedding for a search query, with the model's query prompt."""
        return self.model.encode([text], prompt=self.query_prompt or None)[0]
    
    def embed_texts(self, texts: List[str], show_progress: bool = True) -> np.ndarray:
        """Embeddings for indexed text, with the model's document prompt.
        
        Args:
            texts: List of text strings to embed
            show_progress: Show tqdm progress bar
            
        Returns:
            Array of embeddings with shape (len(texts), embedding_dim)
        """
        logger.info(f"Generating embeddings for {len(texts)} texts")
        
        if len(texts) <= ENCODE_SLICE:
            return self.model.encode(texts, show_progress_bar=show_progress,
                                     prompt=self.document_prompt or None)
        # A full vault in one encode() call ran MPS out of memory (cache
        # grows across batches); encode in slices and empty the cache between
        parts = []
        starts = range(0, len(texts), ENCODE_SLICE)
        for start in tqdm(starts, desc="Embedding", unit="slice", disable=not show_progress):
            parts.append(self.model.encode(texts[start:start + ENCODE_SLICE],
                                           prompt=self.document_prompt or None))
            _empty_device_cache()
        return np.concatenate(parts)
    
    def similarity(self, embedding1: np.ndarray, embedding2: np.ndarray) -> float:
        """Calculate cosine similarity between two embeddings."""
        return np.dot(embedding1, embedding2) / (
            np.linalg.norm(embedding1) * np.linalg.norm(embedding2)
        )
    
    def similarities(
        self,
        query_embedding: np.ndarray,
        embeddings: np.ndarray,
    ) -> np.ndarray:
        """Cosine similarity between query_embedding and every row of embeddings.

        One matrix-vector product; no copy of ``embeddings`` is made.
        """
        if len(embeddings) == 0:
            return np.empty(0, dtype=np.float32)

        dots = embeddings @ query_embedding
        denom = np.linalg.norm(embeddings, axis=1) * np.linalg.norm(query_embedding)

        scores = np.zeros(len(embeddings), dtype=np.float32)
        nonzero = denom > 0
        scores[nonzero] = dots[nonzero] / denom[nonzero]
        return scores