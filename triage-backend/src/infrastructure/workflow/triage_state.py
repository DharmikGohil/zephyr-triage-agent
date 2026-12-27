from typing import TypedDict

from domain.entities.evidence_entity import (
    DocPassage,
    Evidence,
    HardwareMatch,
    SimilarIssue,
)
from domain.entities.issue_entity import Issue
from domain.entities.triage_entity import (
    AreaSuggestion,
    Draft,
    ReviewAction,
    ReviewDecision,
    TriageStatus,
)

# The only types a saved run may contain. Anything else in the checkpoint file is not loaded.
STATE_TYPES = (
    AreaSuggestion, DocPassage, Draft, Evidence, HardwareMatch, Issue,
    ReviewAction, ReviewDecision, SimilarIssue, TriageStatus,
)  # fmt: skip


class TriageState(TypedDict, total=False):
    """What the graph saves after every step."""

    issue: Issue
    evidence: Evidence
    areas: tuple[AreaSuggestion, ...]
    platforms: tuple[str, ...]
    duplicate: SimilarIssue | None
    draft: Draft
    status: TriageStatus
    decision: ReviewDecision
