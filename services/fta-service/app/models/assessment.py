"""Assessment record: immutable once written, and the shape the API returns."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.constants import Verdict

OutcomeText = Literal["PASS", "FAIL", "UNKNOWN"]


class _View(BaseModel):
    model_config = ConfigDict(extra="ignore")


class RuleSource(_View):
    """Where the rule text comes from in the agreement."""

    document: str = Field(description="Agreement document", examples=["India-UK CETA"])
    annex: str = Field(
        description="Annex or article", examples=["Annex 3B, Chapter 62"]
    )
    page: int | None = Field(default=None, description="Page number, when known")
    note: str | None = Field(default=None, description="Verification note")


class RuleView(_View):
    """A product-specific rule: text, machine-readable criteria and source (FR-4)."""

    rule_id: str = Field(description="Rule id", examples=["UKCETA-62-01"])
    agreement: str = Field(description="Agreement id", examples=["uk-ceta"])
    hs_from: str = Field(description="First HS code covered", examples=["6201"])
    hs_to: str = Field(description="Last HS code covered", examples=["6217"])
    text: str = Field(description="Rule text as written in the agreement")
    criteria_label: str = Field(
        description="Compact form", examples=["CTH or RVC >= 50%"]
    )
    criteria: dict[str, Any] = Field(description="Machine-readable criteria tree")
    source: RuleSource
    rules_version: str = Field(description="Rules data version", examples=["2026.11"])
    is_verified: bool = Field(description="Whether a second person checked the rule")
    verification_note: str = Field(description="Status of the rules data")


class ProductSnapshot(_View):
    """The product exactly as assessed."""

    name: str
    description: str
    hs6: str
    fob_inr: Decimal
    ex_works_inr: Decimal
    destination: str
    agreement: str


class MaterialRow(_View):
    """One material's result, as shown in the materials table."""

    line_no: int
    material: str
    hs6: str | None
    quantity: str
    value_inr: Decimal
    origin_country: str | None
    supplier: str | None
    is_originating: bool
    origin_reason: str
    shift: OutcomeText | None = Field(description="Tariff-shift result, if tested")
    shift_detail: str | None


class ValueContentView(_View):
    """The value-content working: (FOB - VNM) / FOB x 100."""

    fob_inr: Decimal
    vnm_inr: Decimal
    rvc_percent: Decimal = Field(description="Rounded to two places for display")
    min_percent: Decimal | None = Field(description="Threshold, when the rule has one")
    is_met: bool | None
    formula: str


class CriterionNode(_View):
    """One node of the evaluated criteria tree."""

    kind: str
    label: str
    outcome: OutcomeText
    lines: list[str]
    children: list[CriterionNode] = []


class Assessment(_View):
    """A stored origin assessment with its full trace (FR-5, FR-6, FR-8)."""

    assessment_id: str
    exporter_id: str
    product_id: str
    created_at: datetime
    created_by: str
    as_of: date
    verdict: Verdict
    explanation: str
    what_would_change: list[str]
    product: ProductSnapshot
    rule: RuleView
    materials: list[MaterialRow]
    value_content: ValueContentView
    criteria: CriterionNode
    trace: list[str]
    tolerance_percent: Decimal
    rules_version: str
    rules_verified: bool
    engine_version: str
    disclaimer: str
