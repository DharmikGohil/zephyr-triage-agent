"""The MCP server: four read-only tools over Zephyr's issues, docs and hardware facts."""

import hmac
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import wraps
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import AnyHttpUrl, Field

from domain.entities.evidence_entity import DocPassage, HardwareMatch, SimilarIssue
from domain.entities.issue_entity import Issue
from domain.errors.base_error import DomainError
from domain.errors.triage_errors import UpstreamBusyError
from domain.interfaces.services.knowledge_services import (
    IDocSearch,
    IHardwareOntology,
    IIssueSearch,
    IIssueSource,
)
from infrastructure.services.tools.tool_errors import ToolFailure

SCOPE = "zephyr:read"
Query = Annotated[str, Field(min_length=1, max_length=4000)]
Limit = Annotated[int, Field(ge=1, le=50)]


@dataclass(frozen=True)
class ServerAuth:
    token: str
    url: str


class StaticTokenVerifier:
    """One shared token for one trusted client. Swap in a JWT verifier for real OAuth."""

    def __init__(self, auth: ServerAuth) -> None:
        self._auth = auth

    async def verify_token(self, token: str) -> AccessToken | None:
        if not hmac.compare_digest(token.encode(), self._auth.token.encode()):
            return None
        return AccessToken(
            token=token, client_id="triage-agent", scopes=[SCOPE], resource=self._auth.url
        )


def _report_failures[**P, T](tool: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
    """Tells the caller whether trying again can help."""

    @wraps(tool)
    async def wrapped(*args: P.args, **kwargs: P.kwargs) -> T:
        try:
            return await tool(*args, **kwargs)
        except UpstreamBusyError as error:
            after = (error.details or {}).get("retry_after")
            failure = ToolFailure(error.code, error.message, retryable=True, retry_after=after)
            raise ToolError(failure.to_text()) from error
        except DomainError as error:
            failure = ToolFailure(error.code, error.message, retryable=False)
            raise ToolError(failure.to_text()) from error

    return wrapped


def create_mcp_server(
    issues: IIssueSearch,
    docs: IDocSearch,
    ontology: IHardwareOntology,
    source: IIssueSource,
    auth: ServerAuth | None = None,
) -> MCPServer:
    url = AnyHttpUrl(auth.url) if auth else None
    server = MCPServer(
        "zephyr-knowledge",
        instructions="Read-only knowledge about Zephyr RTOS: fixed issues, docs and hardware.",
        token_verifier=StaticTokenVerifier(auth) if auth else None,
        auth=AuthSettings(
            issuer_url=url,
            resource_server_url=url,
            required_scopes=[SCOPE],
            validate_token_resource=True,
        )
        if url
        else None,
        log_level="WARNING",
    )
    local = ToolAnnotations(read_only_hint=True, open_world_hint=False)
    remote = ToolAnnotations(read_only_hint=True, open_world_hint=True)

    @server.tool(annotations=local)
    @_report_failures
    async def search_issues(query: Query, limit: Limit = 10) -> list[SimilarIssue]:
        """Find fixed Zephyr issues like this one, with their area labels and fix commits."""
        return issues.search(query, limit)

    @server.tool(annotations=local)
    @_report_failures
    async def search_docs(query: Query, limit: Limit = 5) -> list[DocPassage]:
        """Find passages of the official Zephyr documentation."""
        return docs.search(query, limit)

    @server.tool(annotations=local)
    @_report_failures
    async def lookup_hardware(text: Query) -> list[HardwareMatch]:
        """Find boards, chips and drivers named in a text, with vendor and GitHub labels."""
        return ontology.find(text)

    @server.tool(annotations=remote)
    @_report_failures
    async def get_issue(number: Annotated[int, Field(ge=1)]) -> Issue:
        """Read one Zephyr issue from GitHub by its number."""
        return await source.get_issue(number)

    return server
