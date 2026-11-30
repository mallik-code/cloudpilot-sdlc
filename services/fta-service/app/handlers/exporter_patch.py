"""PATCH /v1/me: change the exporter's name or IEC."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.models.api import ExporterView, UpdateExporterRequest
from app.models.common import Envelope
from app.services.exporter_service import ExporterService
from app.services.mappers import exporter_view


@handle_domain_exceptions
def exporter_patch(
    request: UpdateExporterRequest, exporter: ExporterDep
) -> Envelope[ExporterView]:
    """Update the caller's business name and/or Importer-Exporter Code.

    ## Business Rules
    - Only fields sent are changed. The IEC appears on the DGFT hand-off.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 422 VALIDATION_ERROR (IEC must be 10 letters/digits).

    ## Example Usage
    ```
    curl -X PATCH {{fta_svc_domain}}/v1/me -H "Authorization: Bearer {{id_token}}" \\
      -H "Content-Type: application/json" -d '{"name": "Asha Garments"}'
    ```
    """
    exporter_service = service_locator.get(ExporterService)
    profile = exporter_service.update_profile(exporter, request)
    return ok(exporter_view(profile, exporter.email))
