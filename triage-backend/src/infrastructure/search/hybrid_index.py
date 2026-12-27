"""Keyword and vector search over the same texts, merged by rank."""

from collections import defaultdict
from enum import StrEnum

from infrastructure.search.bm25 import Bm25Index
from infrastructure.search.chroma_vector_store import ChromaVectorStore
from infrastructure.search.embedder import LsaEmbedder

RANK_OFFSET = 60  # the usual constant for reciprocal rank fusion
POOL = 50


class SearchMode(StrEnum):
    KEYWORD = "keyword"
    VECTOR = "vector"
    HYBRID = "hybrid"


class HybridIndex:
    def __init__(self, texts: list[str], mode: SearchMode = SearchMode.HYBRID) -> None:
        self._keyword = Bm25Index(texts) if mode is not SearchMode.VECTOR else None
        self._vector = (
            ChromaVectorStore(texts, LsaEmbedder(texts)) if mode is not SearchMode.KEYWORD else None
        )

    def search(self, query: str, limit: int) -> list[int]:
        scores: defaultdict[int, float] = defaultdict(float)
        for index in (self._keyword, self._vector):
            if index is not None:
                for rank, position in enumerate(index.search(query, max(limit, POOL))):
                    scores[position] += 1 / (RANK_OFFSET + rank)
        return sorted(scores, key=lambda p: (-scores[p], p))[:limit]
