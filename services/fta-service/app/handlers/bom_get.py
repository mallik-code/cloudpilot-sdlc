"""GET /v1/products/{product_id}/bom: the stored bill of materials."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import ProductIdPath
from app.helpers.money import paise_to_rupees
from app.models.api import BomView
from app.models.common import Envelope
from app.services.bom_service import BomService
from app.services.mappers import bom_line_view


@handle_domain_exceptions
def bom_get(product_id: ProductIdPath, exporter: ExporterDep) -> Envelope[BomView]:
    """Return the product's current bill of materials (FR-2).

    ## Business Rules
    - Lines are in upload order; values are INR.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND.

    ## Example Usage
    ```
    curl {{fta_svc_domain}}/v1/products/{{product_id}}/bom \\
      -H "Authorization: Bearer {{id_token}}"
    ```
    """
    bom_service = service_locator.get(BomService)
    product, lines = bom_service.get_bom(exporter, str(product_id))
    view = BomView(
        lines=[bom_line_view(line) for line in lines],
        updated_at=product.bom_updated_at,
        total_value_inr=paise_to_rupees(sum(line.value_paise for line in lines)),
    )
    return ok(view)
