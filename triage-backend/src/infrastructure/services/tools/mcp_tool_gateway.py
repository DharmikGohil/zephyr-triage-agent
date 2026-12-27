"""The agent's side of MCP: calls the tools, retries what may recover, and types the answers."""

import asyncio
from collections.abc import Awaitable, Callable, Generator
from typing import Any

import httpx2
from mcp import Client, MCPError
from mcp.server import MCPServer
from mcp.types import CallToolResult, TextContent
from pydantic import TypeAdapter, ValidationError

from domain.entities.evidence_entity import DocPassage, HardwareMatch, SimilarIssue
from domain.entities.issue_entity import Issue
from domain.errors.triage_errors import ToolRejectedError
from domain.interfaces.services.tool_gateway import IToolGateway
from infrastructure.services.tools.retry import RetryableError, RetryPolicy, with_retries
from infrastructure.services.tools.tool_errors import ToolFailure

ISSUE = TypeAdapter(Issue)
SIMILAR = TypeAdapter(list[SimilarIssue])
PASSAGES = TypeAdapter(list[DocPassage])
HARDWARE = TypeAdapter(list[HardwareMatch])


class BearerAuth(httpx2.Auth):
    """Sends the token and notes a refusal, whose status the MCP client does not pass on."""

    def __init__(self, token: str) -> None:
        self._token = token
        self.refused_with: int | None = None

    def auth_flow(
        self, request: httpx2.Request
    ) -> Generator[httpx2.Request, httpx2.Response, None]:
        if self._token:
            request.headers["Authorization"] = f"Bearer {self._token}"
        response = yield request
        if response.status_code in (401, 403):
            self.refused_with = response.status_code


class McpToolGateway(IToolGateway):
    """`server` is a URL in production, or the server object itself in one process."""

    def __init__(
        self,
        server: str | MCPServer,
        token: str = "",
        policy: RetryPolicy | None = None,
        timeout_seconds: float = 20.0,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._server = server
        self._token = token
        self._policy = policy or RetryPolicy()
        self._timeout = timeout_seconds
        self._sleep = sleep

    async def get_issue(self, number: int) -> Issue:
        return await self._call("get_issue", {"number": number}, ISSUE)

    async def search_issues(self, query: str, limit: int) -> list[SimilarIssue]:
        return await self._call("search_issues", {"query": query, "limit": limit}, SIMILAR)

    async def search_docs(self, query: str, limit: int) -> list[DocPassage]:
        return await self._call("search_docs", {"query": query, "limit": limit}, PASSAGES)

    async def lookup_hardware(self, text: str) -> list[HardwareMatch]:
        return await self._call("lookup_hardware", {"text": text}, HARDWARE)

    async def _call[T](self, tool: str, arguments: dict[str, Any], shape: TypeAdapter[T]) -> T:
        async def once() -> T:
            result = await self._send(tool, arguments)
            if result.is_error:
                failure = ToolFailure.from_text(_text(result))
                if failure.retryable:
                    raise RetryableError(failure.message, failure.retry_after)
                raise ToolRejectedError(tool, failure.message)
            try:
                return shape.validate_python(_unwrap(result.structured_content))
            except ValidationError as error:
                raise ToolRejectedError(tool, "the answer had an unexpected shape") from error

        return await with_retries(tool, once, self._policy, self._sleep)

    async def _send(self, tool: str, arguments: dict[str, Any]) -> CallToolResult:
        auth = BearerAuth(self._token) if isinstance(self._server, str) else None
        try:
            async with asyncio.timeout(self._timeout), Client(self._server, auth=auth) as client:
                return await client.call_tool(tool, arguments)
        except TimeoutError as error:
            raise RetryableError(f"no answer within {self._timeout:g}s") from error
        except (MCPError, httpx2.HTTPError, OSError, ExceptionGroup) as error:
            if auth and auth.refused_with:
                raise ToolRejectedError(
                    tool, f"the token was refused ({auth.refused_with})"
                ) from error
            raise RetryableError(f"connection problem ({type(error).__name__})") from error


def _text(result: CallToolResult) -> str:
    return " ".join(c.text for c in result.content if isinstance(c, TextContent))


def _unwrap(content: Any) -> Any:
    """Older protocol versions allow only objects, so lists arrive as {"result": [...]}."""
    return (
        content["result"] if isinstance(content, dict) and set(content) == {"result"} else content
    )
