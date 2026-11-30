"""Domain records as persisted. Money is stored in whole paise."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.constants import (
    AGREEMENT_UK_CETA,
    CURRENCY_INR,
    DESTINATION_UK,
    AuditEventType,
    EvidenceStatus,
    HsSource,
    Verdict,
)


class _Record(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ExporterContext(BaseModel):
    """The signed-in caller, derived only from a verified ID token."""

    model_config = ConfigDict(frozen=True)

    exporter_id: str
    email: str | None = None


class Exporter(_Record):
    """An exporter account: one per signed-in user."""

    exporter_id: str
    name: str = ""
    iec: str | None = None
    created_at: datetime
    updated_at: datetime


class Product(_Record):
    """A product the exporter wants to check."""

    product_id: str
    exporter_id: str
    name: str
    description: str
    declared_hs6: str | None = None
    confirmed_hs6: str | None = None
    hs_source: HsSource | None = None
    hs_confirmed_by: str | None = None
    hs_confirmed_at: datetime | None = None
    hs_suggestion_id: str | None = None
    fob_paise: int
    ex_works_paise: int
    currency: str = CURRENCY_INR
    destination: str = DESTINATION_UK
    agreement: str = AGREEMENT_UK_CETA
    bom_line_count: int = 0
    bom_updated_at: datetime | None = None
    latest_assessment_id: str | None = None
    latest_verdict: Verdict | None = None
    last_checked_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None


class BomLine(_Record):
    """One material in a product's bill of materials."""

    line_no: int = Field(ge=1)
    material: str
    hs6: str | None = None
    quantity: str
    value_paise: int
    origin_country: str | None = None
    supplier: str | None = None
    evidence: EvidenceStatus = EvidenceStatus.NONE
    declaration_expiry: date | None = None


class HsCandidate(_Record):
    """One HS code suggested by the model, after validation."""

    code: str
    description: str
    confidence: float
    reason: str


class HsSuggestion(_Record):
    """A stored suggestion and, separately, the human's choice (FR-3)."""

    suggestion_id: str
    exporter_id: str
    product_id: str | None = None
    input_text: str
    candidates: list[HsCandidate]
    dropped_codes: list[str] = []
    model_id: str
    prompt_version: str
    chosen_code: str | None = None
    chosen_by: str | None = None
    chosen_at: datetime | None = None
    created_at: datetime


class AuditEvent(_Record):
    """Append-only audit trail entry (FR-8). Holds no prices or supplier names."""

    event_id: str
    exporter_id: str
    product_id: str
    event_type: AuditEventType
    actor: str
    at: datetime
    summary: str
    details: dict[str, Any] = {}


class IdempotencyRecord(_Record):
    """Maps an Idempotency-Key to the assessment it created."""

    key: str
    exporter_id: str
    assessment_id: str
    created_at: datetime


class AiCallRecord(_Record):
    """One model call: what was asked (hashed) and what came back."""

    call_id: str
    exporter_id: str
    purpose: str
    model_id: str
    prompt_version: str
    input_sha256: str
    output: dict[str, Any]
    duration_ms: int
    at: datetime
