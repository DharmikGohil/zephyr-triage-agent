from tests.fakes import PROFILES, similar

from domain.entities.evidence_entity import Evidence
from domain.entities.issue_entity import PastIssue
from domain.services.area_ranker import AreaRanker
from domain.use_cases.evaluation.evaluate_triage_usecase import EvaluateTriageUseCase
from domain.use_cases.triage.classify_issue_usecase import ClassifyIssueUseCase


def past(number, title, *areas):
    return PastIssue(number, title, areas, (), "a1", "fix")


async def test_scores_and_the_cause_of_each_miss():
    known = [past(1, "a", "area: CAN"), past(2, "b", "area: CAN"), past(3, "c", "area: Shell")]
    golden = [
        past(10, "can: one", "area: CAN"),
        past(11, "can: two", "area: Shell"),
        past(12, "can: three", "area: Never Seen"),
        past(13, "tool down", "area: CAN"),
        past(14, "can: four", "area: SPI"),
    ]

    async def gather(issue):
        if issue.number == 13:
            return Evidence(unavailable=("similar issues",))
        extra = (similar(5, areas=("area: SPI",), score=0.1),) if issue.number == 14 else ()
        return Evidence((similar(), *extra))

    known.append(past(4, "d", "area: SPI"))
    classify = ClassifyIssueUseCase(AreaRanker(PROFILES), None)
    report = await EvaluateTriageUseCase(gather, classify, known).execute(golden)
    assert (report.top1, report.top3, report.majority_baseline) == (0.2, 0.4, 0.4)
    assert [m.cause.split(":")[0] for m in report.misses] == ["retrieval", "data", "tool", "agent"]
