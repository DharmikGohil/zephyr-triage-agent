"""The agent's gateway against the real MCP server, in process and over HTTP."""

import asyncio
import socket
from contextlib import asynccontextmanager

import pytest
import uvicorn
from mcp import Client
from tests.fakes import BOARD, PASSAGE, FakeDocs, FakeKnowledge, similar

from domain.errors.triage_errors import ToolRejectedError, ToolUnavailableError
from infrastructure.services.tools.mcp_tool_gateway import McpToolGateway
from infrastructure.services.tools.retry import RetryPolicy
from presentation.mcp.triage_mcp_server import ServerAuth, create_mcp_server

FAST = RetryPolicy(attempts=3, first_wait=0.0)


def server(knowledge=None, auth=None):
    k = knowledge or FakeKnowledge()
    return create_mcp_server(k, FakeDocs(), k, k, auth)


async def test_answers_arrive_as_domain_objects():
    tools = McpToolGateway(server())
    assert await tools.search_issues("can", 5) == [similar()]
    assert await tools.search_docs("can", 5) == [PASSAGE]
    assert await tools.lookup_hardware("on nrf52840dk") == [BOARD]
    assert await tools.lookup_hardware("nothing") == []
    assert (await tools.get_issue(5)).number == 5


async def test_a_busy_upstream_is_retried_until_it_works():
    knowledge = FakeKnowledge(busy=2)
    assert (await McpToolGateway(server(knowledge), policy=FAST).get_issue(5)).number == 5
    assert knowledge.calls == 3


async def test_a_missing_issue_is_not_retried():
    knowledge = FakeKnowledge()
    with pytest.raises(ToolRejectedError, match="#404 was not found"):
        await McpToolGateway(server(knowledge), policy=FAST).get_issue(404)
    assert knowledge.calls == 1


async def test_bad_input_is_rejected_not_retried():
    with pytest.raises(ToolRejectedError):
        await McpToolGateway(server(), policy=FAST).search_issues("can", 5000)


async def test_every_tool_is_marked_read_only():
    async with Client(server()) as client:
        tools = (await client.list_tools()).tools
    assert len(tools) == 4
    assert all(t.annotations.read_only_hint for t in tools)


@asynccontextmanager
async def running(token):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    url = f"http://127.0.0.1:{port}/mcp"
    app = server(auth=ServerAuth(token, url)).streamable_http_app(stateless_http=True)
    http = uvicorn.Server(uvicorn.Config(app, port=port, log_level="error"))
    task = asyncio.create_task(http.serve())
    while not http.started:
        await asyncio.sleep(0.02)
    yield url
    http.should_exit = True
    await task


async def test_over_http_the_token_decides():
    async with running("secret") as url:
        assert await McpToolGateway(url, "secret").search_issues("can", 5) == [similar()]
        for token in ("wrong", ""):
            with pytest.raises(ToolRejectedError):
                await McpToolGateway(url, token, policy=FAST).search_issues("can", 5)


async def test_a_server_that_is_down_becomes_unavailable():
    with pytest.raises(ToolUnavailableError):
        await McpToolGateway("http://127.0.0.1:9/mcp", policy=FAST).search_issues("can", 5)
