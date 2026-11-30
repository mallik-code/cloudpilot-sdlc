"""PATCH /v1/products/{product_id}: update a product."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import ProductIdPath
from app.models.api import ProductView, UpdateProductRequest
from app.models.common import Envelope
from app.services.mappers import product_view
from app.services.product_service import ProductService


@handle_domain_exceptions
def product_patch(
    product_id: ProductIdPath, request: UpdateProductRequest, exporter: ExporterDep
) -> Envelope[ProductView]:
    """Change some of a product's fields (FR-1).

    ## Business Rules
    - Only fields sent are changed; an empty body changes nothing.
    - Ex-works must stay at or below FOB after the change.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND; 422 VALIDATION_ERROR.

    ## Example Usage
    ```
    curl -X PATCH {{fta_svc_domain}}/v1/products/{{product_id}} \\
      -H "Authorization: Bearer {{id_token}}" -H "Content-Type: application/json" \\
      -d '{"fob_inr": "950.00"}'
    ```
    """
    product_service = service_locator.get(ProductService)
    product = product_service.update_product(exporter, str(product_id), request)
    return ok(product_view(product))
