"""Domain exceptions. Services and repositories raise these, never HTTP errors."""

from typing import Any


class FtaServiceError(Exception):
    """Base domain exception.

    Attributes:
        message: Internal description, for logs only. Never shown to users.
        error_code: Stable machine-readable code (an `ApiErrorCode` value).
        details: Safe, non-sensitive context for logs (ids, counts).
    """

    def __init__(
        self,
        message: str,
        error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message
        self.error_code = error_code or type(self).__name__.upper()
        self.details = details or {}
        super().__init__(message)


class ResourceNotFoundError(FtaServiceError):
    """The resource does not exist, or belongs to another exporter (both are 404)."""

    def __init__(
        self, resource: str, message: str, details: dict[str, Any] | None = None
    ) -> None:
        super().__init__(message, "NOT_FOUND", details)
        self.resource = resource


class ResourceAlreadyExistsError(FtaServiceError):
    """A create collided with an existing resource."""


class BusinessRuleViolationError(FtaServiceError):
    """The request is well formed but not applicable in the current state."""


class FieldValidationError(FtaServiceError):
    """Input failed a domain check; carries per-field errors for `meta.errors`."""

    def __init__(
        self, message: str, field_errors: list[dict[str, str]], error_code: str
    ) -> None:
        super().__init__(message, error_code, {"error_count": len(field_errors)})
        self.field_errors = field_errors


class AuthenticationError(FtaServiceError):
    """Missing, malformed or unverifiable credentials."""


class PayloadTooLargeError(FtaServiceError):
    """An upload or body exceeded the configured size limit."""


class DatabaseError(FtaServiceError):
    """The datastore failed to read or write."""


class UpstreamServiceError(FtaServiceError):
    """A dependency (model, object storage) failed or timed out."""
