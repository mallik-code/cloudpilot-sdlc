"""POST /v1/products/{product_id}/bom: upload a CSV/XLSX bill of materials."""

from typing import Annotated

from fastapi import File, Query, UploadFile

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.handlers.params import ProductIdPath
from app.models.api import BomRowError, BomUploadResult
from app.models.common import Envelope
from app.services.bom_service import BomService, UploadedFile
from app.services.mappers import bom_line_view


@handle_domain_exceptions
def bom_upload_post(
    product_id: ProductIdPath,
    exporter: ExporterDep,
    file: Annotated[UploadFile, File(description="BOM as .csv or .xlsx (max 10 MB)")],
    dry_run: Annotated[
        bool,
        Query(description="Validate and preview without saving", examples=[True]),
    ] = False,
) -> Envelope[BomUploadResult]:
    """Upload and validate a BOM; save it unless `dry_run` is true (FR-2).

    ## Business Rules
    - Columns: material, hs_code, quantity, value_inr, origin_country, supplier,
      origin_evidence, declaration_expiry. Every row is validated.
    - `dry_run=true` returns parsed rows and row-level errors without saving.
    - Saving replaces the whole BOM and is refused while any row has an error.
    - Unknown origin or missing evidence is allowed; the check treats it as
      non-originating.

    ## Error Scenarios
    - 400 UNSUPPORTED_FILE_TYPE; 404 NOT_FOUND; 413 PAYLOAD_TOO_LARGE;
      422 BOM_HAS_ERRORS (save attempted with row errors, see `meta.errors`).

    ## Example Usage
    ```
    curl -X POST "{{fta_svc_domain}}/v1/products/{{product_id}}/bom?dry_run=true" \\
      -H "Authorization: Bearer {{id_token}}" -F "file=@bom.csv;type=text/csv"
    ```
    """
    upload = UploadedFile(
        filename=file.filename or "",
        content_type=file.content_type or "application/octet-stream",
        content=file.file.read(),
    )
    bom_service = service_locator.get(BomService)
    outcome = bom_service.upload(exporter, str(product_id), upload, dry_run)
    result = BomUploadResult(
        is_saved=outcome.is_saved,
        row_count=outcome.row_count,
        rows=[bom_line_view(line) for line in outcome.lines],
        errors=[
            BomRowError(row=e.row, column=e.column, code=e.code, message=e.message)
            for e in outcome.errors
        ],
    )
    return ok(result)
