"""Load and query the versioned rules data that ships inside the image."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from app.rules.schema import AgreementParams, ChapterRules, ProductRule

AGREEMENT_FILE = "agreement.yaml"


@dataclass(frozen=True)
class AgreementRules:
    """All rules for one agreement."""

    params: AgreementParams
    rules: tuple[ProductRule, ...]

    def find_rule(self, hs6: str) -> ProductRule | None:
        """Return the most specific rule covering a 6-digit HS code.

        Args:
            hs6: Six-digit HS code.

        Returns:
            The covering rule with the longest range prefix, or None.
        """
        covering = [rule for rule in self.rules if rule.covers(hs6)]
        if not covering:
            return None
        return max(covering, key=lambda rule: len(rule.hs_from))


class RuleBook:
    """Immutable, in-memory index of every agreement's rules."""

    def __init__(self, agreements: dict[str, AgreementRules]) -> None:
        self._agreements = agreements

    @classmethod
    def load(cls, rules_root: Path) -> RuleBook:
        """Parse every agreement folder under `rules_root`.

        Args:
            rules_root: Directory containing one folder per agreement.

        Returns:
            A RuleBook over all agreements found.

        Raises:
            ValueError: If a file fails schema validation or rule ids collide.
        """
        agreements: dict[str, AgreementRules] = {}
        for folder in sorted(p for p in rules_root.iterdir() if p.is_dir()):
            agreement = _load_agreement(folder)
            agreements[agreement.params.agreement] = agreement
        return cls(agreements)

    def get(self, agreement: str) -> AgreementRules | None:
        """Return one agreement's rules.

        Args:
            agreement: Agreement id, e.g. ``uk-ceta``.

        Returns:
            The agreement's rules, or None when unknown.
        """
        return self._agreements.get(agreement)

    @property
    def agreement_ids(self) -> tuple[str, ...]:
        """Ids of every loaded agreement."""
        return tuple(self._agreements)


def _read_yaml(path: Path) -> object:
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _load_agreement(folder: Path) -> AgreementRules:
    params = AgreementParams.model_validate(_read_yaml(folder / AGREEMENT_FILE))
    rules: list[ProductRule] = []
    for path in sorted(folder.glob("ch*.yaml")):
        chapter = ChapterRules.model_validate(_read_yaml(path))
        for rule in chapter.rules:
            if not rule.hs_from.startswith(chapter.chapter):
                raise ValueError(f"{path.name}: rule {rule.id} is outside its chapter")
        rules.extend(chapter.rules)
    ids = [rule.id for rule in rules]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{folder.name}: duplicate rule ids")
    return AgreementRules(params=params, rules=tuple(rules))
