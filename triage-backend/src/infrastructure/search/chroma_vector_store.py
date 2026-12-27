from uuid import uuid4

import chromadb
from chromadb.config import Settings

from infrastructure.search.embedder import Embedder

BATCH = 2000


class ChromaVectorStore:
    """Nearest texts by cosine distance, in an in-memory Chroma collection."""

    def __init__(self, texts: list[str], embedder: Embedder) -> None:
        self._embedder = embedder
        client = chromadb.EphemeralClient(Settings(anonymized_telemetry=False))
        self._collection = client.create_collection(
            f"texts-{uuid4().hex}", metadata={"hnsw:space": "cosine"}, embedding_function=None
        )
        vectors = embedder.embed(texts)
        for start in range(0, len(texts), BATCH):
            end = min(start + BATCH, len(texts))
            self._collection.add(
                ids=[str(i) for i in range(start, end)], embeddings=vectors[start:end]
            )

    def search(self, query: str, limit: int) -> list[int]:
        vector = self._embedder.embed([query])
        if not vector.any():  # no known word in the query, so there is nothing to compare
            return []
        found = self._collection.query(query_embeddings=vector, n_results=limit, include=[])
        return [int(i) for i in found["ids"][0]]
