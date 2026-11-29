"""Per-request middleware: trace propagation, access logging and identity headers."""

import logging
import time
from collections.abc import Awaitable, Callable

from fastapi import Request, Response

from echo_service.core.identity import ServiceIdentity
from echo_service.core.logging import parse_trace_headers, trace_context

logger = logging.getLogger("echo_service.access")

# Probe endpoints are hit constantly; keep them out of INFO logs.
QUIET_PATHS = frozenset({"/health", "/ready"})

CallNext = Callable[[Request], Awaitable[Response]]


async def request_context_middleware(request: Request, call_next: CallNext) -> Response:
    ctx = parse_trace_headers(
        request.headers.get("traceparent"), request.headers.get("x-cloud-trace-context")
    )
    token = trace_context.set(ctx)
    started = time.perf_counter()
    status = 500  # stays 500 if the handler raises
    try:
        response = await call_next(request)
        status = response.status_code
    finally:
        latency = time.perf_counter() - started
        level = logging.DEBUG if request.url.path in QUIET_PATHS else logging.INFO
        # `httpRequest` is a special field: Cloud Logging renders it like an access log.
        logger.log(
            level,
            "%s %s %s",
            request.method,
            request.url.path,
            status,
            extra={
                "httpRequest": {
                    "requestMethod": request.method,
                    "requestUrl": str(request.url),
                    "status": status,
                    "latency": f"{latency:.6f}s",
                    "userAgent": request.headers.get("user-agent"),
                    "remoteIp": request.client.host if request.client else None,
                    "protocol": f"HTTP/{request.scope.get('http_version', '1.1')}",
                }
            },
        )
        trace_context.reset(token)

    # Visible with `curl -I`: tells you which backend the load balancer picked.
    identity: ServiceIdentity = request.app.state.identity
    response.headers["x-echo-service"] = identity.service
    response.headers["x-echo-revision"] = identity.revision
    response.headers["x-echo-region"] = identity.region
    if ctx:
        response.headers["x-echo-trace-id"] = ctx.trace_id
    return response
