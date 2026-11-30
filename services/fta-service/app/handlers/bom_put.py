"""PUT /v1/products/{product_id}/bom: replace the BOM with confirmed JSON lines."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import ProductIdPath
from app.helpers.money import paise_to_rupees
from app.models.api import BomView, ReplaceBomRequest
from app.models.common import Envelope
from app.services.bom_service import BomService
from app.services.mappers import bom_line_view


@handle_domain_exceptions
def bom_put(
    product_id: ProductIdPath, request: ReplaceBomRequest, exporter: ExporterDep
) -> Envelope[BomView]:
    """Replace the BOM with lines the exporter entered or confirmed (FR-2, FR-11).

    ## Business Rules
    - Used to save lines confirmed from document extraction or edited in the app.
    - HS codes must be in the HS nomenclature.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND; 422 VALIDATION_ERROR (`lines.N.field`).

    ## Example Usage
    ```
    curl -X PUT {{fta_svc_domain}}/v1/products/{{product_id}}/bom \\
      -H "Authorization: Bearer {{id_token}}" -H "Content-Type: application/json" \\
      -d '{"lines": [{"material": "Zip", "hs_code": "960711", "quantity": "1",
           "value_inr": "22.00", "origin_country": "CN"}]}'
    ```
    """
    bom_service = service_locator.get(BomService)
    lines = bom_service.replace_lines(exporter, str(product_id), request.lines)
    view = BomView(
        lines=[bom_line_view(line) for line in lines],
        updated_at=None,
        total_value_inr=paise_to_rupees(sum(line.value_paise for line in lines)),
    )
    return ok(view)
