import asyncio

import aiosqlite
import pytest
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from tests.fakes import PROFILES, FakeTools

from domain.entities.issue_entity import Issue
from domain.entities.triage_entity import ReviewAction, ReviewDecision, TriageStatus
from domain.errors.triage_errors import InvalidReviewError, TriageNotFoundError
from domain.services.area_ranker import AreaRanker
from domain.use_cases.triage.classify_issue_usecase import ClassifyIssueUseCase
from domain.use_cases.triage.draft_reply_usecase import DraftReplyUseCase
from domain.use_cases.triage.gather_evidence_usecase import GatherEvidenceUseCase
from infrastructure.workflow.langgraph_triage_workflow import (
    LangGraphTriageWorkflow,
    state_serializer,
)

ISSUE = Issue("can: spi: wrong timing")
APPROVE = ReviewDecision(ReviewAction.APPROVE, "Asha")


def workflow(connection, tools=None, keep_last=None):
    return LangGraphTriageWorkflow(
        GatherEvidenceUseCase(tools or FakeTools()),
        ClassifyIssueUseCase(AreaRanker(PROFILES), None),
        DraftReplyUseCase(None),
        AsyncSqliteSaver(connection, serde=state_serializer()),
        keep_last,
    )


@pytest.fixture
async def db(tmp_path):
    async with aiosqlite.connect(tmp_path / "t.sqlite") as connection:
        yield connection


async def test_stops_for_a_person_then_finishes(db):
    flow = workflow(db)
    started = await flow.start(ISSUE)
    assert started.status is TriageStatus.AWAITING_REVIEW
    assert started.areas[0].area == "area: CAN"
    assert started.platforms == ("platform: nRF",)
    done = await flow.review(started.id, APPROVE)
    assert (done.status, done.draft, done.decision) == (
        TriageStatus.APPROVED,
        started.draft,
        APPROVE,
    )


async def test_a_waiting_run_survives_a_restart(tmp_path):
    path = tmp_path / "t.sqlite"
    async with aiosqlite.connect(path) as first:
        started = await workflow(first).start(ISSUE)
    async with aiosqlite.connect(path) as second:
        restored = workflow(second)
        assert await restored.get(started.id) == started
        assert (await restored.review(started.id, APPROVE)).status is TriageStatus.APPROVED


async def test_an_edit_replaces_the_reply_and_the_area(db):
    flow = workflow(db)
    started = await flow.start(ISSUE)
    edit = ReviewDecision(ReviewAction.EDIT, "Asha", "My words", "area: SPI")
    done = await flow.review(started.id, edit)
    assert (done.draft.body, done.draft.written_by) == ("My words", "Asha")
    assert (done.areas[0].area, done.areas[0].confidence) == ("area: SPI", 1.0)


async def test_two_reviews_at_once_count_only_one(db):
    flow = workflow(db)
    started = await flow.start(ISSUE)
    reject = ReviewDecision(ReviewAction.REJECT, "Ben")
    results = await asyncio.gather(
        flow.review(started.id, APPROVE), flow.review(started.id, reject), return_exceptions=True
    )
    assert sum(isinstance(r, InvalidReviewError) for r in results) == 1


async def test_with_every_tool_down_the_reviewer_is_told(db):
    flow = workflow(db, FakeTools(broken=("issues", "docs", "hardware")))
    triage = await flow.start(ISSUE)
    assert triage.evidence.unavailable == ("documentation", "hardware", "similar issues")
    assert triage.status is TriageStatus.AWAITING_REVIEW


async def test_an_unknown_run_is_not_found(db):
    with pytest.raises(TriageNotFoundError):
        await workflow(db).get("nope")


async def test_only_the_newest_runs_are_kept_when_asked(db):
    flow = workflow(db, keep_last=1)
    first, second = await flow.start(ISSUE), await flow.start(ISSUE)
    assert await flow.get(second.id) == second
    with pytest.raises(TriageNotFoundError):
        await flow.get(first.id)
