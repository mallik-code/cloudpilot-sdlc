"""POST /v1/products: create a product."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.models.api import CreateProductRequest, ProductView
from app.models.common import Envelope
from app.services.mappers import product_view
from app.services.product_service import ProductService


@handle_domain_exceptions
def product_post(
    request: CreateProductRequest, exporter: ExporterDep
) -> Envelope[ProductView]:
    """Create a product for the signed-in exporter (FR-1).

    ## Business Rules
    - FOB and ex-works values are positive INR amounts with at most 2 decimals.
    - Ex-works must not be more than FOB. Destination is the UK.
    - A declared HS code is stored but not treated as confirmed.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 422 VALIDATION_ERROR with one entry per bad field.

    ## Example Usage
    ```
    curl -X POST {{fta_svc_domain}}/v1/products -H "Authorization: Bearer {{id_token}}" \\
      -H "Content-Type: application/json" \\
      -d '{"name": "Men'"'"'s trousers", "description": "Woven cotton trousers",
           "fob_inr": "900.00", "ex_works_inr": "850.00"}'
    ```
    """
    product_service = service_locator.get(ProductService)
    return ok(product_view(product_service.create_product(exporter, request)))
