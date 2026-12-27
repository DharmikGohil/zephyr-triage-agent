from domain.entities.evidence_entity import Evidence
from domain.entities.issue_entity import Issue
from domain.entities.triage_entity import AreaSuggestion
from domain.errors.triage_errors import LanguageModelError
from domain.interfaces.services.language_model import ILanguageModel
from domain.prompts.triage_prompts import CLASSIFY_SYSTEM, classify_message, classify_schema
from domain.services.area_ranker import AreaRanker

CANDIDATES = 10
SUGGESTIONS = 3


class ClassifyIssueUseCase:
    """Ranks areas from evidence, then lets the model, if there is one, reorder the shortlist.

    The model can only choose from the shortlist, so it can never invent a label.
    """

    def __init__(self, ranker: AreaRanker, model: ILanguageModel | None) -> None:
        self._ranker = ranker
        self._model = model

    async def execute(self, issue: Issue, evidence: Evidence) -> tuple[AreaSuggestion, ...]:
        ranked = self._ranker.rank(issue, evidence, limit=CANDIDATES)
        if self._model is None or len(ranked) < 2:
            return tuple(ranked[:SUGGESTIONS])
        by_area = {s.area: s for s in ranked}
        try:
            answer = await self._model.complete_json(
                CLASSIFY_SYSTEM,
                classify_message(issue, evidence, ranked),
                classify_schema(list(by_area)),
            )
        except LanguageModelError:
            return tuple(ranked[:SUGGESTIONS])
        areas = answer.get("areas")
        chosen = [a for a in areas if a in by_area] if isinstance(areas, list) else []
        order = list(dict.fromkeys([*chosen, *by_area]))
        return tuple(by_area[a] for a in order[:SUGGESTIONS])


def suggest_platforms(evidence: Evidence) -> tuple[str, ...]:
    """Platform labels follow from the ontology: board, then vendor, then label. No model."""
    labels = [x for h in evidence.hardware for x in h.labels if x.startswith("platform: ")]
    return tuple(dict.fromkeys(labels))
