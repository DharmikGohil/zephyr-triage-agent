from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from bootstrap.container import open_container
from bootstrap.env import Settings, get_settings
from domain.errors.base_error import DomainError
from presentation.api.error_handler import handle_domain_error
from presentation.api.triage_routes import create_triage_router


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with open_container(config) as container:
            app.include_router(
                create_triage_router(container.workflow, container.tools, config.api_token)
            )
            yield

    app = FastAPI(title="Zephyr triage agent", lifespan=lifespan)
    app.add_exception_handler(DomainError, handle_domain_error)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
