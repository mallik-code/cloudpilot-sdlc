"""Bill of materials: upload with row-level validation, replace, read (FR-2)."""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass

from app.constants import (
    ALLOWED_BOM_CONTENT_TYPES,
    ApiErrorCode,
    AuditEventType,
    FieldErrorCode,
)
from app.exceptions.exceptions import (
    BusinessRuleViolationError,
    FieldValidationError,
    PayloadTooLargeError,
)
from app.helpers.money import rupees_to_paise
from app.models.api import BomLineInput
from app.models.domain import BomLine, ExporterContext, Product
from app.repositories.hs_catalog_repository import HsCatalogRepository
from app.services.audit_trail import AuditTrail
from app.services.bom_parser import (
    ParseResult,
    RowError,
    UnsupportedFileError,
    parse_bom,
    read_rows,
)
from app.services.context import Repositories, Runtime

logger = logging.getLogger(__name__)
_EXTENSIONS = (".csv", ".xlsx")


@dataclass(frozen=True)
class UploadedFile:
    """An uploaded file as received by the handler."""

    filename: str
    content_type: str
    content: bytes


@dataclass(frozen=True)
class BomUploadOutcome:
    """What happened to an uploaded BOM."""

    lines: list[BomLine]
    errors: list[RowError]
    row_count: int
    is_saved: bool


class BomService:
    """Business rules for bills of materials."""

    def __init__(
        self,
        repos: Repositories,
        runtime: Runtime,
        audit: AuditTrail,
        catalog: HsCatalogRepository,
    ) -> None:
        self._repos = repos
        self._runtime = runtime
        self._audit = audit
        self._catalog = catalog

    def get_bom(
        self, ctx: ExporterContext, product_id: str
    ) -> tuple[Product, list[BomLine]]:
        """Return the product and its BOM lines.

        Args:
            ctx: The caller.
            product_id: Product id.

        Returns:
            The product and its lines in order.

        Raises:
            ResourceNotFoundError: If not found for this exporter.
        """
        product = self._repos.products.get(ctx.exporter_id, product_id)
        return product, self._repos.products.get_bom(ctx.exporter_id, product_id)

    def upload(
        self,
        ctx: ExporterContext,
        product_id: str,
        upload: UploadedFile,
        dry_run: bool,
    ) -> BomUploadOutcome:
        """Parse a BOM file; unless a dry run, replace the stored BOM.

        Args:
            ctx: The caller.
            product_id: Product id.
            upload: The file.
            dry_run: When True, validate and preview only.

        Returns:
            Parsed lines, row errors and whether the BOM was saved.

        Raises:
            ResourceNotFoundError: If the product is not found for this exporter.
            PayloadTooLargeError: If the file exceeds the size limit.
            BusinessRuleViolationError: If the file type is not supported.
            FieldValidationError: If saving was requested and rows have errors.
        """
        product = self._repos.products.get(ctx.exporter_id, product_id)
        self._check_file(upload)
        parsed = self._parse(upload)
        if dry_run:
            return BomUploadOutcome(
                parsed.lines, parsed.errors, parsed.row_count, False
            )
        if parsed.errors:
            raise FieldValidationError(
                "BOM has row errors",
                [_row_field_error(e) for e in parsed.errors],
                ApiErrorCode.BOM_HAS_ERRORS,
            )
        extension = upload.filename.lower().rsplit(".", 1)[-1]
        upload_id = self._runtime.new_id()
        object_name = f"uploads/{ctx.exporter_id}/{product_id}/{upload_id}.{extension}"
        self._runtime.blobs.put(object_name, upload.content, upload.content_type)
        self._save(ctx, product, parsed.lines, "file upload")
        return BomUploadOutcome(parsed.lines, [], parsed.row_count, True)

    def replace_lines(
        self, ctx: ExporterContext, product_id: str, lines: list[BomLineInput]
    ) -> list[BomLine]:
        """Replace the BOM with confirmed lines sent as JSON.

        Args:
            ctx: The caller.
            product_id: Product id.
            lines: Validated lines.

        Returns:
            The stored lines.

        Raises:
            ResourceNotFoundError: If not found for this exporter.
            FieldValidationError: If an HS code is not in the nomenclature.
        """
        product = self._repos.products.get(ctx.exporter_id, product_id)
        unknown = [
            {
                "field": f"lines.{i}.hs_code",
                "code": FieldErrorCode.INVALID,
                "message": f"Invalid lines.{i}.hs_code: the code is not in the list.",
            }
            for i, line in enumerate(lines)
            if line.hs_code and not self._catalog.exists(line.hs_code)
        ]
        if unknown:
            raise FieldValidationError("Unknown HS code", unknown, "VALIDATION_ERROR")
        stored = [_to_bom_line(i, line) for i, line in enumerate(lines, start=1)]
        self._save(ctx, product, stored, "manual entry")
        return stored

    def _check_file(self, upload: UploadedFile) -> None:
        if len(upload.content) > self._runtime.settings.MAX_UPLOAD_BYTES:
            raise PayloadTooLargeError(
                "BOM file too large", ApiErrorCode.PAYLOAD_TOO_LARGE
            )
        name = upload.filename.lower()
        allowed_type = upload.content_type.split(";")[0] in ALLOWED_BOM_CONTENT_TYPES
        if not name.endswith(_EXTENSIONS) or not allowed_type:
            raise BusinessRuleViolationError(
                "Unsupported BOM file type", ApiErrorCode.UNSUPPORTED_FILE_TYPE
            )

    def _parse(self, upload: UploadedFile) -> ParseResult:
        try:
            rows = read_rows(upload.content, upload.filename)
        except UnsupportedFileError as error:
            raise BusinessRuleViolationError(
                "Unreadable BOM file", ApiErrorCode.UNSUPPORTED_FILE_TYPE
            ) from error
        return parse_bom(rows, self._catalog.exists)

    def _save(
        self, ctx: ExporterContext, product: Product, lines: list[BomLine], source: str
    ) -> None:
        now = self._runtime.clock()
        self._repos.products.replace_bom(ctx.exporter_id, product.product_id, lines)
        self._repos.products.save(
            product.model_copy(
                update={
                    "bom_line_count": len(lines),
                    "bom_updated_at": now,
                    "updated_at": now,
                }
            )
        )
        canonical = json.dumps(
            [line.model_dump(mode="json") for line in lines], sort_keys=True
        )
        self._audit.record(
            ctx,
            product.product_id,
            AuditEventType.BOM_REPLACED,
            f"Bill of materials replaced ({len(lines)} lines, {source})",
            {
                "line_count": len(lines),
                "sha256": hashlib.sha256(canonical.encode()).hexdigest(),
            },
        )
        logger.info(
            "BOM replaced",
            extra={
                "exporter_id": ctx.exporter_id,
                "product_id": product.product_id,
                "line_count": len(lines),
            },
        )


def _row_field_error(error: RowError) -> dict[str, str]:
    return {
        "field": f"rows.{error.row}.{error.column}",
        "code": error.code,
        "message": error.message,
    }


def _to_bom_line(line_no: int, line: BomLineInput) -> BomLine:
    return BomLine(
        line_no=line_no,
        material=line.material,
        hs6=line.hs_code,
        quantity=str(line.quantity.normalize()),
        value_paise=rupees_to_paise(line.value_inr),
        origin_country=line.origin_country,
        supplier=line.supplier,
        evidence=line.origin_evidence,
        declaration_expiry=line.declaration_expiry,
    )
