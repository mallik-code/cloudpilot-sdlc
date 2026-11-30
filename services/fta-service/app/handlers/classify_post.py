"""POST /v1/classify: AI suggestions for an HS6 code."""

from app.core.auth import ExporterDep
from app.core.config import Settings
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.models.api import ClassifyRequest, ClassifyResponse, HsCandidateView
from app.models.common import Envelope
from app.services.classification_service import ClassificationService

AI_LABEL = "Suggested by AI, please check"


@handle_domain_exceptions
def classify_post(
    request: ClassifyRequest, exporter: ExporterDep
) -> Envelope[ClassifyResponse]:
    """Suggest up to three HS6 codes with confidence and a reason (FR-3).

    ## Business Rules
    - Codes not in the HS nomenclature are dropped.
    - Confidence below the threshold (0.7) means "ask an expert".
    - The suggestion is stored; nothing is chosen until `PUT .../hs`.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND (product_id); 422 VALIDATION_ERROR;
      429 RATE_LIMITED; 503 UPSTREAM_UNAVAILABLE (model unavailable).

    ## Example Usage
    ```
    curl -X POST {{fta_svc_domain}}/v1/classify -H "Authorization: Bearer {{id_token}}" \\
      -H "Content-Type: application/json" \\
      -d '{"description": "Men'"'"'s woven cotton trousers"}'
    ```
    """
    classification_service = service_locator.get(ClassificationService)
    threshold = service_locator.get(Settings).HS_CONFIDENCE_THRESHOLD
    suggestion = classification_service.suggest(exporter, request)
    candidates = [
        HsCandidateView(
            code=c.code,
            description=c.description,
            confidence=c.confidence,
            reason=c.reason,
            is_low_confidence=c.confidence < threshold,
        )
        for c in suggestion.candidates
    ]
    response = ClassifyResponse(
        suggestion_id=suggestion.suggestion_id,
        candidates=candidates,
        threshold=threshold,
        is_low_confidence=all(c.is_low_confidence for c in candidates),
        label=AI_LABEL,
        model_id=suggestion.model_id,
        prompt_version=suggestion.prompt_version,
    )
    return ok(response)
