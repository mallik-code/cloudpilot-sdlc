"""POST /v1/ask: rules Q&A with citations."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.models.api import AskRequest, AskResponse, Citation
from app.models.common import Envelope
from app.services.document_ai_service import DocumentAiService


@handle_domain_exceptions
def ask_post(request: AskRequest, exporter: ExporterDep) -> Envelope[AskResponse]:
    """Answer a question about the rules, citing agreement passages (FR-12).

    ## Business Rules
    - Answers only from retrieved passages; otherwise "Not found in the agreement."
      with `is_found=false` (still a 200).

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 422 VALIDATION_ERROR; 429 RATE_LIMITED;
      503 UPSTREAM_UNAVAILABLE.

    ## Example Usage
    ```
    curl -X POST {{fta_svc_domain}}/v1/ask -H "Authorization: Bearer {{id_token}}" \\
      -H "Content-Type: application/json" \\
      -d '{"question": "How is regional value content calculated?"}'
    ```
    """
    document_ai_service = service_locator.get(DocumentAiService)
    answer, passages, model_id, prompt_version = document_ai_service.ask(
        exporter, request.question
    )
    citations = [
        Citation(
            number=index,
            passage_id=p.passage_id,
            title=p.title,
            citation=p.citation,
            text=p.text,
        )
        for index, p in enumerate(passages, start=1)
    ]
    response = AskResponse(
        answer=answer.answer,
        is_found=answer.is_found,
        citations=citations,
        model_id=model_id,
        prompt_version=prompt_version,
    )
    return ok(response)
