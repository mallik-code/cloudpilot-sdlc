"""PUT /v1/products/{product_id}/hs: confirm the product's HS code."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import ProductIdPath
from app.models.api import ConfirmHsRequest, ProductView
from app.models.common import Envelope
from app.services.classification_service import ClassificationService
from app.services.mappers import product_view


@handle_domain_exceptions
def hs_put(
    product_id: ProductIdPath, request: ConfirmHsRequest, exporter: ExporterDep
) -> Envelope[ProductView]:
    """Record the HS code a person chose, with who and when (FR-3, FR-8).

    ## Business Rules
    - `source=ai_suggestion` requires `suggestion_id`, and the code must be one
      of that suggestion's candidates. `source=manual` accepts any valid HS6.
    - No AI output reaches the origin check without this confirmation.

    ## Error Scenarios
    - 400 HS_CODE_UNKNOWN / HS_CODE_NOT_SUGGESTED; 404 NOT_FOUND;
      422 VALIDATION_ERROR.

    ## Example Usage
    ```
    curl -X PUT {{fta_svc_domain}}/v1/products/{{product_id}}/hs \\
      -H "Authorization: Bearer {{id_token}}" -H "Content-Type: application/json" \\
      -d '{"hs6": "620342", "source": "manual"}'
    ```
    """
    classification_service = service_locator.get(ClassificationService)
    product = classification_service.confirm(exporter, str(product_id), request)
    return ok(product_view(product))
