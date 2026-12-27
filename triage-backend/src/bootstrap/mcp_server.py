"""Runs the MCP server alone over Streamable HTTP: python -m bootstrap.mcp_server"""

import uvicorn

from bootstrap.container import build_mcp_server
from bootstrap.env import get_settings
from infrastructure.registry import InfrastructureRegistry
from presentation.mcp.triage_mcp_server import ServerAuth


def main() -> None:
    settings = get_settings()
    url = settings.mcp_url or f"http://{settings.mcp_host}:{settings.mcp_port}/mcp"
    auth = ServerAuth(settings.mcp_token, url) if settings.mcp_token else None
    server = build_mcp_server(InfrastructureRegistry(settings.infrastructure()), auth)
    app = server.streamable_http_app(host=settings.mcp_host, stateless_http=True)
    uvicorn.run(app, host=settings.mcp_host, port=settings.mcp_port, log_level="warning")


if __name__ == "__main__":
    main()
