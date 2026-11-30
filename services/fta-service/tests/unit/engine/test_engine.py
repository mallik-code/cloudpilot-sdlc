"""Engine unit tests: each criterion type, tolerance, decimals and verdict logic."""

from datetime import date
from decimal import Decimal

import pytest

from app.constants import EvidenceStatus, Verdict
from app.engine.evaluator import assess
from app.engine.formatting import (
    format_hs,
    format_inr,
    format_percent,
    format_threshold,
)
from app.engine.types import EngineInput, Outcome
from app.rules.rule_book import AgreementRules
from app.rules.schema import ProductRule, SourceRef, TariffShift, WhollyObtained
from tests.conftest import engine_input, material

pytestmark = pytest.mark.unit
NO = EvidenceStatus.NONE


def test_format_inr_uses_indian_grouping() -> None:
    assert format_inr(12_500_000) == "INR 1,25,000.00"
    assert format_inr(123_456_789_01) == "INR 12,34,56,789.01"
    assert format_inr(99) == "INR 0.99"
    assert format_inr(-150) == "-INR 1.50"


def test_format_helpers() -> None:
    assert format_hs("62") == "62"
    assert format_hs("6203") == "62.03"
    assert format_hs("620342") == "6203.42"
    assert format_percent(Decimal("96.666")) == "96.67%"
    assert format_threshold(Decimal("50.0")) == "50%"


def test_qualifies_on_both_criteria(uk_ceta: AgreementRules) -> None:
    result = assess(
        engine_input(
            uk_ceta,
            "620342",
            90_000,
            [
                material(1, "520942", 41_000, "IN"),
                material(2, "960711", 2_200, "CN", NO),
                material(3, "960621", 800, None, NO),
            ],
        )
    )
    assert result.verdict is Verdict.QUALIFIES
    assert result.value_content.vnm_paise == 3_000
    assert format_percent(result.value_content.rvc_percent) == "96.67%"
    assert any("heading 96.07 != product heading 62.03" in t for t in result.trace)
    assert result.what_would_change[0].startswith("Nothing")


def test_excluded_heading_fails_cth_but_rvc_rescues(uk_ceta: AgreementRules) -> None:
    result = assess(
        engine_input(
            uk_ceta, "620342", 90_000, [material(1, "520942", 30_000, "CN", NO)]
        )
    )
    leaves = result.criteria.children
    assert leaves[0].outcome is Outcome.FAIL
    assert leaves[0].shift_checks[0].is_excepted
    assert leaves[1].outcome is Outcome.PASS
    assert result.verdict is Verdict.QUALIFIES


def test_does_not_qualify_with_actions(uk_ceta: AgreementRules) -> None:
    result = assess(
        engine_input(
            uk_ceta, "620342", 90_000, [material(1, "520942", 60_000, "CN", NO)]
        )
    )
    assert result.verdict is Verdict.DOES_NOT_QUALIFY
    joined = " ".join(result.what_would_change)
    assert "Reduce non-originating material value by INR 150.00" in joined
    assert "excluded" in joined
    assert "Value content is 33.33%" in result.explanation


def test_rvc_exact_threshold_passes(uk_ceta: AgreementRules) -> None:
    # CTH fails (same heading), RVC is exactly 50.00% -> passes (>=).
    result = assess(
        engine_input(
            uk_ceta, "620342", 100_000, [material(1, "620311", 50_000, "CN", NO)]
        )
    )
    assert result.verdict is Verdict.QUALIFIES
    assert result.criteria.children[1].outcome is Outcome.PASS


def test_rvc_one_paisa_below_threshold_fails(uk_ceta: AgreementRules) -> None:
    result = assess(
        engine_input(
            uk_ceta, "620342", 100_000, [material(1, "620311", 50_001, "CN", NO)]
        )
    )
    assert result.verdict is Verdict.DOES_NOT_QUALIFY


def test_tolerance_rescues_small_same_heading_material(uk_ceta: AgreementRules) -> None:
    # ch61: CTH only. A 5% same-heading material is within the 10% tolerance.
    result = assess(
        engine_input(
            uk_ceta,
            "610342",
            100_000,
            [
                material(1, "610349", 5_000, "CN", NO),
                material(2, "520942", 40_000, "IN"),
            ],
        )
    )
    assert result.verdict is Verdict.QUALIFIES
    assert result.criteria.tolerance_used_paise == 5_000
    assert any("tolerance" in item for item in result.what_would_change)


def test_tolerance_exceeded(uk_ceta: AgreementRules) -> None:
    result = assess(
        engine_input(
            uk_ceta, "610342", 100_000, [material(1, "610349", 10_001, "CN", NO)]
        )
    )
    assert result.verdict is Verdict.DOES_NOT_QUALIFY
    assert any("exceeds tolerance" in line for line in result.trace)


def test_excluded_material_cannot_use_tolerance(uk_ceta: AgreementRules) -> None:
    result = assess(
        engine_input(
            uk_ceta, "610342", 100_000, [material(1, "600110", 1_000, "CN", NO)]
        )
    )
    assert result.verdict is Verdict.DOES_NOT_QUALIFY
    assert any("cannot use the tolerance" in line for line in result.trace)


def test_missing_hs_code_gives_insufficient_evidence(uk_ceta: AgreementRules) -> None:
    result = assess(
        engine_input(uk_ceta, "610342", 100_000, [material(1, None, 1_000, "CN", NO)])
    )
    assert result.verdict is Verdict.INSUFFICIENT_EVIDENCE
    assert any("Add the HS code for material 1" in a for a in result.what_would_change)


def test_missing_declaration_gives_insufficient_evidence(
    uk_ceta: AgreementRules,
) -> None:
    # Indian fabric from an excluded heading, but no declaration on file.
    result = assess(
        engine_input(
            uk_ceta, "610342", 100_000, [material(1, "600110", 60_000, "IN", NO)]
        )
    )
    assert result.verdict is Verdict.INSUFFICIENT_EVIDENCE
    assert (
        "Get a current supplier declaration for material 1"
        in result.what_would_change[0]
    )


def test_expired_declaration_is_non_originating(uk_ceta: AgreementRules) -> None:
    expired = material(
        1, "600110", 60_000, "GB", EvidenceStatus.RECEIVED, date(2026, 1, 1)
    )
    result = assess(engine_input(uk_ceta, "610342", 100_000, [expired]))
    assert result.materials[0].status.is_originating is False
    assert "expired" in result.materials[0].status.reason
    assert result.verdict is Verdict.INSUFFICIENT_EVIDENCE


def test_uk_material_counts_as_originating(uk_ceta: AgreementRules) -> None:
    result = assess(
        engine_input(uk_ceta, "610342", 100_000, [material(1, "600110", 60_000, "GB")])
    )
    assert result.verdict is Verdict.QUALIFIES


def test_all_of_needs_both_ctsh_and_rvc(uk_ceta: AgreementRules) -> None:
    # 7318.15: CTSH and RVC >= 40%. Shift ok but RVC 30% -> fails.
    result = assess(
        engine_input(
            uk_ceta, "731815", 100_000, [material(1, "720851", 70_000, "CN", NO)]
        )
    )
    assert result.criteria.kind == "ALL"
    assert result.verdict is Verdict.DOES_NOT_QUALIFY


def test_most_specific_rule_is_chosen(uk_ceta: AgreementRules) -> None:
    rule = uk_ceta.find_rule("731815")
    assert rule is not None
    assert rule.id == "UKCETA-73-02"
    assert uk_ceta.find_rule("010121") is None


def test_wholly_obtained(uk_ceta: AgreementRules) -> None:
    base = uk_ceta.find_rule("620342")
    assert base is not None
    rule = ProductRule(
        id="T-WO",
        hs_from="0101",
        hs_to="0101",
        text="Wholly obtained",
        source=SourceRef(document="d", annex="a"),
        criteria=WhollyObtained(type="WO"),
    )
    passing = EngineInput(
        engine_input(uk_ceta, "620342", 1_000, []).product,
        (material(1, "010121", 100, "IN"),),
        rule,
        uk_ceta.params,
        date(2026, 11, 30),
    )
    assert assess(passing).verdict is Verdict.QUALIFIES
    failing = EngineInput(
        passing.product,
        (material(1, "010121", 100, "CN", NO),),
        rule,
        uk_ceta.params,
        passing.as_of,
    )
    result = assess(failing)
    assert result.verdict is Verdict.DOES_NOT_QUALIFY
    assert any("wholly obtained" in a for a in result.what_would_change)


def test_change_of_chapter_same_chapter_fails(uk_ceta: AgreementRules) -> None:
    rule = ProductRule(
        id="T-CC",
        hs_from="62",
        hs_to="62",
        text="CC",
        source=SourceRef(document="d", annex="a"),
        criteria=TariffShift(type="CC"),
    )
    inp = engine_input(
        uk_ceta, "620342", 100_000, [material(1, "621710", 20_000, "CN", NO)]
    )
    result = assess(
        EngineInput(inp.product, inp.materials, rule, inp.params, inp.as_of)
    )
    assert result.verdict is Verdict.DOES_NOT_QUALIFY
    assert "chapter 62 = product chapter 62" in result.trace[-3]


def test_same_input_same_result(uk_ceta: AgreementRules) -> None:
    inp = engine_input(
        uk_ceta, "620342", 90_000, [material(1, "520942", 60_000, "CN", NO)]
    )
    assert assess(inp) == assess(inp)
