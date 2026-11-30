"""Turn engine inputs and results into the stored, immutable Assessment record."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from app.constants import DISCLAIMER
from app.engine.types import (
    CriterionResult,
    EngineInput,
    EngineResult,
    MaterialInput,
    MaterialResult,
    ProductInput,
    ValueContentWorking,
)
from app.helpers.money import paise_to_rupees
from app.models.assessment import (
    Assessment,
    CriterionNode,
    MaterialRow,
    ProductSnapshot,
    RuleView,
    ValueContentView,
)
from app.models.domain import BomLine, Product
from app.rules.rule_book import AgreementRules
from app.rules.schema import ProductRule

_TWO_PLACES = Decimal("0.01")


@dataclass(frozen=True)
class AssessmentHeader:
    """Identity and provenance of a new assessment."""

    assessment_id: str
    exporter_id: str
    created_at: datetime
    created_by: str


def build_engine_input(
    product: Product,
    lines: list[BomLine],
    rule: ProductRule,
    agreement: AgreementRules,
    as_of: date,
) -> EngineInput:
    """Build the engine's input from stored records.

    Args:
        product: Product with a confirmed HS code.
        lines: Its BOM.
        rule: The applicable rule.
        agreement: The agreement's parameters.
        as_of: Assessment date.

    Returns:
        Engine input.
    """
    materials = tuple(
        MaterialInput(
            line_no=line.line_no,
            material=line.material,
            hs6=line.hs6,
            value_paise=line.value_paise,
            origin_country=line.origin_country,
            evidence=line.evidence,
            declaration_expiry=line.declaration_expiry,
        )
        for line in lines
    )
    product_input = ProductInput(
        product.description, str(product.confirmed_hs6), product.fob_paise
    )
    return EngineInput(product_input, materials, rule, agreement.params, as_of)


def build_assessment(
    header: AssessmentHeader,
    product: Product,
    lines: list[BomLine],
    rule_view: RuleView,
    run: tuple[EngineInput, EngineResult],
) -> Assessment:
    """Assemble the record from a finished engine run.

    Args:
        header: Ids and provenance.
        product: The product as assessed.
        lines: The BOM as assessed.
        rule_view: The rule as applied.
        run: Engine input and result.

    Returns:
        The assessment.
    """
    engine_input, result = run
    by_line = {line.line_no: line for line in lines}
    return Assessment(
        assessment_id=header.assessment_id,
        exporter_id=header.exporter_id,
        product_id=product.product_id,
        created_at=header.created_at,
        created_by=header.created_by,
        as_of=engine_input.as_of,
        verdict=result.verdict,
        explanation=result.explanation,
        what_would_change=list(result.what_would_change),
        product=_snapshot(product),
        rule=rule_view,
        materials=[
            _material_row(m, by_line[m.status.material.line_no])
            for m in result.materials
        ],
        value_content=_value_content(result.value_content),
        criteria=_node(result.criteria),
        trace=list(result.trace),
        tolerance_percent=engine_input.params.tolerance_percent,
        rules_version=engine_input.params.rules_version,
        rules_verified=engine_input.params.verified,
        engine_version=result.engine_version,
        disclaimer=DISCLAIMER,
    )


def _snapshot(product: Product) -> ProductSnapshot:
    return ProductSnapshot(
        name=product.name,
        description=product.description,
        hs6=str(product.confirmed_hs6),
        fob_inr=paise_to_rupees(product.fob_paise),
        ex_works_inr=paise_to_rupees(product.ex_works_paise),
        destination=product.destination,
        agreement=product.agreement,
    )


def _material_row(result: MaterialResult, line: BomLine) -> MaterialRow:
    status = result.status
    return MaterialRow(
        line_no=line.line_no,
        material=line.material,
        hs6=line.hs6,
        quantity=line.quantity,
        value_inr=paise_to_rupees(line.value_paise),
        origin_country=line.origin_country,
        supplier=line.supplier,
        is_originating=status.is_originating,
        origin_reason=status.reason,
        shift=result.shift.value if result.shift else None,
        shift_detail=result.shift_detail,
    )


def _value_content(working: ValueContentWorking) -> ValueContentView:
    return ValueContentView(
        fob_inr=paise_to_rupees(working.fob_paise),
        vnm_inr=paise_to_rupees(working.vnm_paise),
        rvc_percent=working.rvc_percent.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP),
        min_percent=working.min_percent,
        is_met=None if working.outcome is None else working.outcome.value == "PASS",
        formula=working.formula,
    )


def _node(result: CriterionResult) -> CriterionNode:
    return CriterionNode(
        kind=result.kind,
        label=result.label,
        outcome=result.outcome.value,
        lines=list(result.lines),
        children=[_node(child) for child in result.children],
    )
