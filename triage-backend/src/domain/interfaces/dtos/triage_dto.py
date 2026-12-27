from dataclasses import dataclass

from domain.entities.evidence_entity import Evidence
from domain.entities.issue_entity import Issue
from domain.entities.triage_entity import AreaSuggestion, Draft, ReviewDecision, TriageStatus


@dataclass(frozen=True)
class TriageDTO:
    """One triage run, as shown to a reviewer."""

    id: str
    status: TriageStatus
    issue: Issue
    areas: tuple[AreaSuggestion, ...]
    platforms: tuple[str, ...]
    duplicate_of: int | None
    evidence: Evidence
    draft: Draft
    decision: ReviewDecision | None = None
