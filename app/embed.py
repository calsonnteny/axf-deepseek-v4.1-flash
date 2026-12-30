"""Embedding lokal pakai fastembed (ONNX) supaya ringan di CPU."""
import numpy as np
from fastembed import TextEmbedding

# Multilingual (~50 bahasa), 384 dimensi, ~220 MB, batas 128 token per teks.
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EMBEDDING_DIM = 384

_model: TextEmbedding | None = None


def _get_model() -> TextEmbedding:
    global _model
    if _model is None:
        _model = TextEmbedding(model_name=MODEL_NAME)
    return _model


def count_tokens(text: str) -> int:
    """Jumlah token menurut tokenizer model; 128 artinya teks lebih panjang dari batas potong."""
    return len(_get_model().model.tokenizer.encode(text).ids)


def embed_texts(texts: list[str]) -> np.ndarray:
    """Matriks (n, 384) float32 dengan panjang tiap vektor 1."""
    if not texts:
        return np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
    vectors = np.asarray(list(_get_model().embed(texts)), dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.maximum(norms, 1e-12)
