from abc import ABC, abstractmethod

from domain.entities.issue_entity import Issue
from domain.entities.triage_entity import ReviewDecision
from domain.interfaces.dtos.triage_dto import TriageDTO


class ITriageWorkflow(ABC):
    @abstractmethod
    async def start(self, issue: Issue) -> TriageDTO:
        """Run up to the human review and stop there."""

    @abstractmethod
    async def get(self, triage_id: str) -> TriageDTO: ...

    @abstractmethod
    async def review(self, triage_id: str, decision: ReviewDecision) -> TriageDTO:
        """Resume with a person's decision. Raises InvalidReviewError on a second review."""
