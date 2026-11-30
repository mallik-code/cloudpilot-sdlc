"""DELETE /v1/products/{product_id}: soft-delete a product."""

from fastapi import Response

from app.core.auth import ExporterDep
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import ProductIdPath
from app.services.product_service import ProductService


@handle_domain_exceptions
def product_delete(product_id: ProductIdPath, exporter: ExporterDep) -> Response:
    """Delete a product. Its stored assessments are kept for the audit trail.

    ## Business Rules
    - Soft delete: the product disappears from lists and returns 404 afterwards.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND.

    ## Example Usage
    ```
    curl -X DELETE {{fta_svc_domain}}/v1/products/{{product_id}} \\
      -H "Authorization: Bearer {{id_token}}"
    ```
    """
    product_service = service_locator.get(ProductService)
    product_service.delete_product(exporter, str(product_id))
    return Response(status_code=204)
