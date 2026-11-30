"""Rules-data validation: every rule parses, cites a source, covers its range."""

from pathlib import Path

import pytest

from app.rules.rule_book import RuleBook
from tests.conftest import SERVICE_ROOT

pytestmark = pytest.mark.unit
AGREEMENT = (SERVICE_ROOT / "rules" / "uk-ceta" / "agreement.yaml").read_text(
    encoding="utf-8"
)
RULE = """
  - id: {id}
    hs_from: "{lo}"
    hs_to: "{hi}"
    text: t
    source: {{document: d, annex: a}}
    criteria: {{type: CTH}}
"""


def test_shipped_rules_parse_and_cite_sources() -> None:
    book = RuleBook.load(SERVICE_ROOT / "rules")
    assert book.agreement_ids == ("uk-ceta",)
    agreement = book.get("uk-ceta")
    assert agreement is not None
    assert agreement.rules
    for rule in agreement.rules:
        assert rule.source.document
        assert rule.source.annex
        assert rule.text
        assert rule.covers(rule.hs_from.ljust(6, "0"))


def test_unverified_data_is_flagged() -> None:
    agreement = RuleBook.load(SERVICE_ROOT / "rules").get("uk-ceta")
    assert agreement is not None
    assert agreement.params.verified is False


def _write(tmp: Path, rules: str) -> Path:
    folder = tmp / "uk-ceta"
    folder.mkdir()
    (folder / "agreement.yaml").write_text(AGREEMENT, encoding="utf-8")
    (folder / "ch62.yaml").write_text('chapter: "62"\nrules:' + rules, encoding="utf-8")
    return tmp


def test_rule_outside_its_chapter_is_rejected(tmp_path: Path) -> None:
    root = _write(tmp_path, RULE.format(id="X", lo="6101", hi="6102"))
    with pytest.raises(ValueError, match="outside its chapter"):
        RuleBook.load(root)


def test_duplicate_rule_ids_are_rejected(tmp_path: Path) -> None:
    rules = RULE.format(id="X", lo="6201", hi="6202") + RULE.format(
        id="X", lo="6203", hi="6204"
    )
    with pytest.raises(ValueError, match="duplicate"):
        RuleBook.load(_write(tmp_path, rules))


def test_reversed_range_is_rejected(tmp_path: Path) -> None:
    root = _write(tmp_path, RULE.format(id="X", lo="6205", hi="6201"))
    with pytest.raises(ValueError, match="ordered"):
        RuleBook.load(root)
