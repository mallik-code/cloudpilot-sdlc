"""HTTP middleware: trace id, security headers, size limits, rate limits."""

from __future__ import annotations

import hashlib
import logging
import threading
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import ClassVar

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.constants import ApiErrorCode, HttpHeaders, UserMessages
from app.core.config import Settings
from app.core.envelope import error_response
from app.core.logging_config import cloud_trace_var, trace_id_var
from app.models.common import FieldError

logger = logging.getLogger(__name__)
CallNext = Callable[[Request], Awaitable[Response]]

AI_PATHS = ("/v1/classify", "/v1/extract", "/v1/ask")
UNLIMITED_PATHS = ("/healthz", "/health", "/version")
MULTIPART = "multipart/form-data"
SLOW_REQUEST_MS = 2000
_AI_RATE_DIVISOR = 3


class TraceIdMiddleware(BaseHTTPMiddleware):
    """Accept or generate the `trace-id`, expose it in logs and responses."""

    def __init__(self, app: ASGIApp, project_id: str) -> None:
        super().__init__(app)
        self._project_id = project_id

    async def dispatch(self, request: Request, call_next: CallNext) -> Response:
        """Validate the incoming trace id and time the request.

        Args:
            request: Incoming request.
            call_next: Next handler.

        Returns:
            The response, with the trace id header.
        """
        supplied = request.headers.get(HttpHeaders.TRACE_ID)
        trace_id = str(uuid.uuid4())
        trace_id_var.set(trace_id)
        if supplied is not None:
            try:
                trace_id = str(uuid.UUID(supplied))
            except ValueError:
                field = f"headers.{HttpHeaders.TRACE_ID}"
                error = FieldError(
                    field=field,
                    code="FORMAT",
                    message=f"Invalid {field}: the format is not valid.",
                )
                return error_response(
                    422, ApiErrorCode.VALIDATION_ERROR, UserMessages.VALIDATION, [error]
                )
        trace_id_var.set(trace_id)
        cloud_trace = request.headers.get("x-cloud-trace-context", "").split("/")[0]
        if cloud_trace and self._project_id:
            cloud_trace_var.set(f"projects/{self._project_id}/traces/{cloud_trace}")
        started = time.monotonic()
        response = await call_next(request)
        elapsed_ms = int((time.monotonic() - started) * 1000)
        response.headers[HttpHeaders.TRACE_ID] = trace_id
        log = logger.warning if elapsed_ms > SLOW_REQUEST_MS else logger.info
        log(
            "Request completed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": elapsed_ms,
            },
        )
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add the standard security headers to every response."""

    HEADERS: ClassVar[dict[str, str]] = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-XSS-Protection": "1; mode=block",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "no-store",
    }

    async def dispatch(self, request: Request, call_next: CallNext) -> Response:
        """Set headers on the response.

        Args:
            request: Incoming request.
            call_next: Next handler.

        Returns:
            The response.
        """
        response = await call_next(request)
        for name, value in self.HEADERS.items():
            response.headers.setdefault(name, value)
        return response


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Reject bodies over the JSON or upload limit with 413, before reading them."""

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        super().__init__(app)
        self._json_limit = settings.MAX_JSON_BYTES
        self._upload_limit = settings.MAX_UPLOAD_BYTES

    async def dispatch(self, request: Request, call_next: CallNext) -> Response:
        """Check Content-Length against the applicable limit.

        Args:
            request: Incoming request.
            call_next: Next handler.

        Returns:
            413 when too large, else the response.
        """
        length = request.headers.get("content-length", "")
        is_upload = request.headers.get("content-type", "").startswith(MULTIPART)
        limit = self._upload_limit + 65_536 if is_upload else self._json_limit
        if length.isdigit() and int(length) > limit:
            return error_response(
                413, ApiErrorCode.PAYLOAD_TOO_LARGE, UserMessages.PAYLOAD_TOO_LARGE
            )
        return await call_next(request)


@dataclass
class _Bucket:
    tokens: float
    updated: float


class TokenBucketLimiter:
    """Per-key token buckets (per instance; Cloud Run caps instances)."""

    def __init__(self, per_minute: int, burst: int) -> None:
        self._rate = per_minute / 60.0
        self._burst = float(burst)
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: float) -> tuple[bool, int]:
        """Take one token for the key.

        Args:
            key: Caller key.
            now: Monotonic time in seconds.

        Returns:
            Whether the request may proceed, and seconds to wait if not.
        """
        with self._lock:
            bucket = self._buckets.get(key) or _Bucket(self._burst, now)
            bucket.tokens = min(
                self._burst, bucket.tokens + (now - bucket.updated) * self._rate
            )
            bucket.updated = now
            self._buckets[key] = bucket
            if bucket.tokens >= 1:
                bucket.tokens -= 1
                return True, 0
            return False, max(1, int((1 - bucket.tokens) / self._rate) + 1)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Limit requests per caller; the AI endpoints get a tighter budget."""

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        super().__init__(app)
        per_minute, burst = settings.RATE_LIMIT_PER_MINUTE, settings.RATE_LIMIT_BURST
        self._general = TokenBucketLimiter(per_minute, burst)
        self._ai = TokenBucketLimiter(
            max(1, per_minute // _AI_RATE_DIVISOR), max(1, burst // 2)
        )

    async def dispatch(self, request: Request, call_next: CallNext) -> Response:
        """Apply the limit for this caller and path.

        Args:
            request: Incoming request.
            call_next: Next handler.

        Returns:
            429 when over the limit, else the response.
        """
        path = request.url.path
        if request.method == "OPTIONS" or path in UNLIMITED_PATHS:
            return await call_next(request)
        credential = request.headers.get(HttpHeaders.AUTHORIZATION) or (
            request.client.host if request.client else "anonymous"
        )
        key = hashlib.sha256(credential.encode()).hexdigest()[:32]
        limiter = self._ai if path.startswith(AI_PATHS) else self._general
        allowed, retry_after = limiter.allow(key, time.monotonic())
        if not allowed:
            logger.warning("Rate limit exceeded", extra={"path": path})
            return error_response(
                429,
                ApiErrorCode.RATE_LIMITED,
                UserMessages.RATE_LIMITED,
                headers={HttpHeaders.RETRY_AFTER: str(retry_after)},
            )
        return await call_next(request)
