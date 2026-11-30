"""GET /v1/assessments/{assessment_id}/worksheet: download the origin worksheet."""

import json
from typing import Annotated

from fastapi import Query, Response

from app.constants import WorksheetFormat
from app.core.auth import ExporterDep
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import AssessmentIdPath
from app.services.worksheet_service import WorksheetService, worksheet_file_name


@handle_domain_exceptions
def worksheet_get(
    assessment_id: AssessmentIdPath,
    exporter: ExporterDep,
    format: Annotated[
        WorksheetFormat, Query(description="pdf or json", examples=["pdf"])
    ] = WorksheetFormat.PDF,
) -> Response:
    """Download the origin worksheet as PDF or JSON (FR-7).

    ## Business Rules
    - Stamped with rules-data version, engine version and timestamp.
    - Labelled "indicative, for expert review, not a certificate of origin".
    - The PDF is rendered once and kept in object storage.

    ## Error Scenarios
    - 401 UNAUTHENTICATED; 404 NOT_FOUND; 422 VALIDATION_ERROR (format);
      503 UPSTREAM_UNAVAILABLE (file storage).

    ## Example Usage
    ```
    curl -o worksheet.pdf "{{fta_svc_domain}}/v1/assessments/{{assessment_id}}/worksheet?format=pdf" \\
      -H "Authorization: Bearer {{id_token}}"
    ```
    """
    worksheet_service = service_locator.get(WorksheetService)
    if format is WorksheetFormat.JSON:
        document = worksheet_service.worksheet_json(exporter, str(assessment_id))
        name = worksheet_file_name(str(assessment_id), "json")
        return Response(
            content=json.dumps(document, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )
    content, name = worksheet_service.worksheet_pdf(exporter, str(assessment_id))
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
