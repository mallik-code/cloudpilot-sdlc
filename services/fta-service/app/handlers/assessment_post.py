"""POST /v1/products/{product_id}/assessments: run the origin check."""

from fastapi import Response

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import IdempotencyKeyHeader, ProductIdPath
from app.models.assessment import Assessment
from app.models.common import Envelope
from app.services.assessment_service import AssessmentService


@handle_domain_exceptions
def assessment_post(
    product_id: ProductIdPath,
    exporter: ExporterDep,
    response: Response,
    idempotency_key: IdempotencyKeyHeader = None,
) -> Envelope[Assessment]:
    """Run the deterministic origin check and store the result (FR-5, FR-6).

    ## Business Rules
    - Needs a confirmed HS code and a saved BOM.
    - Verdict is QUALIFIES, DOES_NOT_QUALIFY or INSUFFICIENT_EVIDENCE; a
      negative verdict is still a 201/200 success.
    - Materials without origin evidence are treated as non-originating.
    - A repeated `Idempotency-Key` within 24 hours returns the original result
      with status 200.

    ## Error Scenarios
    - 400 HS_CODE_NOT_CONFIRMED / BOM_MISSING / RULE_NOT_FOUND; 404 NOT_FOUND;
      409 IDEMPOTENCY_IN_PROGRESS; 422 VALIDATION_ERROR (key format).

    ## Example Usage
    ```
    curl -X POST {{fta_svc_domain}}/v1/products/{{product_id}}/assessments \\
      -H "Authorization: Bearer {{id_token}}" -H "Idempotency-Key: {{$guid}}"
    ```
    """
    assessment_service = service_locator.get(AssessmentService)
    assessment, is_new = assessment_service.run(
        exporter, str(product_id), idempotency_key
    )
    if not is_new:
        response.status_code = 200
    return ok(assessment)
