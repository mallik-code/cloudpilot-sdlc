"""GET /v1/assessments/{assessment_id}/dgft-payload: certificate hand-off JSON."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import AssessmentIdPath
from app.models.api import DgftPayload
from app.models.common import Envelope
from app.services.worksheet_service import WorksheetService


@handle_domain_exceptions
def dgft_payload_get(
    assessment_id: AssessmentIdPath, exporter: ExporterDep
) -> Envelope[DgftPayload]:
    """Return the fields a certificate-of-origin application needs (FR-10).

    ## Business Rules
    - Status is always DRAFT_NOT_SUBMITTED: this service never calls DGFT.
    - Exporter name and IEC come from the profile (`PATCH /v1/me`).

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND.

    ## Example Usage
    ```
    curl {{fta_svc_domain}}/v1/assessments/{{assessment_id}}/dgft-payload \\
      -H "Authorization: Bearer {{id_token}}"
    ```
    """
    worksheet_service = service_locator.get(WorksheetService)
    return ok(worksheet_service.dgft_payload(exporter, str(assessment_id)))
