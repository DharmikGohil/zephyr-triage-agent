"""Scores the agent on issues it has never seen, and says why each miss happened."""

from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from domain.entities.evidence_entity import Evidence
from domain.entities.issue_entity import Issue, PastIssue
from domain.entities.triage_entity import AreaSuggestion
from domain.use_cases.triage.classify_issue_usecase import ClassifyIssueUseCase

GatherEvidence = Callable[[Issue], Awaitable[Evidence]]


@dataclass(frozen=True)
class Miss:
    number: int
    title: str
    expected: tuple[str, ...]
    suggested: tuple[str, ...]
    cause: str


@dataclass(frozen=True)
class EvaluationReport:
    issues: int
    top1: float
    top3: float
    majority_baseline: float
    docs_hit: float
    miss_causes: dict[str, int]
    misses: tuple[Miss, ...]


def _share(part: int, whole: int) -> float:
    return round(part / whole, 4) if whole else 0.0


class EvaluateTriageUseCase:
    def __init__(
        self, gather: GatherEvidence, classify: ClassifyIssueUseCase, known: list[PastIssue]
    ) -> None:
        self._gather = gather
        self._classify = classify
        self._known_areas = Counter(area for issue in known for area in issue.areas)

    async def execute(self, golden: list[PastIssue]) -> EvaluationReport:
        # What always answering the most common area would score. Any method has to beat it.
        most_common = self._known_areas.most_common(1)[0][0]
        top1 = top3 = baseline = docs_hit = 0
        misses: list[Miss] = []
        for past in golden:
            issue = Issue(title=past.title, number=past.number)
            evidence = await self._gather(issue)
            suggested = await self._classify.execute(issue, evidence)
            truth = set(past.areas)
            baseline += most_common in truth
            docs_hit += any(truth & set(d.areas) for d in evidence.docs)
            top3 += any(s.area in truth for s in suggested)
            if suggested and suggested[0].area in truth:
                top1 += 1
            else:
                misses.append(self._explain(past, evidence, suggested))
        count = len(golden)
        return EvaluationReport(
            issues=count,
            top1=_share(top1, count),
            top3=_share(top3, count),
            majority_baseline=_share(baseline, count),
            docs_hit=_share(docs_hit, count),
            miss_causes=dict(Counter(m.cause for m in misses).most_common()),
            misses=tuple(misses),
        )

    def _explain(
        self, past: PastIssue, evidence: Evidence, suggested: tuple[AreaSuggestion, ...]
    ) -> Miss:
        """Tool, data or agent? Checked in the order the information flows."""
        truth = set(past.areas)
        if evidence.unavailable:
            cause = "tool: a search failed"
        elif not any(self._known_areas[a] for a in truth):
            cause = "data: no past issue in this area"
        elif not any(truth & set(s.areas) for s in evidence.similar_issues):
            cause = "retrieval: no similar issue from this area was found"
        else:
            cause = "agent: the right area was in the evidence but ranked lower"
        names = tuple(s.area for s in suggested)
        return Miss(past.number, past.title, past.areas, names, cause)
