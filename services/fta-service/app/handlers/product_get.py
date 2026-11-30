"""GET /v1/products/{product_id}: one product."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import ProductIdPath
from app.models.api import ProductView
from app.models.common import Envelope
from app.services.mappers import product_view
from app.services.product_service import ProductService


@handle_domain_exceptions
def product_get(
    product_id: ProductIdPath, exporter: ExporterDep
) -> Envelope[ProductView]:
    """Return one of the caller's products.

    ## Business Rules
    - Another exporter's product returns 404, exactly like a missing one.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND; 422 VALIDATION_ERROR on a malformed id.

    ## Example Usage
    ```
    curl {{fta_svc_domain}}/v1/products/{{product_id}} -H "Authorization: Bearer {{id_token}}"
    ```
    """
    product_service = service_locator.get(ProductService)
    return ok(product_view(product_service.get_product(exporter, str(product_id))))
