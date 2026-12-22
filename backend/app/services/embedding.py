"""Embedding service — deterministic mock embedding usable offline.

Live mode swaps in a real embedding model via the same interface
(docs/05 §8.2 Mock Mode: identical contract, deterministic local hashing
embedding so pgvector retrieval is still exercised without external APIs).
"""
import zlib
from abc import ABC, abstractmethod


class EmbeddingService(ABC):
    @abstractmethod
    def embed_text(self, text: str) -> list[float]: ...

    @abstractmethod
    def dimension(self) -> int: ...


class MockEmbeddingService(EmbeddingService):
    """Deterministic, dependency-free embedding.

    Hashes character 3-grams into a fixed-length normalized vector. Similar
    texts produce similar vectors so cosine similarity retrieval is meaningful
    for testing and offline demos.
    """

    def __init__(self, dim: int = 1536):
        self._dim = dim

    def dimension(self) -> int:
        return self._dim

    def embed_text(self, text: str) -> list[float]:
        text = text.lower().strip()
        vec = [0.0] * self._dim
        grams = [text[i:i+3] for i in range(max(len(text) - 2, 1))] or [text]
        for g in grams:
            # Deterministic across processes (built-in hash() is salted per
            # process, which would make import-time and query-time vectors
            # incomparable). crc32 is stable, so cosine retrieval works offline.
            idx = zlib.crc32(g.encode("utf-8")) % self._dim
            vec[idx] += 1.0
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [v / norm for v in vec]
