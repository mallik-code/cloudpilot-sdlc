"""Run one origin assessment: the only entry point into the engine."""

from __future__ import annotations

from app.constants import ENGINE_VERSION, Verdict
from app.engine.criteria import (
    EvalContext,
    compute_value_content,
    criterion_label,
    evaluate,
)
from app.engine.explain import explain, iter_leaves, what_would_change
from app.engine.formatting import format_hs, format_inr
from app.engine.materials import assume_evidence, classify_material, describe_material
from app.engine.types import (
    CriterionResult,
    EngineInput,
    EngineResult,
    MaterialResult,
    MaterialStatus,
    Outcome,
)


def assess(engine_input: EngineInput) -> EngineResult:
    """Decide whether the product qualifies under its product-specific rule.

    Deterministic and pure: no network, clock or model calls. The same input
    and rules version always produce the same result.

    Args:
        engine_input: Product, BOM, rule, agreement parameters and as-of date.

    Returns:
        The verdict with materials table, value-content working and trace.
    """
    params = engine_input.params
    statuses = tuple(
        classify_material(m, params.cumulation_parties, engine_input.as_of)
        for m in engine_input.materials
    )
    ctx = EvalContext(
        engine_input.product.hs6, engine_input.product.fob_paise, statuses, params
    )
    result = evaluate(engine_input.rule.criteria, ctx)
    verdict = _decide(result, ctx, engine_input)
    min_percent = next(
        (leaf.min_percent for leaf in iter_leaves(result) if leaf.min_percent), None
    )
    return EngineResult(
        verdict=verdict,
        criteria=result,
        materials=_material_rows(statuses, result),
        value_content=compute_value_content(ctx, min_percent),
        trace=_trace(engine_input, statuses, result, verdict),
        explanation=explain(verdict, result, ctx),
        what_would_change=what_would_change(verdict, result, ctx),
        engine_version=ENGINE_VERSION,
    )


def _decide(
    result: CriterionResult, ctx: EvalContext, engine_input: EngineInput
) -> Verdict:
    if result.outcome is Outcome.PASS:
        return Verdict.QUALIFIES
    if result.outcome is Outcome.UNKNOWN:
        return Verdict.INSUFFICIENT_EVIDENCE
    if not any(s.is_curable for s in ctx.statuses):
        return Verdict.DOES_NOT_QUALIFY
    optimistic = EvalContext(
        ctx.product_hs6,
        ctx.fob_paise,
        tuple(assume_evidence(s) for s in ctx.statuses),
        ctx.params,
    )
    with_evidence = evaluate(engine_input.rule.criteria, optimistic)
    if with_evidence.outcome is Outcome.FAIL:
        return Verdict.DOES_NOT_QUALIFY
    return Verdict.INSUFFICIENT_EVIDENCE


def _material_rows(
    statuses: tuple[MaterialStatus, ...], result: CriterionResult
) -> tuple[MaterialResult, ...]:
    first_shift = next(
        (leaf for leaf in iter_leaves(result) if leaf.shift_checks), None
    )
    checks = {c.line_no: c for c in first_shift.shift_checks} if first_shift else {}
    rows = []
    for status in statuses:
        check = checks.get(status.material.line_no)
        rows.append(
            MaterialResult(
                status=status,
                shift=check.outcome if check else None,
                shift_detail=check.detail if check else None,
            )
        )
    return tuple(rows)


def _trace(
    engine_input: EngineInput,
    statuses: tuple[MaterialStatus, ...],
    result: CriterionResult,
    verdict: Verdict,
) -> tuple[str, ...]:
    rule, product = engine_input.rule, engine_input.product
    lines = [
        f"product HS {format_hs(product.hs6)}, FOB {format_inr(product.fob_paise)}",
        f"rule {rule.id} (rules {engine_input.params.rules_version}): "
        f"{criterion_label(rule.criteria)}",
    ]
    for status in statuses:
        state = "originating" if status.is_originating else "non-originating"
        lines.append(
            f"{describe_material(status.material)}: {status.reason} -> {state}"
        )
    lines.extend(_criterion_lines(result))
    lines.append(f"verdict: {verdict.value}")
    return tuple(lines)


def _criterion_lines(result: CriterionResult) -> list[str]:
    lines: list[str] = []
    for child in result.children:
        lines.extend(_criterion_lines(child))
    lines.extend(result.lines)
    return lines
