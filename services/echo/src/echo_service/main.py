"""Application factory.

Run locally:  uv run uvicorn --factory echo_service.main:create_app --reload
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from echo_service import __version__
from echo_service.api.routes import echo, health
from echo_service.core.config import Settings, get_settings
from echo_service.core.identity import resolve_identity
from echo_service.core.logging import configure_logging, trace_context
from echo_service.core.middleware import request_context_middleware
from echo_service.schemas.echo import ErrorResponse

logger = logging.getLogger(__name__)


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log the real error; never leak internals to the caller."""
    logger.exception("unhandled error", exc_info=exc)
    ctx = trace_context.get()
    error = ErrorResponse(
        error="internal_error",
        detail="An unexpected error occurred.",
        trace_id=ctx.trace_id if ctx else None,
    )
    return JSONResponse(status_code=500, content=error.model_dump())


def create_app(
    settings: Settings | None = None, metadata_client: httpx.AsyncClient | None = None
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.project_id)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        identity = await resolve_identity(settings, metadata_client)
        app.state.identity = identity
        configure_logging(settings.log_level, identity.project_id)
        logger.info(
            "service started",
            extra={
                "service": identity.service,
                "revision": identity.revision,
                "region": identity.region,
                "version": __version__,
                "git_sha": settings.git_sha,
            },
        )
        yield
        logger.info("service stopping")

    app = FastAPI(
        title="Echo Service",
        version=__version__,
        description="Reflects requests back so GCP load balancer behaviour is visible.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.add_middleware(BaseHTTPMiddleware, dispatch=request_context_middleware)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    # Order matters: specific routes first, the catch-all echo last.
    app.include_router(health.router)
    app.include_router(echo.router)
    return app
