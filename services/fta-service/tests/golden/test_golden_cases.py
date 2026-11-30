"""Run every golden origin case through the engine (100% must pass)."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from app.constants import EvidenceStatus
from app.engine.evaluator import assess
from app.rules.rule_book import AgreementRules
from tests.conftest import engine_input, material

pytestmark = pytest.mark.golden
CASES: list[dict[str, Any]] = yaml.safe_load(
    (Path(__file__).parent / "cases.yaml").read_text(encoding="utf-8")
)["cases"]


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_golden_case(case: dict[str, Any], uk_ceta: AgreementRules) -> None:
    materials = [
        material(index, hs, value, origin, EvidenceStatus(evidence))
        for index, (hs, value, origin, evidence) in enumerate(
            case["materials"], start=1
        )
    ]
    result = assess(engine_input(uk_ceta, case["hs6"], case["fob"], materials))
    trace = "\n".join(result.trace)
    assert result.verdict.value == case["verdict"], trace
    for fragment in case["trace"]:
        assert fragment in trace, f"missing '{fragment}' in:\n{trace}"
