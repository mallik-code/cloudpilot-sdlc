"""Product-specific rule lookup (FR-4). Rules data is read-only and in the image."""

from __future__ import annotations

from app.constants import ApiErrorCode
from app.engine.criteria import criterion_label
from app.exceptions.exceptions import ResourceNotFoundError
from app.models.assessment import RuleSource, RuleView
from app.rules.rule_book import AgreementRules, RuleBook
from app.rules.schema import ProductRule


def rule_view(rule: ProductRule, agreement: AgreementRules) -> RuleView:
    """Build the API view of a rule.

    Args:
        rule: The rule.
        agreement: Its agreement.

    Returns:
        The view.
    """
    params = agreement.params
    return RuleView(
        rule_id=rule.id,
        agreement=params.agreement,
        hs_from=rule.hs_from,
        hs_to=rule.hs_to,
        text=rule.text,
        criteria_label=criterion_label(rule.criteria),
        criteria=rule.criteria.model_dump(mode="json"),
        source=RuleSource.model_validate(rule.source.model_dump()),
        rules_version=params.rules_version,
        is_verified=params.verified,
        verification_note=params.verification_note,
    )


class RulesService:
    """Finds the rule that applies to an HS code under an agreement."""

    def __init__(self, rule_book: RuleBook) -> None:
        self._rule_book = rule_book

    def find(self, agreement_id: str, hs6: str) -> tuple[ProductRule, AgreementRules]:
        """Return the most specific rule covering the code.

        Args:
            agreement_id: Agreement id.
            hs6: Six-digit HS code.

        Returns:
            The rule and its agreement.

        Raises:
            ResourceNotFoundError: If the agreement or a covering rule is unknown.
        """
        agreement = self._rule_book.get(agreement_id)
        rule = agreement.find_rule(hs6) if agreement else None
        if agreement is None or rule is None:
            raise ResourceNotFoundError(
                "rule",
                "No rule for code",
                {
                    "agreement": agreement_id,
                    "hs6": hs6,
                    "code": ApiErrorCode.RULE_NOT_FOUND,
                },
            )
        return rule, agreement

    def get_rule(self, agreement_id: str, hs6: str) -> RuleView:
        """Return the rule as an API view.

        Args:
            agreement_id: Agreement id.
            hs6: Six-digit HS code.

        Returns:
            Rule text, criteria and source.

        Raises:
            ResourceNotFoundError: If no rule covers the code.
        """
        rule, agreement = self.find(agreement_id, hs6)
        return rule_view(rule, agreement)
