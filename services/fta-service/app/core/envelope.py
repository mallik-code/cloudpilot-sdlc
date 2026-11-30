"""Build `{data, meta}` envelopes and the shared OpenAPI error declarations."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi.responses import JSONResponse

from app.constants import HttpHeaders, UserMessages
from app.core.logging_config import trace_id_var
from app.models.common import Envelope, ErrorEnvelope, FieldError, Meta

_STATUS_DESCRIPTIONS = {
    400: "Not applicable in the current state",
    401: "Missing or invalid sign-in token",
    403: "Not permitted",
    404: "Not found (or not yours)",
    409: "Conflict",
    413: "Payload too large",
    422: "Invalid fields",
    429: "Rate limited",
    500: "Unexpected failure",
    503: "A dependency is unavailable",
}


def ok[T](data: T) -> Envelope[T]:
    """Wrap data in a success envelope.

    Args:
        data: Response payload.

    Returns:
        The envelope.
    """
    meta = Meta(
        message=UserMessages.OK,
        trace_id=trace_id_var.get(),
        status="SUCCESS",
        timestamp=datetime.now(UTC),
    )
    return Envelope[T](data=data, meta=meta)


def error_response(
    status_code: int,
    error_code: str,
    message: str,
    errors: list[FieldError] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Render a failure envelope.

    Args:
        status_code: HTTP status.
        error_code: Machine-readable code.
        message: Fixed user-facing message.
        errors: Per-field errors (422 only).
        headers: Extra response headers.

    Returns:
        The JSON response.
    """
    trace_id = trace_id_var.get()
    meta = Meta(
        message=message,
        trace_id=trace_id,
        status="FAILURE",
        timestamp=datetime.now(UTC),
        error_code=error_code,
        errors=errors,
    )
    body = ErrorEnvelope(meta=meta).model_dump(mode="json", exclude_none=False)
    return JSONResponse(
        status_code=status_code,
        content=body,
        headers={HttpHeaders.TRACE_ID: trace_id, **(headers or {})},
    )


def contract_error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """Declare error statuses with the shared error envelope for OpenAPI.

    Args:
        statuses: HTTP statuses the route can return.

    Returns:
        A FastAPI `responses` mapping.
    """
    return {
        status: {"model": ErrorEnvelope, "description": _STATUS_DESCRIPTIONS[status]}
        for status in statuses
    }
