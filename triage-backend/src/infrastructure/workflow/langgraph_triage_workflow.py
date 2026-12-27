"""The agent's steps as a LangGraph graph. Each node calls one use case and holds no rules itself.

gather -> classify -> check_duplicate -> draft -> review (waits for a person) -> END
"""

import asyncio
import time
from collections import deque
from collections.abc import AsyncIterator, Callable
from dataclasses import asdict, replace
from typing import Any
from uuid import uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt
from pydantic import TypeAdapter

from domain.entities.issue_entity import Issue
from domain.entities.triage_entity import (
    AreaSuggestion,
    Draft,
    ReviewAction,
    ReviewDecision,
    TriageStatus,
)
from domain.errors.triage_errors import InvalidReviewError, TriageNotFoundError
from domain.interfaces.dtos.triage_dto import StepFinished, TriageDTO
from domain.interfaces.services.triage_workflow import ITriageWorkflow
from domain.services.duplicate_policy import find_duplicate
from domain.use_cases.triage.classify_issue_usecase import (
    ClassifyIssueUseCase,
    suggest_platforms,
)
from domain.use_cases.triage.draft_reply_usecase import DraftReplyUseCase
from domain.use_cases.triage.gather_evidence_usecase import GatherEvidenceUseCase
from infrastructure.workflow.triage_state import STATE_TYPES, TriageState

TRIAGE = TypeAdapter(TriageDTO)


def _gathered(change: TriageState) -> str:
    evidence = change["evidence"]
    if evidence.unavailable:
        return f"could not search: {', '.join(evidence.unavailable)}"
    named = ", ".join(h.name for h in evidence.hardware) or "no hardware named"
    return f"{len(evidence.similar_issues)} bugs, {len(evidence.docs)} doc passages, {named}"


def _classified(change: TriageState) -> str:
    areas = change["areas"]
    if not areas:
        return "no area found"
    return f"{areas[0].area.removeprefix('area: ')}, {areas[0].confidence:.0%} of the evidence"


def _compared(change: TriageState) -> str:
    duplicate = change["duplicate"]
    return f"looks like #{duplicate.number}" if duplicate else "looks new"


def _drafted(change: TriageState) -> str:
    return f"{len(change['draft'].body.split())} words, by {change['draft'].written_by}"


STEP_DETAILS: dict[str, Callable[[TriageState], str]] = {
    "gather": _gathered,
    "classify": _classified,
    "check_duplicate": _compared,
    "draft": _drafted,
}


def state_serializer() -> JsonPlusSerializer:
    return JsonPlusSerializer(
        allowed_msgpack_modules=[(t.__module__, t.__name__) for t in STATE_TYPES]
    )


class LangGraphTriageWorkflow(ITriageWorkflow):
    def __init__(
        self,
        gather: GatherEvidenceUseCase,
        classify: ClassifyIssueUseCase,
        draft: DraftReplyUseCase,
        checkpointer: BaseCheckpointSaver[Any],
        keep_last: int | None = None,
    ) -> None:
        self._gather = gather
        self._classify = classify
        self._draft = draft
        self._graph = self._build(checkpointer)
        self._review_lock = asyncio.Lock()
        self._checkpointer = checkpointer
        self._keep_last = keep_last
        self._started: deque[str] = deque()

    def _build(
        self, checkpointer: BaseCheckpointSaver[Any]
    ) -> CompiledStateGraph[TriageState, None, TriageState, TriageState]:
        graph = StateGraph(TriageState)
        graph.add_node("gather", self._gather_node)
        graph.add_node("classify", self._classify_node)
        graph.add_node("check_duplicate", self._duplicate_node)
        graph.add_node("draft", self._draft_node)
        graph.add_node("review", self._review_node)
        graph.add_edge(START, "gather")
        graph.add_edge("gather", "classify")
        graph.add_edge("classify", "check_duplicate")
        graph.add_edge("check_duplicate", "draft")
        graph.add_edge("draft", "review")
        graph.add_edge("review", END)
        return graph.compile(checkpointer=checkpointer)

    def diagram(self) -> str:
        return self._graph.get_graph().draw_mermaid()

    async def _gather_node(self, state: TriageState) -> TriageState:
        return {"evidence": await self._gather.execute(state["issue"])}

    async def _classify_node(self, state: TriageState) -> TriageState:
        areas = await self._classify.execute(state["issue"], state["evidence"])
        return {"areas": areas, "platforms": suggest_platforms(state["evidence"])}

    async def _duplicate_node(self, state: TriageState) -> TriageState:
        own_number = state["issue"].number
        others = tuple(s for s in state["evidence"].similar_issues if s.number != own_number)
        return {"duplicate": find_duplicate(others)}

    async def _draft_node(self, state: TriageState) -> TriageState:
        draft = await self._draft.execute(
            state["issue"], state["evidence"], state["areas"], state["duplicate"]
        )
        return {"draft": draft, "status": TriageStatus.AWAITING_REVIEW}

    async def _review_node(self, state: TriageState) -> TriageState:
        # interrupt() saves the run and stops. On resume this node starts again from its first
        # line, so nothing with a side effect may stand above it.
        decision: ReviewDecision = interrupt("A person must approve, edit or reject this reply.")
        if decision.action is ReviewAction.REJECT:
            return {"decision": decision, "status": TriageStatus.REJECTED}
        update: TriageState = {"decision": decision, "status": TriageStatus.APPROVED}
        if decision.action is ReviewAction.EDIT and decision.edited_body:
            update["draft"] = Draft(decision.edited_body, decision.reviewer)
        if decision.corrected_area:
            chosen = AreaSuggestion(
                decision.corrected_area, 1.0, (f"chosen by {decision.reviewer}",)
            )
            rest = tuple(a for a in state["areas"] if a.area != decision.corrected_area)
            update["areas"] = (chosen, *(replace(a, confidence=0.0) for a in rest))
        return update

    async def start(self, issue: Issue) -> TriageDTO:
        async for event in self.follow(issue):
            if isinstance(event, TriageDTO):
                return event
        raise RuntimeError("The run ended without a result.")

    async def follow(self, issue: Issue) -> AsyncIterator[StepFinished | TriageDTO]:
        triage_id = uuid4().hex
        began = time.perf_counter()
        stream = self._graph.astream(
            {"issue": issue}, self._config(triage_id), stream_mode="updates"
        )
        async for update in stream:
            for step, change in update.items():
                if step in STEP_DETAILS:  # LangGraph also reports the interrupt here
                    now = time.perf_counter()
                    yield StepFinished(
                        step, round((now - began) * 1000), STEP_DETAILS[step](change)
                    )
                    began = now
        triage = await self.get(triage_id)
        await self._forget_old_runs(triage_id)
        yield triage

    async def _forget_old_runs(self, newest: str) -> None:
        """With `keep_last` set, deletes the oldest runs started since this process began."""
        if self._keep_last is None:
            return
        self._started.append(newest)
        while len(self._started) > self._keep_last:
            await self._checkpointer.adelete_thread(self._started.popleft())

    async def get(self, triage_id: str) -> TriageDTO:
        snapshot = await self._graph.aget_state(self._config(triage_id))
        state = snapshot.values
        if "status" not in state:
            raise TriageNotFoundError(triage_id)
        duplicate = state.get("duplicate")
        triage = TriageDTO(
            id=triage_id,
            status=state["status"],
            issue=state["issue"],
            areas=tuple(state["areas"]),
            platforms=tuple(state["platforms"]),
            duplicate_of=duplicate.number if duplicate else None,
            evidence=state["evidence"],
            draft=state["draft"],
            decision=state.get("decision"),
        )
        # A saved run comes back with lists where the entities have tuples.
        return TRIAGE.validate_python(asdict(triage))

    async def review(self, triage_id: str, decision: ReviewDecision) -> TriageDTO:
        # One at a time, so two reviewers cannot both decide the same run.
        async with self._review_lock:
            triage = await self.get(triage_id)
            if triage.status is not TriageStatus.AWAITING_REVIEW:
                raise InvalidReviewError("This triage was already reviewed.")
            await self._graph.ainvoke(Command(resume=decision), self._config(triage_id))
            return await self.get(triage_id)

    @staticmethod
    def _config(triage_id: str) -> RunnableConfig:
        return {"configurable": {"thread_id": triage_id}}
