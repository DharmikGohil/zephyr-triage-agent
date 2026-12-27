import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from domain.entities.issue_entity import Issue
from domain.entities.triage_entity import ReviewDecision
from domain.interfaces.dtos.triage_dto import TriageDTO
from domain.interfaces.services.tool_gateway import IToolGateway
from domain.interfaces.services.triage_workflow import ITriageWorkflow
from domain.use_cases.triage.review_triage_usecase import ReviewTriageUseCase
from presentation.api.rate_limiter import RateLimiter
from presentation.api.schemas import ReviewRequest, StartTriageRequest

Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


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

    @router.post("", status_code=201)
    async def start_triage(request: StartTriageRequest) -> TriageDTO:
        if demo_limit is not None:
            if request.issue_number is not None:
                raise HTTPException(422, "The demo does not read live issues. Paste the title.")
            if not demo_limit.allow():
                raise HTTPException(429, "The demo is busy. Please try again in a minute.")
        if request.issue_number is not None:
            issue = await tools.get_issue(request.issue_number)
        else:
            issue = Issue(title=request.title or "", body=request.body)
        return await workflow.start(issue)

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
