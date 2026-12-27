"""BM25 keyword ranking: rare shared words count most, long texts are not favoured."""

import math
from collections import Counter, defaultdict

from domain.services.text import tokenize


class Bm25Index:
    def __init__(self, texts: list[str], k1: float = 1.2, b: float = 0.75) -> None:
        self._k1, self._b = k1, b
        counts = [Counter(tokenize(t)) for t in texts]
        self._lengths = [sum(c.values()) for c in counts]
        self._mean_length = sum(self._lengths) / max(1, len(texts))
        self._postings: defaultdict[str, list[tuple[int, int]]] = defaultdict(list)
        for position, words in enumerate(counts):
            for word, count in words.items():
                self._postings[word].append((position, count))
        self._total = len(texts)

    def search(self, query: str, limit: int) -> list[int]:
        scores: defaultdict[int, float] = defaultdict(float)
        for word in set(tokenize(query)):
            found = self._postings.get(word, [])
            rarity = math.log(1 + (self._total - len(found) + 0.5) / (len(found) + 0.5))
            for position, count in found:
                length = 1 - self._b + self._b * self._lengths[position] / self._mean_length
                scores[position] += rarity * count * (self._k1 + 1) / (count + self._k1 * length)
        return sorted(scores, key=lambda p: (-scores[p], p))[:limit]
