"""POST /v1/extract: read BOM fields from an invoice or declaration."""

from typing import Annotated

from fastapi import File, UploadFile

from app.ai.gateway import ExtractedLine, ExtractedValue
from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.models.api import ExtractedLineView, ExtractedValueView, ExtractResponse
from app.models.common import Envelope
from app.services.bom_service import UploadedFile
from app.services.document_ai_service import DocumentAiService


def _value(value: ExtractedValue) -> ExtractedValueView:
    return ExtractedValueView(value=value.value, page=value.page)


def _line(line: ExtractedLine) -> ExtractedLineView:
    return ExtractedLineView(
        material=_value(line.material),
        hs_code=_value(line.hs_code),
        quantity=_value(line.quantity),
        value_inr=_value(line.value_inr),
        origin_country=_value(line.origin_country),
        supplier=_value(line.supplier),
    )


@handle_domain_exceptions
def extract_post(
    exporter: ExporterDep,
    file: Annotated[UploadFile, File(description="PDF, PNG, JPEG or WebP (max 10 MB)")],
) -> Envelope[ExtractResponse]:
    """Read candidate BOM lines from a supplier document (FR-11).

    ## Business Rules
    - Nothing is saved. Each value shows its source page and must be confirmed
      by the exporter before it is added to a BOM (`PUT .../bom`).

    ## Error Scenarios
    - 400 UNSUPPORTED_DOCUMENT_TYPE; 401 UNAUTHENTICATED; 413 PAYLOAD_TOO_LARGE;
      429 RATE_LIMITED; 503 UPSTREAM_UNAVAILABLE.

    ## Example Usage
    ```
    curl -X POST {{fta_svc_domain}}/v1/extract -H "Authorization: Bearer {{id_token}}" \\
      -F "file=@invoice.pdf;type=application/pdf"
    ```
    """
    upload = UploadedFile(
        filename=file.filename or "",
        content_type=file.content_type or "application/octet-stream",
        content=file.file.read(),
    )
    document_ai_service = service_locator.get(DocumentAiService)
    result, model_id, prompt_version = document_ai_service.extract(exporter, upload)
    response = ExtractResponse(
        document_type=result.document_type,
        lines=[_line(line) for line in result.lines],
        notes=list(result.notes),
        model_id=model_id,
        prompt_version=prompt_version,
    )
    return ok(response)
