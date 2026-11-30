"""Request and response models for the v1 API (the OpenAPI contract)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from app.constants import EvidenceStatus, HsSource, Limits, Verdict
from app.models.common import CountryCode, Hs6, Money, StrictRequestModel

NextStep = Literal["bom", "hs", "check", "done"]
Name = Annotated[str, Field(min_length=1, max_length=Limits.NAME_MAX)]
Description = Annotated[str, Field(min_length=3, max_length=Limits.DESCRIPTION_MAX)]
Iec = Annotated[
    str,
    Field(
        pattern=r"^[A-Z0-9]{10}$",
        description="Importer-Exporter Code (10 characters)",
        examples=["ABCDE1234F"],
    ),
]


# ---------------------------------------------------------------- exporter
class ExporterView(BaseModel):
    """The signed-in exporter's profile."""

    exporter_id: str = Field(description="Exporter id (from the sign-in token)")
    name: str = Field(description="Business name", examples=["Asha Garments"])
    iec: str | None = Field(
        description="Importer-Exporter Code", examples=["ABCDE1234F"]
    )
    email: str | None = Field(description="Sign-in email")


class UpdateExporterRequest(StrictRequestModel):
    """Change the exporter's profile. Send only the fields to change."""

    name: Name | None = None
    iec: Iec | None = None


# ---------------------------------------------------------------- products
class CreateProductRequest(StrictRequestModel):
    """Create a product (FR-1). Destination is fixed to the UK for the PoC."""

    name: Name = Field(
        description="Short product name", examples=["Men's cotton trousers"]
    )
    description: Description = Field(
        description="What the product is, what it is made of, how it is used",
        examples=["Men's woven cotton trousers, 98% cotton, with zip and buttons"],
    )
    declared_hs6: Hs6 | None = Field(
        default=None, description="Exporter's HS code, if already known"
    )
    fob_inr: Money = Field(description="Free-on-board value per unit (INR)")
    ex_works_inr: Money = Field(description="Ex-works value per unit (INR)")
    destination: Literal["GB"] = Field(default="GB", description="Destination country")

    @model_validator(mode="after")
    def _ex_works_within_fob(self) -> CreateProductRequest:
        if self.ex_works_inr > self.fob_inr:
            raise PydanticCustomError(
                "RANGE",
                "must not be more than fob_inr",
                {"field": "ex_works_inr"},
            )
        return self


class UpdateProductRequest(StrictRequestModel):
    """Change a product. Send only the fields to change."""

    name: Name | None = None
    description: Description | None = None
    declared_hs6: Hs6 | None = None
    fob_inr: Money | None = None
    ex_works_inr: Money | None = None


class ProductView(BaseModel):
    """A product with its progress through the six steps."""

    product_id: str = Field(description="Product id (UUID)")
    name: str
    description: str
    declared_hs6: str | None = Field(description="Exporter's own HS code, if given")
    confirmed_hs6: str | None = Field(description="HS code confirmed by a person")
    hs_source: HsSource | None = Field(description="Where the confirmed code came from")
    hs_confirmed_by: str | None = Field(description="Who confirmed the HS code")
    hs_confirmed_at: datetime | None
    fob_inr: Decimal
    ex_works_inr: Decimal
    currency: str = Field(examples=["INR"])
    destination: str = Field(examples=["GB"])
    agreement: str = Field(examples=["uk-ceta"])
    bom_line_count: int
    bom_updated_at: datetime | None
    latest_verdict: Verdict | None
    latest_assessment_id: str | None
    last_checked_at: datetime | None
    created_at: datetime
    updated_at: datetime
    next_step: NextStep = Field(description="The first step not yet complete")


# ---------------------------------------------------------------- bill of materials
class BomLineInput(StrictRequestModel):
    """One material, as entered or confirmed by the exporter (FR-2)."""

    material: str = Field(min_length=1, max_length=Limits.MATERIAL_MAX)
    hs_code: Hs6 | None = None
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=4, examples=["1.5"])
    value_inr: Money
    origin_country: CountryCode | None = None
    supplier: str | None = Field(default=None, max_length=Limits.SUPPLIER_MAX)
    origin_evidence: EvidenceStatus = EvidenceStatus.NONE
    declaration_expiry: date | None = None


class ReplaceBomRequest(StrictRequestModel):
    """Replace the whole bill of materials with these lines."""

    lines: list[BomLineInput] = Field(min_length=1, max_length=Limits.BOM_MAX_LINES)


class BomLineView(BaseModel):
    """One stored or parsed BOM line."""

    line_no: int
    material: str
    hs6: str | None
    quantity: str
    value_inr: Decimal
    origin_country: str | None
    supplier: str | None
    origin_evidence: EvidenceStatus
    declaration_expiry: date | None


class BomRowError(BaseModel):
    """A problem with one cell of an uploaded BOM file."""

    row: int = Field(description="Data row number, starting at 1", examples=[7])
    column: str = Field(description="Column name", examples=["hs_code"])
    code: str = Field(description="Error code", examples=["FORMAT"])
    message: str = Field(
        description="What to fix",
        examples=["Row 7: HS code '6203' must have 6 digits, for example 620342."],
    )


class BomView(BaseModel):
    """The product's current bill of materials."""

    lines: list[BomLineView]
    updated_at: datetime | None
    total_value_inr: Decimal


class BomUploadResult(BaseModel):
    """Result of parsing (and, unless a dry run, saving) a BOM file."""

    is_saved: bool = Field(description="True when the BOM replaced the stored one")
    row_count: int
    rows: list[BomLineView] = Field(description="Rows that parsed cleanly")
    errors: list[BomRowError] = Field(description="Row-level problems to fix")


# ---------------------------------------------------------------- HS classification
class ClassifyRequest(StrictRequestModel):
    """Ask for HS6 suggestions for a description (FR-3)."""

    description: Description
    product_id: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f-]{36}$",
        description="Product the suggestion is for, if any",
    )


class HsCandidateView(BaseModel):
    """One suggested code. Never pre-selected; a person must choose."""

    code: str = Field(examples=["620342"])
    description: str = Field(description="Official HS description")
    confidence: float = Field(ge=0, le=1)
    reason: str = Field(description="One-line reason from the model")
    is_low_confidence: bool


class ClassifyResponse(BaseModel):
    """HS suggestions, stored separately from any human choice."""

    suggestion_id: str
    candidates: list[HsCandidateView]
    threshold: float = Field(description="Below this, ask an expert")
    is_low_confidence: bool = Field(
        description="True when no candidate reaches the threshold"
    )
    label: str = Field(examples=["Suggested by AI, please check"])
    model_id: str
    prompt_version: str


class ConfirmHsRequest(StrictRequestModel):
    """Record the HS code a person chose (FR-3, FR-8)."""

    hs6: Hs6
    source: Literal["ai_suggestion", "manual"]
    suggestion_id: str | None = Field(default=None, pattern=r"^[0-9a-f-]{36}$")

    @model_validator(mode="after")
    def _suggestion_needed(self) -> ConfirmHsRequest:
        if self.source == "ai_suggestion" and self.suggestion_id is None:
            raise PydanticCustomError(
                "REQUIRED",
                "is required when source is ai_suggestion",
                {"field": "suggestion_id"},
            )
        return self


# ---------------------------------------------------------------- assessments
class AssessmentSummary(BaseModel):
    """One row of a product's assessment history (UI-11)."""

    assessment_id: str
    created_at: datetime
    verdict: Verdict
    rule_id: str
    rules_version: str
    rules_verified: bool
    engine_version: str


class DgftExporter(BaseModel):
    """Exporter block of the DGFT hand-off."""

    name: str
    iec: str | None


class DgftProduct(BaseModel):
    """Product block of the DGFT hand-off."""

    description: str
    hs6: str
    fob_inr: Decimal


class DgftPayload(BaseModel):
    """Fields for a certificate-of-origin application (FR-10). Never submitted."""

    schema_version: str = Field(examples=["fta-dgft-handoff/1"])
    status: Literal["DRAFT_NOT_SUBMITTED"]
    agreement: str
    destination_country: str
    exporter: DgftExporter
    product: DgftProduct
    origin_criterion: str
    rule_id: str
    verdict: Verdict
    assessment_id: str
    assessed_at: datetime
    rules_version: str
    engine_version: str
    disclaimer: str


# ---------------------------------------------------------------- extraction and Q&A
class ExtractedValueView(BaseModel):
    """A value read from a document, with its page. Needs confirmation."""

    value: str | None
    page: int | None


class ExtractedLineView(BaseModel):
    """A candidate BOM line read from a document (FR-11)."""

    material: ExtractedValueView
    hs_code: ExtractedValueView
    quantity: ExtractedValueView
    value_inr: ExtractedValueView
    origin_country: ExtractedValueView
    supplier: ExtractedValueView


class ExtractResponse(BaseModel):
    """Fields read from an invoice or declaration. Nothing is saved."""

    document_type: str
    lines: list[ExtractedLineView]
    notes: list[str]
    requires_confirmation: Literal[True] = True
    model_id: str
    prompt_version: str


class AskRequest(StrictRequestModel):
    """A question about the agreement's rules of origin (FR-12)."""

    question: str = Field(min_length=5, max_length=Limits.QUESTION_MAX)


class Citation(BaseModel):
    """A passage the answer relies on."""

    number: int = Field(description="Citation number used in the answer", examples=[1])
    passage_id: str
    title: str
    citation: str
    text: str


class AskResponse(BaseModel):
    """An answer drawn only from the agreement passages, or a refusal."""

    answer: str
    is_found: bool
    citations: list[Citation]
    model_id: str
    prompt_version: str


class AuditEventView(BaseModel):
    """One audit trail entry."""

    event_id: str
    event_type: str
    actor: str
    at: datetime
    summary: str
