"""Wires the layers together. Shared by the API, the command line and the evaluation."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import aiosqlite
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from mcp.server import MCPServer

from bootstrap.env import Settings
from domain.interfaces.services.tool_gateway import IToolGateway
from domain.services.area_ranker import AreaRanker
from domain.use_cases.triage.classify_issue_usecase import ClassifyIssueUseCase
from domain.use_cases.triage.draft_reply_usecase import DraftReplyUseCase
from domain.use_cases.triage.gather_evidence_usecase import GatherEvidenceUseCase
from infrastructure.registry import InfrastructureRegistry
from infrastructure.services.tools.mcp_tool_gateway import McpToolGateway
from infrastructure.workflow.langgraph_triage_workflow import (
    LangGraphTriageWorkflow,
    state_serializer,
)
from presentation.mcp.triage_mcp_server import ServerAuth, create_mcp_server

DEMO_RUNS_KEPT = 200


@dataclass(frozen=True)
class Container:
    workflow: LangGraphTriageWorkflow
    tools: IToolGateway


def build_mcp_server(registry: InfrastructureRegistry, auth: ServerAuth | None = None) -> MCPServer:
    return create_mcp_server(
        registry.issue_search,
        registry.doc_search,
        registry.ontology,
        registry.issue_source,
        auth,
    )


def build_classifier(registry: InfrastructureRegistry) -> ClassifyIssueUseCase:
    ranker = AreaRanker(registry.corpus.area_profiles())
    return ClassifyIssueUseCase(ranker, registry.language_model)


@asynccontextmanager
async def open_container(settings: Settings) -> AsyncIterator[Container]:
    registry = InfrastructureRegistry(settings.infrastructure())
    server = settings.mcp_url or build_mcp_server(registry)
    tools = McpToolGateway(server, settings.mcp_token)
    settings.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(settings.checkpoint_path) as connection:
        workflow = LangGraphTriageWorkflow(
            GatherEvidenceUseCase(tools),
            build_classifier(registry),
            DraftReplyUseCase(registry.language_model),
            AsyncSqliteSaver(connection, serde=state_serializer()),
            keep_last=DEMO_RUNS_KEPT if settings.public_demo else None,
        )
        yield Container(workflow, tools)
