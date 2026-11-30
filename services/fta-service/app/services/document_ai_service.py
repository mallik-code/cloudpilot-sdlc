"""Document extraction (FR-11) and rules Q&A with citations (FR-12)."""

from __future__ import annotations

import logging
import time
from dataclasses import asdict

from app.ai.gateway import AiGateway, ExtractionResult, GroundedAnswer, Passage
from app.constants import (
    ALLOWED_EXTRACT_CONTENT_TYPES,
    NOT_FOUND_IN_AGREEMENT,
    ApiErrorCode,
    Limits,
)
from app.exceptions.exceptions import BusinessRuleViolationError, PayloadTooLargeError
from app.models.domain import ExporterContext
from app.repositories.passage_repository import PassageRepository
from app.services.audit_trail import AuditTrail
from app.services.bom_service import UploadedFile
from app.services.context import Runtime

logger = logging.getLogger(__name__)


class DocumentAiService:
    """AI reads documents and answers from passages. It never decides origin."""

    def __init__(
        self,
        runtime: Runtime,
        audit: AuditTrail,
        ai: AiGateway,
        passages: PassageRepository,
    ) -> None:
        self._runtime = runtime
        self._audit = audit
        self._ai = ai
        self._passages = passages

    def extract(
        self, ctx: ExporterContext, upload: UploadedFile
    ) -> tuple[ExtractionResult, str, str]:
        """Read candidate BOM lines from an invoice or declaration. Saves nothing.

        Args:
            ctx: The caller.
            upload: PDF or image.

        Returns:
            The extraction, model id and prompt version.

        Raises:
            PayloadTooLargeError: If the file is too large.
            BusinessRuleViolationError: If the file type is not supported.
            UpstreamServiceError: If the model fails.
        """
        if len(upload.content) > self._runtime.settings.MAX_UPLOAD_BYTES:
            raise PayloadTooLargeError(
                "Document too large", ApiErrorCode.PAYLOAD_TOO_LARGE
            )
        content_type = upload.content_type.split(";")[0]
        if content_type not in ALLOWED_EXTRACT_CONTENT_TYPES:
            raise BusinessRuleViolationError(
                "Unsupported document type", ApiErrorCode.UNSUPPORTED_DOCUMENT_TYPE
            )
        started = time.monotonic()
        result, meta = self._ai.extract(upload.content, content_type)
        duration_ms = int((time.monotonic() - started) * 1000)
        output = {
            "document_type": result.document_type,
            "line_count": len(result.lines),
        }
        self._audit.record_ai_call(
            ctx, "extract", upload.content, (meta, output, duration_ms)
        )
        return result, meta.model_id, meta.prompt_version

    def ask(
        self, ctx: ExporterContext, question: str
    ) -> tuple[GroundedAnswer, list[Passage], str, str]:
        """Answer from retrieved agreement passages only, or decline.

        Args:
            ctx: The caller.
            question: The question.

        Returns:
            The answer, the cited passages in citation order, model id and
            prompt version.

        Raises:
            UpstreamServiceError: If the model fails.
        """
        passages = self._passages.search(question, Limits.ASK_PASSAGES)
        started = time.monotonic()
        answer, meta = self._ai.answer(question, passages)
        duration_ms = int((time.monotonic() - started) * 1000)
        offered = {p.passage_id: p for p in passages}
        cited = [offered[i] for i in dict.fromkeys(answer.cited_ids) if i in offered]
        if not answer.is_found or not cited:
            answer = GroundedAnswer(NOT_FOUND_IN_AGREEMENT, (), False)
            cited = []
        output = asdict(answer)
        self._audit.record_ai_call(
            ctx, "ask", question.encode(), (meta, output, duration_ms)
        )
        return answer, cited, meta.model_id, meta.prompt_version
