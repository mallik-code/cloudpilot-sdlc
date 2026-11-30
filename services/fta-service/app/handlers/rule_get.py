"""GET /v1/rules/{agreement}/{hs6}: the product-specific rule."""

from typing import Annotated

from fastapi import Path

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.models.assessment import RuleView
from app.models.common import Envelope
from app.services.rules_service import RulesService


@handle_domain_exceptions
def rule_get(
    agreement: Annotated[
        str,
        Path(
            pattern=r"^[a-z0-9-]{2,32}$",
            description="Agreement id",
            examples=["uk-ceta"],
        ),
    ],
    hs6: Annotated[
        str,
        Path(pattern=r"^\d{6}$", description="Six-digit HS code", examples=["620342"]),
    ],
    exporter: ExporterDep,
) -> Envelope[RuleView]:
    """Return the rule for an HS code: text, criteria and source (FR-4).

    ## Business Rules
    - The most specific rule covering the code applies.
    - `is_verified=false` means the rules data has not been checked against the
      agreement text yet.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND (no rule); 422 VALIDATION_ERROR.

    ## Example Usage
    ```
    curl {{fta_svc_domain}}/v1/rules/uk-ceta/620342 -H "Authorization: Bearer {{id_token}}"
    ```
    """
    del exporter
    rules_service = service_locator.get(RulesService)
    return ok(rules_service.get_rule(agreement, hs6))
