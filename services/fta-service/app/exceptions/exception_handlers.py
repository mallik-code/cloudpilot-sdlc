"""Map domain exceptions to HTTP envelopes. The only place user messages are chosen."""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.constants import ApiErrorCode, FieldErrorCode, HttpHeaders, UserMessages
from app.core.envelope import error_response
from app.exceptions.exceptions import (
    AuthenticationError,
    BusinessRuleViolationError,
    DatabaseError,
    FieldValidationError,
    FtaServiceError,
    PayloadTooLargeError,
    ResourceAlreadyExistsError,
    ResourceNotFoundError,
    UpstreamServiceError,
)
from app.models.common import FieldError

logger = logging.getLogger(__name__)


class ApiProblem(Exception):  # noqa: N818 - an HTTP-layer signal, not a domain error
    """An HTTP-ready failure produced by `handle_domain_exceptions`."""

    def __init__(
        self,
        status_code: int,
        error_code: str,
        message: str,
        errors: list[FieldError] | None = None,
    ) -> None:
        super().__init__(error_code)
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        self.errors = errors


@dataclass(frozen=True)
class _Mapping:
    status: int
    code: str
    message: str


_BUSINESS_MESSAGES: dict[str, str] = {
    ApiErrorCode.HS_CODE_NOT_CONFIRMED: (
        "Confirm the product's HS code before running the origin check."
    ),
    ApiErrorCode.BOM_MISSING: (
        "Upload the bill of materials before running the origin check."
    ),
    ApiErrorCode.RULE_NOT_FOUND: (
        "No product-specific rule covers this HS code yet. Check the code or ask an "
        "expert."
    ),
    ApiErrorCode.UNSUPPORTED_FILE_TYPE: (
        "Upload the bill of materials as a .csv or .xlsx file."
    ),
    ApiErrorCode.UNSUPPORTED_DOCUMENT_TYPE: (
        "Upload the invoice or declaration as a PDF, PNG, JPEG or WebP file."
    ),
    ApiErrorCode.HS_CODE_UNKNOWN: (
        "That HS code is not in the HS list. Check the 6 digits and try again."
    ),
    ApiErrorCode.HS_CODE_NOT_SUGGESTED: (
        "That code was not one of the suggestions. Choose a suggestion or type the "
        "code yourself."
    ),
}

_STATIC: dict[type[FtaServiceError], _Mapping] = {
    AuthenticationError: _Mapping(
        401, ApiErrorCode.UNAUTHENTICATED, UserMessages.UNAUTHENTICATED
    ),
    PayloadTooLargeError: _Mapping(
        413, ApiErrorCode.PAYLOAD_TOO_LARGE, UserMessages.PAYLOAD_TOO_LARGE
    ),
    DatabaseError: _Mapping(500, ApiErrorCode.INTERNAL_ERROR, UserMessages.INTERNAL),
    UpstreamServiceError: _Mapping(
        503, ApiErrorCode.UPSTREAM_UNAVAILABLE, UserMessages.UPSTREAM
    ),
}


def to_problem(error: FtaServiceError) -> ApiProblem:  # noqa: PLR0911 - one return per type
    """Translate a domain exception to its HTTP status, code and fixed message.

    Args:
        error: The domain exception.

    Returns:
        The HTTP-ready problem. Exception text is never copied into it.
    """
    if isinstance(error, ResourceNotFoundError):
        message = f"The requested {error.resource} was not found."
        return ApiProblem(404, ApiErrorCode.NOT_FOUND, message)
    if isinstance(error, ResourceAlreadyExistsError):
        if error.error_code == ApiErrorCode.IDEMPOTENCY_IN_PROGRESS:
            message = "This origin check is already running. Try again in a moment."
            return ApiProblem(409, error.error_code, message)
        return ApiProblem(409, ApiErrorCode.CONFLICT, "The resource already exists.")
    if isinstance(error, FieldValidationError):
        errors = [FieldError(**item) for item in error.field_errors]
        return ApiProblem(422, error.error_code, UserMessages.VALIDATION, errors)
    if isinstance(error, BusinessRuleViolationError):
        message = _BUSINESS_MESSAGES.get(error.error_code, UserMessages.NOT_PROCESSED)
        return ApiProblem(400, error.error_code, message)
    for error_type, mapping in _STATIC.items():
        if isinstance(error, error_type):
            return ApiProblem(mapping.status, mapping.code, mapping.message)
    return ApiProblem(500, ApiErrorCode.INTERNAL_ERROR, UserMessages.INTERNAL)


def _log_problem(error: FtaServiceError, problem: ApiProblem) -> None:
    extra = {
        "error_code": problem.error_code,
        "status": problem.status_code,
        **error.details,
    }
    if problem.status_code >= 500:
        logger.error("Request failed", extra=extra, exc_info=error)
    else:
        logger.warning("Request rejected", extra=extra)


def handle_domain_exceptions[**P, R](func: Callable[P, R]) -> Callable[P, R]:
    """Decorate a handler so domain exceptions become HTTP envelopes.

    Args:
        func: A synchronous route handler.

    Returns:
        The wrapped handler.
    """

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return func(*args, **kwargs)
        except FtaServiceError as error:
            problem = to_problem(error)
            _log_problem(error, problem)
            raise problem from error

    return wrapper


# ---------------------------------------------------------------- request validation
_CODE_BY_TYPE = {
    "missing": FieldErrorCode.REQUIRED,
    "extra_forbidden": FieldErrorCode.UNKNOWN_FIELD,
    "literal_error": FieldErrorCode.INVALID,
    "enum": FieldErrorCode.INVALID,
    "string_pattern_mismatch": FieldErrorCode.FORMAT,
    "uuid_parsing": FieldErrorCode.FORMAT,
    "date_from_datetime_parsing": FieldErrorCode.FORMAT,
    "json_invalid": FieldErrorCode.FORMAT,
    "decimal_max_places": FieldErrorCode.FORMAT,
}
_CODE_BY_SUFFIX = (
    ("too_short", FieldErrorCode.LENGTH),
    ("too_long", FieldErrorCode.LENGTH),
    ("greater_than", FieldErrorCode.RANGE),
    ("greater_than_equal", FieldErrorCode.RANGE),
    ("less_than", FieldErrorCode.RANGE),
    ("less_than_equal", FieldErrorCode.RANGE),
    ("max_digits", FieldErrorCode.RANGE),
    ("_type", FieldErrorCode.TYPE),
    ("_parsing", FieldErrorCode.TYPE),
)
_REASONS: dict[str, str] = {
    FieldErrorCode.REQUIRED: "a value is required",
    FieldErrorCode.LENGTH: "the length is not allowed",
    FieldErrorCode.FORMAT: "the format is not valid",
    FieldErrorCode.RANGE: "the value is out of range",
    FieldErrorCode.TYPE: "the type is not valid",
    FieldErrorCode.UNKNOWN_FIELD: "the field is not allowed",
    FieldErrorCode.INVALID: "the value is not allowed",
}
_LOCATION_PREFIX = {"query": "query", "path": "path", "header": "headers"}


def _field_code(error_type: str) -> str:
    if error_type in _CODE_BY_TYPE:
        return _CODE_BY_TYPE[error_type]
    if error_type in FieldErrorCode.__members__:
        return error_type  # our own PydanticCustomError codes
    for suffix, code in _CODE_BY_SUFFIX:
        if error_type.endswith(suffix):
            return code
    return FieldErrorCode.INVALID


def _field_path(location: tuple[Any, ...], context: dict[str, Any]) -> str:
    parts = [str(p) for p in location]
    if parts and parts[0] == "body":
        parts = parts[1:]
    elif parts and parts[0] in _LOCATION_PREFIX:
        parts[0] = _LOCATION_PREFIX[parts[0]]
        if parts[0] == "headers" and len(parts) > 1:
            parts[1] = parts[1].lower().replace("_", "-")
    custom_field = (
        context.get("field") if isinstance(context.get("field"), str) else None
    )
    if custom_field:
        parts = [*[p for p in parts if p.isdigit()], custom_field]
    return ".".join(parts) or "body"


def map_validation_errors(raw_errors: list[dict[str, Any]]) -> list[FieldError]:
    """Convert Pydantic errors into contract field errors without echoing input.

    Args:
        raw_errors: `exc.errors()` from FastAPI.

    Returns:
        Field errors with dotted paths, codes and template messages.
    """
    mapped: list[FieldError] = []
    for raw in raw_errors:
        error_type = str(raw.get("type", ""))
        context = raw.get("ctx") or {}
        code = _field_code(error_type)
        field = _field_path(tuple(raw.get("loc", ())), context)
        reason = _REASONS.get(code, "the value is not allowed")
        if error_type in FieldErrorCode.__members__:
            reason = str(raw.get("msg", reason))
        mapped.append(
            FieldError(field=field, code=code, message=f"Invalid {field}: {reason}.")
        )
    return mapped


# ---------------------------------------------------------------- app-level handlers
async def _problem_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiProblem)  # noqa: S101 - registered for ApiProblem only
    del request
    return error_response(exc.status_code, exc.error_code, exc.message, exc.errors)


async def _domain_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, FtaServiceError)  # noqa: S101 - registered for this type only
    del request
    problem = to_problem(exc)
    _log_problem(exc, problem)
    return error_response(
        problem.status_code, problem.error_code, problem.message, problem.errors
    )


async def _validation_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    del request
    errors = map_validation_errors(list(exc.errors()))
    logger.warning(
        "Request validation failed",
        extra={"fields": [e.field for e in errors], "codes": [e.code for e in errors]},
    )
    return error_response(
        422, ApiErrorCode.VALIDATION_ERROR, UserMessages.VALIDATION, errors
    )


async def _http_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    del request
    if exc.status_code == 404:
        return error_response(
            404, ApiErrorCode.NOT_FOUND, "The requested resource was not found."
        )
    if exc.status_code == 405:
        return error_response(405, ApiErrorCode.BAD_REQUEST, UserMessages.NOT_PROCESSED)
    return error_response(
        exc.status_code, ApiErrorCode.BAD_REQUEST, UserMessages.NOT_PROCESSED
    )


async def _unexpected_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "Unhandled error",
        extra={"path": request.url.path, "method": request.method},
        exc_info=exc,
    )
    return error_response(500, ApiErrorCode.INTERNAL_ERROR, UserMessages.INTERNAL)


def register_exception_handlers(app: FastAPI) -> None:
    """Install the envelope-rendering handlers on the app.

    Args:
        app: The FastAPI application.
    """
    app.add_exception_handler(ApiProblem, _problem_handler)
    app.add_exception_handler(FtaServiceError, _domain_handler)
    app.add_exception_handler(RequestValidationError, _validation_handler)
    app.add_exception_handler(StarletteHTTPException, _http_handler)
    app.add_exception_handler(Exception, _unexpected_handler)


__all__ = [
    "ApiProblem",
    "HttpHeaders",
    "handle_domain_exceptions",
    "map_validation_errors",
    "register_exception_handlers",
    "to_problem",
]
