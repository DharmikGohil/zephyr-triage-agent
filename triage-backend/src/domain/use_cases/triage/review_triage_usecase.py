from domain.entities.triage_entity import ReviewAction, ReviewDecision
from domain.errors.triage_errors import InvalidReviewError
from domain.interfaces.dtos.triage_dto import TriageDTO
from domain.interfaces.services.triage_workflow import ITriageWorkflow


class ReviewTriageUseCase:
    """Records a person's decision. Approving saves the reply; nothing is posted to GitHub."""

    def __init__(self, workflow: ITriageWorkflow) -> None:
        self._workflow = workflow

    async def execute(self, triage_id: str, decision: ReviewDecision) -> TriageDTO:
        if not decision.reviewer.strip():
            raise InvalidReviewError("A review needs the reviewer's name.")
        if decision.action is ReviewAction.EDIT and not (decision.edited_body or "").strip():
            raise InvalidReviewError("An edit needs the new reply text.")
        return await self._workflow.review(triage_id, decision)
