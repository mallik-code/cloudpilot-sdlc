"""Engine inputs and outputs. Plain frozen dataclasses: no I/O, no framework types."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.constants import EvidenceStatus, Verdict
from app.rules.schema import AgreementParams, ProductRule


class Outcome(StrEnum):
    """Three-valued result of one criterion."""

    PASS = "PASS"  # noqa: S105 - an outcome, not a password
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class MaterialInput:
    """One BOM line as the engine sees it. Money is whole paise."""

    line_no: int
    material: str
    hs6: str | None
    value_paise: int
    origin_country: str | None
    evidence: EvidenceStatus
    declaration_expiry: date | None = None


@dataclass(frozen=True)
class ProductInput:
    """The exported product. `hs6` is the human-confirmed code."""

    description: str
    hs6: str
    fob_paise: int


@dataclass(frozen=True)
class EngineInput:
    """Everything one assessment depends on. Same input, same result."""

    product: ProductInput
    materials: tuple[MaterialInput, ...]
    rule: ProductRule
    params: AgreementParams
    as_of: date


@dataclass(frozen=True)
class MaterialStatus:
    """Originating status of one material, with the reason."""

    material: MaterialInput
    is_originating: bool
    reason: str
    is_curable: bool  # non-originating only for missing or expired evidence


@dataclass(frozen=True)
class ShiftCheck:
    """Tariff-shift result for one non-originating material."""

    line_no: int
    outcome: Outcome
    detail: str
    is_excepted: bool = False


@dataclass(frozen=True)
class ValueContentWorking:
    """The value-content calculation, shown in full on the worksheet."""

    fob_paise: int
    vnm_paise: int
    rvc_percent: Decimal
    min_percent: Decimal | None
    outcome: Outcome | None
    formula: str


@dataclass(frozen=True)
class CriterionResult:
    """Result of one node of the rule's criteria tree."""

    kind: str
    label: str
    outcome: Outcome
    lines: tuple[str, ...] = ()
    children: tuple[CriterionResult, ...] = ()
    shift_checks: tuple[ShiftCheck, ...] = ()
    tolerance_used_paise: int = 0
    value_content: ValueContentWorking | None = None
    min_percent: Decimal | None = None


@dataclass(frozen=True)
class MaterialResult:
    """One row of the materials table."""

    status: MaterialStatus
    shift: Outcome | None
    shift_detail: str | None


@dataclass(frozen=True)
class EngineResult:
    """Verdict plus the full working behind it."""

    verdict: Verdict
    criteria: CriterionResult
    materials: tuple[MaterialResult, ...]
    value_content: ValueContentWorking
    trace: tuple[str, ...]
    explanation: str
    what_would_change: tuple[str, ...]
    engine_version: str
    notes: tuple[str, ...] = field(default=())
