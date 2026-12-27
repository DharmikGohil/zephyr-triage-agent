import asyncio
from collections.abc import Awaitable

from domain.entities.evidence_entity import Evidence
from domain.entities.issue_entity import Issue
from domain.errors.triage_errors import ToolRejectedError, ToolUnavailableError
from domain.interfaces.services.tool_gateway import IToolGateway

ISSUE_LIMIT = 30
DOC_LIMIT = 4
MAX_QUERY_CHARACTERS = 2000


class GatherEvidenceUseCase:
    """Calls the three search tools at once. One failing does not stop the others."""

    def __init__(self, tools: IToolGateway) -> None:
        self._tools = tools

    async def execute(self, issue: Issue) -> Evidence:
        text = issue.text[:MAX_QUERY_CHARACTERS]
        failed: list[str] = []

        async def attempt[T](name: str, call: Awaitable[list[T]]) -> tuple[T, ...]:
            try:
                return tuple(await call)
            except (ToolUnavailableError, ToolRejectedError):
                failed.append(name)
                return ()

        # Issues are matched on the title: the corpus has titles only, and logs add noise.
        similar, docs, hardware = await asyncio.gather(
            attempt("similar issues", self._tools.search_issues(issue.title, ISSUE_LIMIT)),
            attempt("documentation", self._tools.search_docs(issue.title, DOC_LIMIT)),
            attempt("hardware", self._tools.lookup_hardware(text)),
        )
        return Evidence(similar, docs, hardware, tuple(sorted(failed)))
