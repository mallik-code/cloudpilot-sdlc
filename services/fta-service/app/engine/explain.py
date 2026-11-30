"""Plain-English explanation and 'what would change the result' (FR-6)."""

from __future__ import annotations

from collections.abc import Iterator
from decimal import ROUND_FLOOR, Decimal

from app.constants import Verdict
from app.engine.criteria import HUNDRED, EvalContext
from app.engine.formatting import format_inr, format_percent, format_threshold
from app.engine.types import CriterionResult, MaterialStatus, Outcome

_PARTIES_TEXT = "India or the UK"


def iter_leaves(result: CriterionResult) -> Iterator[CriterionResult]:
    """Yield leaf criteria (WO, shift, RVC) depth first.

    Args:
        result: Root of an evaluated criteria tree.

    Yields:
        Each leaf result.
    """
    if not result.children:
        yield result
        return
    for child in result.children:
        yield from iter_leaves(child)


def explain(verdict: Verdict, result: CriterionResult, ctx: EvalContext) -> str:
    """Summarise why the verdict came out as it did.

    Args:
        verdict: Final verdict.
        result: Evaluated criteria tree.
        ctx: Evaluation context (conservative statuses).

    Returns:
        One or two sentences in plain English.
    """
    if verdict is Verdict.QUALIFIES:
        passing = [
            leaf.label for leaf in iter_leaves(result) if leaf.outcome is Outcome.PASS
        ]
        return f"The product meets the rule through: {'; '.join(passing)}."
    if verdict is Verdict.INSUFFICIENT_EVIDENCE:
        names = [s.material.material for s in ctx.statuses if s.is_curable]
        names += [m for m in _missing_hs(result, ctx)]
        listed = ", ".join(dict.fromkeys(names)) or "some materials"
        return (
            "The result depends on evidence that is missing for: "
            f"{listed}. With it, the product could qualify."
        )
    reasons = [_failure_reason(leaf, ctx) for leaf in iter_leaves(result)]
    return "The product does not meet the rule. " + " ".join(r for r in reasons if r)


def what_would_change(
    verdict: Verdict, result: CriterionResult, ctx: EvalContext
) -> tuple[str, ...]:
    """List concrete actions that would change or protect the result.

    Args:
        verdict: Final verdict.
        result: Evaluated criteria tree.
        ctx: Evaluation context (conservative statuses).

    Returns:
        De-duplicated suggestions, most useful first.
    """
    if verdict is Verdict.QUALIFIES:
        return _protect_result(result)
    actions = [_evidence_action(s) for s in ctx.statuses if s.is_curable]
    actions += [f"Add the HS code for {name}." for name in _missing_hs(result, ctx)]
    if verdict is Verdict.DOES_NOT_QUALIFY:
        for leaf in iter_leaves(result):
            actions += _fix_actions(leaf, ctx)
    return tuple(dict.fromkeys(actions))


def _protect_result(result: CriterionResult) -> tuple[str, ...]:
    leaves = list(iter_leaves(result))
    passing = [leaf for leaf in leaves if leaf.outcome is Outcome.PASS]
    actions = []
    if len(passing) > 1 and result.kind == "ANY":
        actions.append("Nothing: the result holds on more than one criterion.")
    else:
        actions.append(
            "Nothing needed. Keep supplier declarations on file for every "
            "originating material."
        )
    for leaf in passing:
        if leaf.tolerance_used_paise:
            actions.append(
                "The result relies on the tolerance allowance: keep the value of "
                f"materials failing {leaf.label} at or below "
                f"{format_inr(leaf.tolerance_used_paise)}."
            )
    return tuple(actions)


def _evidence_action(status: MaterialStatus) -> str:
    name = f"material {status.material.line_no} ({status.material.material})"
    if status.material.origin_country is None:
        return f"Confirm where {name} is made and get a supplier declaration."
    return f"Get a current supplier declaration for {name}."


def _missing_hs(result: CriterionResult, ctx: EvalContext) -> list[str]:
    lines = {
        check.line_no
        for leaf in iter_leaves(result)
        for check in leaf.shift_checks
        if check.outcome is Outcome.UNKNOWN
    }
    return [
        f"material {s.material.line_no} ({s.material.material})"
        for s in ctx.statuses
        if s.material.line_no in lines
    ]


def _failure_reason(leaf: CriterionResult, ctx: EvalContext) -> str:
    if leaf.outcome is not Outcome.FAIL:
        return ""
    if leaf.value_content is not None:
        return (
            f"Value content is {format_percent(leaf.value_content.rvc_percent)}, "
            f"below the {format_threshold(leaf.min_percent or Decimal(0))} required."
        )
    failing = _failing_names(leaf, ctx)
    if failing:
        return f"{leaf.label} fails for: {', '.join(failing)}."
    return f"{leaf.label} is not met."


def _failing_names(leaf: CriterionResult, ctx: EvalContext) -> list[str]:
    names = {s.material.line_no: s.material.material for s in ctx.statuses}
    return [names[c.line_no] for c in leaf.shift_checks if c.outcome is Outcome.FAIL]


def _fix_actions(leaf: CriterionResult, ctx: EvalContext) -> list[str]:
    if leaf.outcome is not Outcome.FAIL:
        return []
    if leaf.value_content is not None and leaf.min_percent is not None:
        return [_rvc_action(leaf, ctx)]
    if leaf.kind == "WO":
        return [
            "The product must use only originating materials to be wholly obtained."
        ]
    by_line = {s.material.line_no: s.material.material for s in ctx.statuses}
    actions = []
    for check in leaf.shift_checks:
        if check.outcome is not Outcome.FAIL:
            continue
        name = f"material {check.line_no} ({by_line[check.line_no]})"
        if check.is_excepted:
            actions.append(
                f"Source {name} from {_PARTIES_TEXT} with a supplier declaration: "
                f"its classification is excluded under {leaf.label}."
            )
        else:
            actions.append(
                f"Source {name} from {_PARTIES_TEXT} with a supplier declaration, "
                "or use a material classified outside the product's own heading."
            )
    return actions


def _rvc_action(leaf: CriterionResult, ctx: EvalContext) -> str:
    min_percent = leaf.min_percent or Decimal(0)
    max_vnm = (
        Decimal(ctx.fob_paise) * (HUNDRED - min_percent) / HUNDRED
    ).to_integral_value(rounding=ROUND_FLOOR)
    cut = ctx.vnm_paise - int(max_vnm)
    return (
        f"Reduce non-originating material value by {format_inr(cut)} "
        f"(to at most {format_inr(int(max_vnm))}) to reach RVC "
        f"{format_threshold(min_percent)}."
    )
