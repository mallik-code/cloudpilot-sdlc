"""GET /v1/products/{product_id}/audit-events: the product's audit trail."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import ProductIdPath
from app.models.api import AuditEventView
from app.models.common import Envelope
from app.services.mappers import audit_event_view
from app.services.product_service import ProductService


@handle_domain_exceptions
def audit_list(
    product_id: ProductIdPath, exporter: ExporterDep
) -> Envelope[list[AuditEventView]]:
    """Return the append-only audit trail, oldest first (FR-8).

    ## Business Rules
    - Records inputs, AI suggestions, human confirmations and verdicts.
    - Holds no prices or supplier names.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND.

    ## Example Usage
    ```
    curl {{fta_svc_domain}}/v1/products/{{product_id}}/audit-events \\
      -H "Authorization: Bearer {{id_token}}"
    ```
    """
    product_service = service_locator.get(ProductService)
    events = product_service.list_audit(exporter, str(product_id))
    return ok([audit_event_view(e) for e in events])
