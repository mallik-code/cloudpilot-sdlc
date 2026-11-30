"""FastAPI application factory for fta-service."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.constants import HttpHeaders
from app.core.bootstrap import register_services
from app.core.config import Settings, get_settings
from app.core.logging_config import configure_logging
from app.core.middleware import (
    BodySizeLimitMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
    TraceIdMiddleware,
)
from app.core.routes import OPENAPI_TAGS, build_router
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import register_exception_handlers

logger = logging.getLogger(__name__)
GZIP_MIN_BYTES = 1024

DESCRIPTION = (
    "Origin checks for India-UK CETA exports. AI may suggest an HS code or read "
    "a document; it never decides origin. Every verdict comes from deterministic "
    "code applying versioned rules to confirmed inputs, and is indicative only, "
    "for expert review, not a certificate of origin.\n\n"
    "Every response is an envelope `{data, meta}`; failures set `data: null` and "
    "`meta.error_code`. Send `trace-id` (UUID) to correlate logs."
)


def create_app(settings: Settings | None = None, register: bool = True) -> FastAPI:
    """Build the application.

    Args:
        settings: Settings to use; defaults to the environment.
        register: Whether to build and register services (tests may pre-register).

    Returns:
        The FastAPI app.
    """
    settings = settings or get_settings()
    configure_logging(settings.LOG_LEVEL)
    if register:
        register_services(service_locator, settings)
    app = FastAPI(
        title="FTA Benefit Navigator API",
        description=DESCRIPTION,
        version="1.0.0",
        contact={"name": "FTA Benefit Navigator team"},
        servers=[{"url": "/", "description": "This service"}],
        openapi_tags=OPENAPI_TAGS,
        docs_url="/docs" if settings.ENVIRONMENT != "prod" else None,
        redoc_url=None,
    )
    register_exception_handlers(app)
    app.include_router(build_router())
    # Added innermost first; the last one added runs first on a request.
    app.add_middleware(GZipMiddleware, minimum_size=GZIP_MIN_BYTES)
    app.add_middleware(RateLimitMiddleware, settings=settings)
    app.add_middleware(BodySizeLimitMiddleware, settings=settings)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(TraceIdMiddleware, project_id=settings.GCP_PROJECT_ID)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=[
            HttpHeaders.AUTHORIZATION,
            HttpHeaders.CONTENT_TYPE,
            HttpHeaders.TRACE_ID,
            HttpHeaders.IDEMPOTENCY_KEY,
        ],
        expose_headers=[
            HttpHeaders.TRACE_ID,
            "Content-Disposition",
            HttpHeaders.RETRY_AFTER,
        ],
        max_age=600,
    )
    logger.info(
        "Service started",
        extra={"environment": settings.ENVIRONMENT, "git_sha": settings.GIT_SHA},
    )
    return app
