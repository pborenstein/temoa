"""
Sentence-transformer embedding engine: loads the model on first use and embeds
queries and indexed text.
"""
import logging
import threading
from typing import List, Optional
import numpy as np
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

PAD_MULTIPLE = 64  # tokens; see _PadToMultiple
SIMILARITY_CHUNK = 4096  # rows per float32 block in similarities()


class _PadToMultiple:
    """Tokenizer wrapper that pads each batch to a multiple of PAD_MULTIPLE tokens.

    sentence-transformers pads a batch to its longest text, so indexing a vault
    produces hundreds of distinct tensor shapes. On MPS each new shape keeps
    driver memory that empty_cache() does not return: an arctic-embed-m index
    build grew past 18 GiB and failed. Rounding the padding leaves at most
    max_seq_length / PAD_MULTIPLE shapes; embeddings are unchanged (padding is
    masked).
    """

    def __init__(self, tokenizer, multiple: int = PAD_MULTIPLE):
        self._tokenizer = tokenizer
        self._multiple = multiple

    def __call__(self, *args, **kwargs):
        kwargs.setdefault("pad_to_multiple_of", self._multiple)
        return self._tokenizer(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._tokenizer, name)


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
            first = self._model[0] if hasattr(self._model, "__getitem__") else None
            if getattr(first, "tokenizer", None) is not None:
                first.tokenizer = _PadToMultiple(first.tokenizer)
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
        
        return self.model.encode(texts, show_progress_bar=show_progress,
                                 prompt=self.document_prompt or None)
    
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

        The index is stored as float16, which numpy multiplies slowly and
        would upcast whole for a float32 query. Work in float32 one chunk of
        rows at a time instead: a few MB of scratch, never a full copy.
        """
        if len(embeddings) == 0:
            return np.empty(0, dtype=np.float32)

        query = np.asarray(query_embedding, dtype=np.float32)
        q_norm = np.linalg.norm(query)
        scores = np.zeros(len(embeddings), dtype=np.float32)
        for start in range(0, len(embeddings), SIMILARITY_CHUNK):
            rows = np.asarray(embeddings[start:start + SIMILARITY_CHUNK], dtype=np.float32)
            dots = rows @ query
            denom = np.linalg.norm(rows, axis=1) * q_norm
            nonzero = denom > 0
            chunk = scores[start:start + len(rows)]
            chunk[nonzero] = dots[nonzero] / denom[nonzero]
        return scores