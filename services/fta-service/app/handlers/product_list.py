"""GET /v1/products: list the exporter's products."""

from app.constants import Limits
from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import CursorQuery, LimitQuery
from app.models.api import ProductView
from app.models.common import Envelope, Page
from app.services.mappers import product_view
from app.services.product_service import ProductService


@handle_domain_exceptions
def product_list(
    exporter: ExporterDep,
    cursor: CursorQuery = None,
    limit: LimitQuery = Limits.PAGE_SIZE_DEFAULT,
) -> Envelope[Page[ProductView]]:
    """List the signed-in exporter's products, newest first (FR-1).

    ## Business Rules
    - Only the caller's products; deleted products are excluded.
    - Each item carries `latest_verdict` and `next_step` for the products table.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 422 VALIDATION_ERROR on a malformed cursor or limit.

    ## Example Usage
    ```
    curl "{{fta_svc_domain}}/v1/products?limit=20" -H "Authorization: Bearer {{id_token}}"
    ```
    """
    product_service = service_locator.get(ProductService)
    items, next_cursor = product_service.list_products(exporter, cursor, limit)
    page = Page[ProductView](
        items=[product_view(p) for p in items],
        next_cursor=next_cursor,
        has_more=next_cursor is not None,
    )
    return ok(page)
