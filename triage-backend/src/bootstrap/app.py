from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import presentation.api
from bootstrap.container import open_container
from bootstrap.env import Settings, get_settings
from domain.errors.base_error import DomainError
from presentation.api.error_handler import handle_domain_error
from presentation.api.rate_limiter import RateLimiter
from presentation.api.triage_routes import create_triage_router

DEMO_RUNS_PER_MINUTE = 30
WEB = Path(presentation.api.__path__[0]).parent / "web"
PAGE_POLICY = (
    "default-src 'none'; style-src 'self'; script-src 'self'; font-src 'self'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with open_container(config) as container:
            app.include_router(
                create_triage_router(container.workflow, container.tools, config.api_token, limiter)
            )
            yield

    # One limit for everyone: addresses behind a proxy can be faked, a shared total cannot.
    limiter = RateLimiter(DEMO_RUNS_PER_MINUTE) if config.public_demo else None
    app = FastAPI(title="Zephyr triage agent", lifespan=lifespan)
    app.add_exception_handler(DomainError, handle_domain_error)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/", include_in_schema=False)
    async def page() -> FileResponse:
        return FileResponse(WEB / "index.html", headers={"Content-Security-Policy": PAGE_POLICY})

    @app.get("/inside", include_in_schema=False)
    async def inside() -> FileResponse:
        return FileResponse(WEB / "inside.html", headers={"Content-Security-Policy": PAGE_POLICY})

    app.mount("/static", StaticFiles(directory=WEB / "static"))
    return app
