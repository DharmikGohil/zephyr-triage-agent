import math
from collections import Counter

from domain.entities.evidence_entity import DocPassage, SimilarIssue
from domain.entities.issue_entity import DocPage, PastIssue
from domain.interfaces.services.knowledge_services import IDocSearch, IIssueSearch
from domain.services.text import tokenize
from infrastructure.search.chunker import Chunk, split_page
from infrastructure.search.hybrid_index import HybridIndex, SearchMode


class WordOverlap:
    """Similarity from 0 to 1: the share of (rare) words two texts have in common."""

    def __init__(self, texts: list[str]) -> None:
        self._total = len(texts)
        self._seen = Counter(word for t in texts for word in set(tokenize(t)))

    def _rarity(self, word: str) -> float:
        return math.log(1 + self._total / (1 + self._seen[word]))

    def score(self, first: str, second: str) -> float:
        a, b = set(tokenize(first)), set(tokenize(second))
        together = sum(self._rarity(w) for w in a | b)
        return round(sum(self._rarity(w) for w in a & b) / together, 4) if together else 0.0


class IssueSearch(IIssueSearch):
    def __init__(self, issues: list[PastIssue], mode: SearchMode = SearchMode.HYBRID) -> None:
        self._issues = issues
        texts = [f"{i.title}\n{i.fix_subject}" for i in issues]
        self._index = HybridIndex(texts, mode)
        self._overlap = WordOverlap([i.title for i in issues])

    def search(self, query: str, limit: int) -> list[SimilarIssue]:
        found = [self._issues[p] for p in self._index.search(query, limit)]
        return [
            SimilarIssue(
                number=i.number,
                title=i.title,
                url=i.url,
                areas=i.areas,
                fix_commit=i.fix_commit,
                fix_subject=i.fix_subject,
                score=self._overlap.score(query, i.title),
            )
            for i in found
        ]


class DocSearch(IDocSearch):
    def __init__(
        self,
        pages: list[DocPage],
        mode: SearchMode = SearchMode.HYBRID,
        max_words: int = 200,
        overlap: int = 40,
    ) -> None:
        self._chunks: list[tuple[DocPage, Chunk]] = [
            (page, chunk)
            for page in pages
            for chunk in split_page(page.title, page.text, max_words, overlap)
        ]
        # The page title and heading go in front, or a chunk loses what it is about.
        texts = [f"{page.title}\n{chunk.heading}\n{chunk.text}" for page, chunk in self._chunks]
        self._index = HybridIndex(texts, mode)
        self._overlap = WordOverlap(texts)
        self._texts = texts

    @property
    def chunk_count(self) -> int:
        return len(self._chunks)

    def search(self, query: str, limit: int) -> list[DocPassage]:
        passages = []
        for position in self._index.search(query, limit):
            page, chunk = self._chunks[position]
            title = page.title if chunk.heading == page.title else f"{page.title}: {chunk.heading}"
            score = self._overlap.score(query, self._texts[position])
            passages.append(DocPassage(title, page.url, chunk.text, page.areas, score))
        return passages
