from abc import ABC, abstractmethod

import numpy as np
from numpy.typing import NDArray
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from domain.services.text import tokenize

Vectors = NDArray[np.float32]


class Embedder(ABC):
    @abstractmethod
    def embed(self, texts: list[str]) -> Vectors:
        """One unit-length row per text."""


class LsaEmbedder(Embedder):
    """Latent semantic analysis: vectors learned from the corpus itself.

    Runs offline and gives the same result every time, which CI needs. A neural embedding model
    can replace it by implementing `Embedder`.
    """

    def __init__(self, corpus: list[str], dimensions: int = 256) -> None:
        self._words = TfidfVectorizer(
            tokenizer=tokenize, token_pattern=None, lowercase=False, sublinear_tf=True
        )
        weighted = self._words.fit_transform(corpus)
        size = min(dimensions, min(weighted.shape) - 1)
        self._svd = TruncatedSVD(n_components=size, random_state=0).fit(weighted)

    def embed(self, texts: list[str]) -> Vectors:
        reduced = self._svd.transform(self._words.transform(texts))
        vectors: Vectors = normalize(reduced).astype(np.float32)
        return vectors
