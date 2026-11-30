"""Helpers that write the append-only audit trail and the model-call log."""

from __future__ import annotations

import hashlib
import logging
from typing import Any

from app.ai.gateway import CallMeta
from app.constants import AuditEventType
from app.models.domain import AiCallRecord, AuditEvent, ExporterContext
from app.services.context import Repositories, Runtime

logger = logging.getLogger(__name__)


def actor_of(ctx: ExporterContext) -> str:
    """Return the human-readable actor stored in audit records.

    Args:
        ctx: The signed-in caller.

    Returns:
        Email when known, else the exporter id.
    """
    return ctx.email or ctx.exporter_id


class AuditTrail:
    """Writes audit events and model-call records."""

    def __init__(self, repos: Repositories, runtime: Runtime) -> None:
        self._repos = repos
        self._runtime = runtime

    def record(
        self,
        ctx: ExporterContext,
        product_id: str,
        event_type: AuditEventType,
        summary: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Append one audit event. Callers pass no prices or supplier names.

        Args:
            ctx: The caller.
            product_id: Product the event belongs to.
            event_type: What happened.
            summary: One readable sentence.
            details: Safe structured context (ids, counts, codes).
        """
        event = AuditEvent(
            event_id=self._runtime.new_id(),
            exporter_id=ctx.exporter_id,
            product_id=product_id,
            event_type=event_type,
            actor=actor_of(ctx),
            at=self._runtime.clock(),
            summary=summary,
            details=details or {},
        )
        self._repos.audits.append(event)

    def record_ai_call(
        self,
        ctx: ExporterContext,
        purpose: str,
        model_input: bytes,
        call: tuple[CallMeta, dict[str, Any], int],
    ) -> None:
        """Store one model call: model id, prompt version, input hash, output.

        Args:
            ctx: The caller.
            purpose: ``classify``, ``extract`` or ``ask``.
            model_input: Raw input, hashed and never stored.
            call: (provenance, output, duration in ms).
        """
        meta, output, duration_ms = call
        record = AiCallRecord(
            call_id=self._runtime.new_id(),
            exporter_id=ctx.exporter_id,
            purpose=purpose,
            model_id=meta.model_id,
            prompt_version=meta.prompt_version,
            input_sha256=hashlib.sha256(model_input).hexdigest(),
            output=output,
            duration_ms=duration_ms,
            at=self._runtime.clock(),
        )
        self._repos.ai_calls.append(record)
        logger.info(
            "AI call recorded",
            extra={
                "purpose": purpose,
                "model_id": meta.model_id,
                "prompt_version": meta.prompt_version,
                "duration_ms": duration_ms,
                "exporter_id": ctx.exporter_id,
            },
        )
