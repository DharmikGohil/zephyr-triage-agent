"""Decides when a past issue is close enough to be shown as a possible duplicate."""

from domain.entities.evidence_entity import SimilarIssue

# Word overlap from 0 to 1. High on purpose: calling a new bug a duplicate costs its reporter
# more than a reviewer spends reading one more issue.
DUPLICATE_THRESHOLD = 0.6


def find_duplicate(similar: tuple[SimilarIssue, ...]) -> SimilarIssue | None:
    closest = max(similar, key=lambda s: s.score, default=None)
    return closest if closest and closest.score >= DUPLICATE_THRESHOLD else None
