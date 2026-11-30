"""GET /v1/assessments/{assessment_id}: one stored assessment."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import AssessmentIdPath
from app.models.assessment import Assessment
from app.models.common import Envelope
from app.services.assessment_service import AssessmentService


@handle_domain_exceptions
def assessment_get(
    assessment_id: AssessmentIdPath, exporter: ExporterDep
) -> Envelope[Assessment]:
    """Return a stored assessment with its full trace (FR-5).

    ## Business Rules
    - Assessments are immutable; the result reproduces exactly what was decided.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND.

    ## Example Usage
    ```
    curl {{fta_svc_domain}}/v1/assessments/{{assessment_id}} \\
      -H "Authorization: Bearer {{id_token}}"
    ```
    """
    assessment_service = service_locator.get(AssessmentService)
    return ok(assessment_service.get(exporter, str(assessment_id)))
