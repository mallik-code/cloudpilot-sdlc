"""Named constants: headers, error codes, collections and labels."""

from enum import StrEnum

ENGINE_VERSION = "1.0.0"
AGREEMENT_UK_CETA = "uk-ceta"
DESTINATION_UK = "GB"
CURRENCY_INR = "INR"
DISCLAIMER = "Indicative result for expert review. This is not a certificate of origin."
NOT_FOUND_IN_AGREEMENT = "Not found in the agreement."


class HttpHeaders:
    """HTTP header names used by the API."""

    TRACE_ID = "trace-id"
    IDEMPOTENCY_KEY = "Idempotency-Key"
    AUTHORIZATION = "Authorization"
    CONTENT_TYPE = "Content-Type"
    RETRY_AFTER = "Retry-After"


class Collections:
    """Firestore collection names: the single canonical set."""

    EXPORTERS = "exporters"
    PRODUCTS = "products"
    BOM_LINES = "bom_lines"
    AUDIT_EVENTS = "audit_events"
    HS_SUGGESTIONS = "hs_suggestions"
    ASSESSMENTS = "assessments"
    IDEMPOTENCY_KEYS = "idempotency_keys"
    AI_CALLS = "ai_calls"


class ApiErrorCode(StrEnum):
    """Machine-readable error codes returned in `meta.error_code`. Never rename one."""

    VALIDATION_ERROR = "VALIDATION_ERROR"
    BAD_REQUEST = "BAD_REQUEST"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    UPSTREAM_UNAVAILABLE = "UPSTREAM_UNAVAILABLE"
    HS_CODE_NOT_CONFIRMED = "HS_CODE_NOT_CONFIRMED"
    BOM_MISSING = "BOM_MISSING"
    RULE_NOT_FOUND = "RULE_NOT_FOUND"
    UNSUPPORTED_FILE_TYPE = "UNSUPPORTED_FILE_TYPE"
    BOM_HAS_ERRORS = "BOM_HAS_ERRORS"
    UNSUPPORTED_DOCUMENT_TYPE = "UNSUPPORTED_DOCUMENT_TYPE"
    HS_CODE_UNKNOWN = "HS_CODE_UNKNOWN"
    HS_CODE_NOT_SUGGESTED = "HS_CODE_NOT_SUGGESTED"
    IDEMPOTENCY_IN_PROGRESS = "IDEMPOTENCY_IN_PROGRESS"


class FieldErrorCode(StrEnum):
    """Codes for entries in `meta.errors[]`."""

    REQUIRED = "REQUIRED"
    LENGTH = "LENGTH"
    FORMAT = "FORMAT"
    RANGE = "RANGE"
    TYPE = "TYPE"
    UNKNOWN_FIELD = "UNKNOWN_FIELD"
    INVALID = "INVALID"


class UserMessages:
    """User-facing messages. Fixed text only: never interpolate exception detail."""

    OK = "OK"
    VALIDATION = "The request has invalid fields."
    UNAUTHENTICATED = "Authentication required."
    FORBIDDEN = "You do not have permission to perform this action."
    RATE_LIMITED = "Too many requests. Please wait before retrying."
    PAYLOAD_TOO_LARGE = "The requested file exceeds the maximum allowed size."
    INTERNAL = (
        "An unexpected error occurred. Please contact support if this issue persists."
    )
    UPSTREAM = "The service is temporarily unavailable. Please try again later."
    NOT_PROCESSED = (
        "Your request could not be processed. "
        "Please contact support if this issue persists."
    )


class Verdict(StrEnum):
    """Outcome of an origin check."""

    QUALIFIES = "QUALIFIES"
    DOES_NOT_QUALIFY = "DOES_NOT_QUALIFY"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class HsSource(StrEnum):
    """Where a confirmed HS code came from."""

    AI_SUGGESTION = "ai_suggestion"
    MANUAL = "manual"
    EXPORTER_DECLARED = "exporter_declared"


class EvidenceStatus(StrEnum):
    """Supplier origin declaration status for a BOM line."""

    NONE = "none"
    REQUESTED = "requested"
    RECEIVED = "received"


class AuditEventType(StrEnum):
    """Append-only audit trail event types."""

    PRODUCT_CREATED = "product_created"
    PRODUCT_UPDATED = "product_updated"
    BOM_REPLACED = "bom_replaced"
    HS_SUGGESTED = "hs_suggested"
    HS_CONFIRMED = "hs_confirmed"
    ASSESSMENT_CREATED = "assessment_created"


class WorksheetFormat(StrEnum):
    """Download formats for the origin worksheet."""

    JSON = "json"
    PDF = "pdf"


class Limits:
    """Bounds shared by request models and services."""

    DESCRIPTION_MAX = 500
    NAME_MAX = 200
    MATERIAL_MAX = 200
    SUPPLIER_MAX = 200
    QUESTION_MAX = 1000
    BOM_MAX_LINES = 500
    PAGE_SIZE_DEFAULT = 50
    PAGE_SIZE_MAX = 100
    HS_SUGGESTIONS = 3
    ASK_PASSAGES = 4
    MONEY_MAX_DIGITS = 14


BOM_COLUMNS: tuple[str, ...] = (
    "material",
    "hs_code",
    "quantity",
    "value_inr",
    "origin_country",
    "supplier",
    "origin_evidence",
    "declaration_expiry",
)
ALLOWED_BOM_CONTENT_TYPES = frozenset(
    {
        "text/csv",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/octet-stream",
    }
)
ALLOWED_EXTRACT_CONTENT_TYPES = frozenset(
    {"application/pdf", "image/png", "image/jpeg", "image/webp"}
)
