import hmac
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import TypeAdapter

from domain.entities.issue_entity import Issue
from domain.entities.triage_entity import ReviewDecision
from domain.interfaces.dtos.triage_dto import StepFinished, TriageDTO
from domain.interfaces.services.tool_gateway import IToolGateway
from domain.interfaces.services.triage_workflow import ITriageWorkflow
from domain.use_cases.triage.review_triage_usecase import ReviewTriageUseCase
from presentation.api.rate_limiter import RateLimiter
from presentation.api.schemas import ReviewRequest, StartTriageRequest

Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]
LINE: TypeAdapter[dict[str, StepFinished | TriageDTO]] = TypeAdapter(
    dict[str, StepFinished | TriageDTO]
)


def create_triage_router(
    workflow: ITriageWorkflow,
    tools: IToolGateway,
    api_token: str,
    demo_limit: RateLimiter | None = None,
) -> APIRouter:
    def require_token(credentials: Credentials) -> None:
        given = credentials.credentials if credentials else ""
        if api_token and not hmac.compare_digest(given.encode(), api_token.encode()):
            raise HTTPException(401, "A valid bearer token is required.")

    router = APIRouter(prefix="/triages", dependencies=[Depends(require_token)])
    review_use_case = ReviewTriageUseCase(workflow)

    async def issue_of(request: StartTriageRequest) -> Issue:
        if demo_limit is not None:
            if request.issue_number is not None:
                raise HTTPException(422, "The demo does not read live issues. Paste the title.")
            if not demo_limit.allow():
                raise HTTPException(429, "The demo is busy. Please try again in a minute.")
        if request.issue_number is not None:
            return await tools.get_issue(request.issue_number)
        return Issue(title=request.title or "", body=request.body)

    @router.post("", status_code=201)
    async def start_triage(request: StartTriageRequest) -> TriageDTO:
        return await workflow.start(await issue_of(request))

    @router.post("/live")
    async def follow_triage(request: StartTriageRequest) -> StreamingResponse:
        """One JSON object per line: each step as it ends, then the whole run."""
        issue = await issue_of(request)

        async def lines() -> AsyncIterator[bytes]:
            async for event in workflow.follow(issue):
                kind = "step" if isinstance(event, StepFinished) else "triage"
                yield LINE.dump_json({kind: event}) + b"\n"

        headers = {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}
        return StreamingResponse(lines(), media_type="application/x-ndjson", headers=headers)

    @router.get("/{triage_id}")
    async def get_triage(triage_id: str) -> TriageDTO:
        return await workflow.get(triage_id)

    @router.post("/{triage_id}/review")
    async def review_triage(triage_id: str, request: ReviewRequest) -> TriageDTO:
        return await review_use_case.execute(
            triage_id,
            ReviewDecision(
                request.action, request.reviewer, request.edited_body, request.corrected_area
            ),
        )

    return router
