"""Evaluate a rule's criteria tree against classified materials (pure functions)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.engine.formatting import (
    format_hs,
    format_inr,
    format_percent,
    format_threshold,
    hs_level_name,
)
from app.engine.materials import describe_material
from app.engine.types import (
    CriterionResult,
    MaterialStatus,
    Outcome,
    ShiftCheck,
    ValueContentWorking,
)
from app.rules.schema import (
    AgreementParams,
    AllOf,
    AnyOf,
    Criterion,
    TariffShift,
    ValueContent,
    WhollyObtained,
)

SHIFT_LEVELS = {"CC": 2, "CTH": 4, "CTSH": 6}
HUNDRED = Decimal(100)


@dataclass(frozen=True)
class EvalContext:
    """Inputs shared by every criterion evaluation."""

    product_hs6: str
    fob_paise: int
    statuses: tuple[MaterialStatus, ...]
    params: AgreementParams

    @property
    def non_originating(self) -> tuple[MaterialStatus, ...]:
        """Materials that do not count as originating."""
        return tuple(s for s in self.statuses if not s.is_originating)

    @property
    def vnm_paise(self) -> int:
        """Value of non-originating materials, in paise."""
        return sum(s.material.value_paise for s in self.non_originating)


def criterion_label(criterion: Criterion) -> str:
    """Return a compact label such as ``CTH except from 52.08 or RVC >= 50%``.

    Args:
        criterion: A criteria node.

    Returns:
        Readable label.
    """
    if isinstance(criterion, TariffShift):
        if not criterion.except_from:
            return criterion.type
        excepted = ", ".join(format_hs(code) for code in criterion.except_from)
        return f"{criterion.type} except from {excepted}"
    if isinstance(criterion, ValueContent):
        return f"RVC >= {format_threshold(criterion.min_percent)}"
    if isinstance(criterion, AnyOf | AllOf):
        joiner = " or " if isinstance(criterion, AnyOf) else " and "
        return joiner.join(f"({criterion_label(c)})" for c in criterion.criteria)
    return "Wholly obtained"


def evaluate(criterion: Criterion, ctx: EvalContext) -> CriterionResult:
    """Evaluate one criteria node.

    Args:
        criterion: The node to evaluate.
        ctx: Classified materials and agreement parameters.

    Returns:
        The node's three-valued outcome with trace lines.
    """
    if isinstance(criterion, TariffShift):
        return _evaluate_shift(criterion, ctx)
    if isinstance(criterion, ValueContent):
        return _evaluate_rvc(criterion, ctx)
    if isinstance(criterion, AnyOf | AllOf):
        return _evaluate_combination(criterion, ctx)
    if isinstance(criterion, WhollyObtained):
        return _evaluate_wholly_obtained(ctx)
    raise TypeError("unsupported criterion")


def compute_value_content(
    ctx: EvalContext, min_percent: Decimal | None
) -> ValueContentWorking:
    """Compute RVC = (FOB - VNM) / FOB x 100 exactly; round only for display.

    Args:
        ctx: Evaluation context.
        min_percent: Threshold to test against, or None to only report.

    Returns:
        The full working.
    """
    fob, vnm = ctx.fob_paise, ctx.vnm_paise
    rvc = (Decimal(fob - vnm) * HUNDRED) / Decimal(fob)
    outcome = None
    if min_percent is not None:
        is_met = (fob - vnm) * HUNDRED >= min_percent * fob
        outcome = Outcome.PASS if is_met else Outcome.FAIL
    return ValueContentWorking(
        fob_paise=fob,
        vnm_paise=vnm,
        rvc_percent=rvc,
        min_percent=min_percent,
        outcome=outcome,
        formula=ctx.params.rvc_formula,
    )


def _evaluate_wholly_obtained(ctx: EvalContext) -> CriterionResult:
    failing = ctx.non_originating
    outcome = Outcome.FAIL if failing else Outcome.PASS
    lines = tuple(
        f"{describe_material(s.material)}, non-originating ({s.reason}) "
        "-> not wholly obtained"
        for s in failing
    ) or ("all materials originating -> wholly obtained",)
    return CriterionResult("WO", "Wholly obtained", outcome, lines)


def _check_shift(
    status: MaterialStatus, criterion: TariffShift, product_hs6: str
) -> ShiftCheck:
    material = status.material
    level = SHIFT_LEVELS[criterion.type]
    name = hs_level_name(level)
    prefix = f"{describe_material(material)}, non-originating ({status.reason})"
    if material.hs6 is None:
        detail = f"{prefix} -> HS code missing, shift cannot be tested"
        return ShiftCheck(material.line_no, Outcome.UNKNOWN, detail)
    excluded = next(
        (c for c in criterion.except_from if material.hs6.startswith(c)), None
    )
    if excluded is not None:
        detail = (
            f"{prefix}, from excluded {hs_level_name(len(excluded))} "
            f"{format_hs(excluded)} -> shift not satisfied"
        )
        return ShiftCheck(material.line_no, Outcome.FAIL, detail, is_excepted=True)
    own, target = format_hs(material.hs6[:level]), format_hs(product_hs6[:level])
    if material.hs6[:level] == product_hs6[:level]:
        detail = f"{prefix}, {name} {own} = product {name} {target} -> no shift"
        return ShiftCheck(material.line_no, Outcome.FAIL, detail)
    detail = f"{prefix}, {name} {own} != product {name} {target} -> shift satisfied"
    return ShiftCheck(material.line_no, Outcome.PASS, detail)


def _evaluate_shift(criterion: TariffShift, ctx: EvalContext) -> CriterionResult:
    checks = tuple(
        _check_shift(s, criterion, ctx.product_hs6) for s in ctx.non_originating
    )
    label = criterion_label(criterion)
    failing = [c for c in checks if c.outcome is Outcome.FAIL]
    has_unknown = any(c.outcome is Outcome.UNKNOWN for c in checks)
    lines = [c.detail for c in checks] or ["no non-originating materials -> satisfied"]
    tolerance_used = 0
    if failing:
        tolerable, failed_value, line = _apply_tolerance(failing, ctx)
        lines.append(line)
        if not tolerable:
            return CriterionResult(
                criterion.type, label, Outcome.FAIL, tuple(lines), shift_checks=checks
            )
        tolerance_used = failed_value
    outcome = Outcome.UNKNOWN if has_unknown else Outcome.PASS
    return CriterionResult(
        criterion.type,
        label,
        outcome,
        tuple(lines),
        shift_checks=checks,
        tolerance_used_paise=tolerance_used,
    )


def _apply_tolerance(
    failing: list[ShiftCheck], ctx: EvalContext
) -> tuple[bool, int, str]:
    params = ctx.params
    values = {s.material.line_no: s.material.value_paise for s in ctx.statuses}
    failed_value = sum(values[c.line_no] for c in failing)
    tolerance = format_threshold(params.tolerance_percent)
    blocked = any(c.is_excepted for c in failing) and (
        not params.tolerance_applies_to_excepted_materials
    )
    if blocked:
        return False, failed_value, "excluded materials cannot use the tolerance"
    within = failed_value * HUNDRED <= params.tolerance_percent * ctx.fob_paise
    share = format_percent(Decimal(failed_value) * HUNDRED / Decimal(ctx.fob_paise))
    verdict = "tolerance applied" if within else "exceeds tolerance"
    line = (
        f"materials failing the shift total {format_inr(failed_value)} = {share} "
        f"of FOB vs tolerance {tolerance} -> {verdict}"
    )
    return within, failed_value, line


def _evaluate_rvc(criterion: ValueContent, ctx: EvalContext) -> CriterionResult:
    working = compute_value_content(ctx, criterion.min_percent)
    outcome = working.outcome or Outcome.FAIL
    comparison = ">=" if outcome is Outcome.PASS else "<"
    result = "satisfied" if outcome is Outcome.PASS else "not satisfied"
    line = (
        f"value content: (FOB {format_inr(working.fob_paise)} - VNM "
        f"{format_inr(working.vnm_paise)}) / FOB x 100 = "
        f"{format_percent(working.rvc_percent)} {comparison} "
        f"{format_threshold(criterion.min_percent)} -> {result}"
    )
    return CriterionResult(
        "RVC",
        criterion_label(criterion),
        outcome,
        (line,),
        value_content=working,
        min_percent=criterion.min_percent,
    )


def _combine(outcomes: list[Outcome], is_any: bool) -> Outcome:
    decisive = Outcome.PASS if is_any else Outcome.FAIL
    if decisive in outcomes:
        return decisive
    if Outcome.UNKNOWN in outcomes:
        return Outcome.UNKNOWN
    return Outcome.FAIL if is_any else Outcome.PASS


def _evaluate_combination(
    criterion: AnyOf | AllOf, ctx: EvalContext
) -> CriterionResult:
    children = tuple(evaluate(child, ctx) for child in criterion.criteria)
    is_any = isinstance(criterion, AnyOf)
    outcome = _combine([c.outcome for c in children], is_any)
    word = "any" if is_any else "all"
    summary = ", ".join(f"{c.kind} {c.outcome.lower()}" for c in children)
    line = f"{word} of [{summary}] -> {outcome.lower()}"
    return CriterionResult(
        criterion.type, criterion_label(criterion), outcome, (line,), children=children
    )
