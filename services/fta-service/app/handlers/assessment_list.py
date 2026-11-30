"""GET /v1/products/{product_id}/assessments: a product's assessment history."""

from app.constants import Limits
from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import CursorQuery, LimitQuery, ProductIdPath
from app.models.api import AssessmentSummary
from app.models.common import Envelope, Page
from app.services.assessment_service import AssessmentService
from app.services.mappers import assessment_summary


@handle_domain_exceptions
def assessment_list(
    product_id: ProductIdPath,
    exporter: ExporterDep,
    cursor: CursorQuery = None,
    limit: LimitQuery = Limits.PAGE_SIZE_DEFAULT,
) -> Envelope[Page[AssessmentSummary]]:
    """List past assessments, newest first, with version stamps (FR-8, UI-11).

    ## Business Rules
    - Each row shows the rules and engine versions it was produced with.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND; 422 VALIDATION_ERROR.

    ## Example Usage
    ```
    curl {{fta_svc_domain}}/v1/products/{{product_id}}/assessments \\
      -H "Authorization: Bearer {{id_token}}"
    ```
    """
    assessment_service = service_locator.get(AssessmentService)
    items, next_cursor = assessment_service.list_for_product(
        exporter, str(product_id), (cursor, limit)
    )
    page = Page[AssessmentSummary](
        items=[assessment_summary(a) for a in items],
        next_cursor=next_cursor,
        has_more=next_cursor is not None,
    )
    return ok(page)
