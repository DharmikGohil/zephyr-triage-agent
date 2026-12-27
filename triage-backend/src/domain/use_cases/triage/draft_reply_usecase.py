from domain.entities.evidence_entity import Evidence, SimilarIssue
from domain.entities.issue_entity import Issue
from domain.entities.triage_entity import AreaSuggestion, Draft
from domain.errors.triage_errors import LanguageModelError
from domain.interfaces.services.language_model import ILanguageModel
from domain.prompts.triage_prompts import DRAFT_SCHEMA, DRAFT_SYSTEM, draft_message
from domain.services.citation_guard import unsupported_claims
from domain.services.reply_template import write_reply


class DraftReplyUseCase:
    """Uses the model's draft only when every reference in it was returned by a tool."""

    def __init__(self, model: ILanguageModel | None) -> None:
        self._model = model

    async def execute(
        self,
        issue: Issue,
        evidence: Evidence,
        areas: tuple[AreaSuggestion, ...],
        duplicate: SimilarIssue | None,
    ) -> Draft:
        fallback = Draft(write_reply(areas, evidence, duplicate), "template")
        if self._model is None:
            return fallback
        area = areas[0].area if areas else None
        try:
            answer = await self._model.complete_json(
                DRAFT_SYSTEM, draft_message(issue, evidence, area, duplicate), DRAFT_SCHEMA
            )
        except LanguageModelError:
            return fallback
        reply = str(answer.get("reply", "")).strip()
        if not reply or unsupported_claims(reply, issue, evidence):
            return fallback
        return Draft(reply, self._model.name)
