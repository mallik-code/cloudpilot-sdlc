"""Origin worksheet (JSON/PDF) and DGFT hand-off payload (FR-7, FR-10)."""

from __future__ import annotations

import logging
from typing import Any

from app.constants import DESTINATION_UK, DISCLAIMER
from app.models.api import DgftExporter, DgftPayload, DgftProduct
from app.models.assessment import Assessment
from app.models.domain import ExporterContext
from app.services.context import Repositories, Runtime
from app.services.exporter_service import ExporterService
from app.services.worksheet_pdf import render_worksheet_pdf

logger = logging.getLogger(__name__)
DGFT_SCHEMA_VERSION = "fta-dgft-handoff/1"
WORKSHEET_SCHEMA_VERSION = "fta-worksheet/1"


class WorksheetService:
    """Produces downloadable documents for a stored assessment."""

    def __init__(
        self, repos: Repositories, runtime: Runtime, exporters: ExporterService
    ) -> None:
        self._repos = repos
        self._runtime = runtime
        self._exporters = exporters

    def worksheet_json(
        self, ctx: ExporterContext, assessment_id: str
    ) -> dict[str, Any]:
        """Return the worksheet document as JSON-ready data.

        Args:
            ctx: The caller.
            assessment_id: Assessment id.

        Returns:
            The worksheet, with schema and version stamps.

        Raises:
            ResourceNotFoundError: If not found for this exporter.
        """
        assessment = self._repos.assessments.get(ctx.exporter_id, assessment_id)
        document = assessment.model_dump(mode="json", exclude={"exporter_id"})
        return {"schema_version": WORKSHEET_SCHEMA_VERSION, **document}

    def worksheet_pdf(
        self, ctx: ExporterContext, assessment_id: str
    ) -> tuple[bytes, str]:
        """Return the worksheet PDF, rendering and storing it on first request.

        Args:
            ctx: The caller.
            assessment_id: Assessment id.

        Returns:
            PDF bytes and a download file name.

        Raises:
            ResourceNotFoundError: If not found for this exporter.
            UpstreamServiceError: If object storage fails.
        """
        assessment = self._repos.assessments.get(ctx.exporter_id, assessment_id)
        object_name = f"worksheets/{ctx.exporter_id}/{assessment_id}.pdf"
        content = self._runtime.blobs.get(object_name)
        if content is None:
            content = render_worksheet_pdf(assessment)
            self._runtime.blobs.put(object_name, content, "application/pdf")
            logger.info(
                "Worksheet rendered",
                extra={"exporter_id": ctx.exporter_id, "assessment_id": assessment_id},
            )
        return content, _file_name(assessment, "pdf")

    def dgft_payload(self, ctx: ExporterContext, assessment_id: str) -> DgftPayload:
        """Return the hand-off JSON for a certificate-of-origin application.

        Args:
            ctx: The caller.
            assessment_id: Assessment id.

        Returns:
            The payload. It is never submitted by this service.

        Raises:
            ResourceNotFoundError: If not found for this exporter.
        """
        assessment = self._repos.assessments.get(ctx.exporter_id, assessment_id)
        exporter = self._exporters.get_profile(ctx)
        return DgftPayload(
            schema_version=DGFT_SCHEMA_VERSION,
            status="DRAFT_NOT_SUBMITTED",
            agreement=assessment.product.agreement,
            destination_country=DESTINATION_UK,
            exporter=DgftExporter(name=exporter.name, iec=exporter.iec),
            product=DgftProduct(
                description=assessment.product.description,
                hs6=assessment.product.hs6,
                fob_inr=assessment.product.fob_inr,
            ),
            origin_criterion=assessment.rule.criteria_label,
            rule_id=assessment.rule.rule_id,
            verdict=assessment.verdict,
            assessment_id=assessment.assessment_id,
            assessed_at=assessment.created_at,
            rules_version=assessment.rules_version,
            engine_version=assessment.engine_version,
            disclaimer=DISCLAIMER,
        )


def worksheet_file_name(assessment_id: str, extension: str) -> str:
    """Return a safe download file name built only from ids.

    Args:
        assessment_id: Assessment id.
        extension: ``pdf`` or ``json``.

    Returns:
        File name.
    """
    return f"origin-worksheet-{assessment_id[:8]}.{extension}"


def _file_name(assessment: Assessment, extension: str) -> str:
    return worksheet_file_name(assessment.assessment_id, extension)
