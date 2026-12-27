"""Ranks the areas an issue may belong to, from evidence only.

Three signals are added up:
- votes: areas of similar past issues, weighted by how similar they are
- words: words shared with the area's name and paths in Zephyr's MAINTAINERS file
- driver: a driver file named in the issue, whose area the ontology states as a fact
"""

import math
from collections import Counter, defaultdict
from dataclasses import dataclass

from domain.entities.evidence_entity import Evidence
from domain.entities.issue_entity import AreaProfile, Issue
from domain.entities.triage_entity import AreaSuggestion
from domain.services.text import tokenize

GENERIC_PATH_WORDS = frozenset(
    [
        "driver",
        "drivers",
        "include",
        "subsys",
        "sample",
        "samples",
        "test",
        "tests",
        "doc",
        "docs",
        "dts",
        "binding",
        "bindings",
        "lib",
        "rst",
        "common",
        "zephyr",
        "area",
        "service",
        "hardware",
        "peripheral",
    ]
)


@dataclass(frozen=True)
class RankingWeights:
    """Chosen on the dev split by scripts/tune.py, never on the test split."""

    votes: float = 1.0
    words: float = 0.5
    driver: float = 0.5
    neighbours: int = 20


class AreaRanker:
    def __init__(self, profiles: list[AreaProfile], weights: RankingWeights | None = None) -> None:
        self._weights = weights or RankingWeights()
        self._words = {p.label: self._profile_words(p) for p in profiles}
        seen = Counter(word for words in self._words.values() for word in words)
        self._rarity = {w: math.log(1 + len(profiles) / n) for w, n in seen.items()}

    @staticmethod
    def _profile_words(profile: AreaProfile) -> dict[str, float]:
        """Words of an area with their strength: its own name counts more than its paths."""
        name = profile.label.removeprefix("area: ")
        words: dict[str, float] = {}
        for text, strength in [(name, 1.0), *((p, 0.4) for p in (*profile.names, *profile.paths))]:
            for token in tokenize(text):
                if token not in GENERIC_PATH_WORDS:
                    words[token] = max(words.get(token, 0.0), strength)
        return words

    def rank(self, issue: Issue, evidence: Evidence, limit: int = 5) -> list[AreaSuggestion]:
        scores: defaultdict[str, float] = defaultdict(float)
        reasons: defaultdict[str, list[str]] = defaultdict(list)
        self._add_votes(evidence, scores, reasons)
        self._add_words(issue, scores, reasons)
        self._add_drivers(evidence, scores, reasons)

        total = sum(scores.values())
        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:limit]
        return [
            AreaSuggestion(area, round(score / total, 3), tuple(reasons[area]))
            for area, score in ranked
        ]

    def _add_votes(
        self, evidence: Evidence, scores: dict[str, float], reasons: dict[str, list[str]]
    ) -> None:
        nearest = evidence.similar_issues[: self._weights.neighbours]
        total = sum(s.score for s in nearest)
        if not total:
            return
        voters: defaultdict[str, list[int]] = defaultdict(list)
        for similar in nearest:
            for position, area in enumerate(similar.areas):
                # An issue's first area is the one most of its fix touched.
                scores[area] += self._weights.votes * similar.score / total / (1 + position)
                voters[area].append(similar.number)
        for area, numbers in voters.items():
            listed = ", ".join(f"#{n}" for n in numbers[:3])
            reasons[area].append(f"{len(numbers)} similar fixed issue(s): {listed}")

    def _add_words(
        self, issue: Issue, scores: dict[str, float], reasons: dict[str, list[str]]
    ) -> None:
        tokens = tokenize(issue.title)
        if not tokens:
            return
        # The first words usually name the subsystem ("Bluetooth: Mesh: ..."), so they count more.
        weight = {t: 1.5 if i < 4 else 1.0 for i, t in reversed(list(enumerate(tokens)))}
        possible = sum(w * self._rarity.get(t, 0.0) for t, w in weight.items())
        if not possible:
            return
        for area, words in self._words.items():
            hits = [t for t in weight if t in words]
            if hits:
                score = sum(weight[t] * words[t] * self._rarity[t] for t in hits)
                scores[area] += self._weights.words * score / possible
                reasons[area].append(f"title mentions: {', '.join(hits[:4])}")

    def _add_drivers(
        self, evidence: Evidence, scores: dict[str, float], reasons: dict[str, list[str]]
    ) -> None:
        for match in evidence.hardware:
            for label in match.labels:
                if match.kind == "Driver" and label.startswith("area: "):
                    scores[label] += self._weights.driver
                    reasons[label].append(f"names the driver {match.name}")
