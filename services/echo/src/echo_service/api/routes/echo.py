"""Catch-all echo route: any method, any path."""

from typing import Annotated

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import JSONResponse

from echo_service.api.dependencies import IdentityDep, SettingsDep
from echo_service.core.logging import trace_context
from echo_service.schemas.echo import EchoResponse, ErrorResponse, SimulationParams
from echo_service.services.echo import build_echo_response, read_body_capped
from echo_service.services.simulation import apply_delay, should_fail

ECHO_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD")
ECHO_PATH = "/{full_path:path}"

router = APIRouter(tags=["echo"])


async def echo(
    request: Request,
    response: Response,
    params: Annotated[SimulationParams, Query()],
    settings: SettingsDep,
    identity: IdentityDep,
) -> EchoResponse | JSONResponse:
    """Reflect the request back: service identity, client chain, headers, query and body.

    Query parameters `status`, `delay_ms` and `cache_control` change the response.
    """
    await apply_delay(params.delay_ms)

    if should_fail(settings.fail_rate):
        ctx = trace_context.get()
        error = ErrorResponse(
            error="simulated_failure",
            detail=f"FAIL_RATE={settings.fail_rate} on {identity.service}/{identity.region}",
            trace_id=ctx.trace_id if ctx else None,
        )
        return JSONResponse(status_code=503, content=error.model_dump())

    body, body_size = await read_body_capped(request, settings.max_echo_body_bytes)
    response.status_code = params.status or 200
    # Default no-store so a CDN never caches an echo by accident.
    response.headers["cache-control"] = params.cache_control or "no-store"
    return build_echo_response(request, identity, settings.redacted_headers, body, body_size)


# One route per method keeps OpenAPI operation IDs unique.
for _method in ECHO_METHODS:
    router.add_api_route(
        ECHO_PATH,
        echo,
        methods=[_method],
        name=f"echo_{_method.lower()}",
        response_model=EchoResponse,
        responses={503: {"model": ErrorResponse, "description": "Simulated failure"}},
    )
