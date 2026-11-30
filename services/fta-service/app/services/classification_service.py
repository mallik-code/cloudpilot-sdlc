"""HS suggestions (AI) and human confirmation, stored separately (FR-3, FR-8)."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from app.ai.gateway import AiGateway, RawHsCandidate
from app.constants import ApiErrorCode, AuditEventType, HsSource, Limits
from app.engine.formatting import format_hs
from app.exceptions.exceptions import BusinessRuleViolationError
from app.models.api import ClassifyRequest, ConfirmHsRequest
from app.models.domain import ExporterContext, HsCandidate, HsSuggestion, Product
from app.repositories.hs_catalog_repository import HsCatalogRepository
from app.services.audit_trail import AuditTrail, actor_of
from app.services.context import Repositories, Runtime

logger = logging.getLogger(__name__)
SHORTLIST_SIZE = 12


@dataclass(frozen=True)
class ClassificationTools:
    """The catalogue and model the service needs."""

    catalog: HsCatalogRepository
    ai: AiGateway


class ClassificationService:
    """Suggests HS codes and records the code a person confirms."""

    def __init__(
        self,
        repos: Repositories,
        runtime: Runtime,
        audit: AuditTrail,
        tools: ClassificationTools,
    ) -> None:
        self._repos = repos
        self._runtime = runtime
        self._audit = audit
        self._tools = tools

    def suggest(self, ctx: ExporterContext, request: ClassifyRequest) -> HsSuggestion:
        """Return up to three validated HS6 suggestions and store them.

        Codes not in the HS nomenclature are dropped. Nothing is chosen here.

        Args:
            ctx: The caller.
            request: Description and optional product id.

        Returns:
            The stored suggestion.

        Raises:
            ResourceNotFoundError: If the product is not found for this exporter.
            UpstreamServiceError: If the model fails.
        """
        if request.product_id:
            self._repos.products.get(ctx.exporter_id, request.product_id)
        shortlist = self._tools.catalog.search(request.description, SHORTLIST_SIZE)
        started = time.monotonic()
        raw, meta = self._tools.ai.suggest_hs(request.description, shortlist)
        duration_ms = int((time.monotonic() - started) * 1000)
        candidates, dropped = self._validate(raw)
        suggestion = HsSuggestion(
            suggestion_id=self._runtime.new_id(),
            exporter_id=ctx.exporter_id,
            product_id=request.product_id,
            input_text=request.description,
            candidates=candidates,
            dropped_codes=dropped,
            model_id=meta.model_id,
            prompt_version=meta.prompt_version,
            created_at=self._runtime.clock(),
        )
        self._repos.suggestions.save(suggestion)
        output = {
            "candidates": [c.model_dump() for c in candidates],
            "dropped": dropped,
        }
        self._audit.record_ai_call(
            ctx, "classify", request.description.encode(), (meta, output, duration_ms)
        )
        if request.product_id:
            codes = ", ".join(format_hs(c.code) for c in candidates) or "none"
            self._audit.record(
                ctx,
                request.product_id,
                AuditEventType.HS_SUGGESTED,
                f"AI suggested HS codes: {codes}",
                {"suggestion_id": suggestion.suggestion_id, "model_id": meta.model_id},
            )
        return suggestion

    def confirm(
        self, ctx: ExporterContext, product_id: str, request: ConfirmHsRequest
    ) -> Product:
        """Record the HS code a person chose for the product, with who and when.

        Args:
            ctx: The caller.
            product_id: Product id.
            request: Chosen code, its source and the suggestion it came from.

        Returns:
            The updated product.

        Raises:
            ResourceNotFoundError: If the product or suggestion is not found.
            BusinessRuleViolationError: If the code is unknown or was not suggested.
        """
        product = self._repos.products.get(ctx.exporter_id, product_id)
        if not self._tools.catalog.exists(request.hs6):
            raise BusinessRuleViolationError(
                "HS code not in nomenclature", ApiErrorCode.HS_CODE_UNKNOWN
            )
        now = self._runtime.clock()
        if request.suggestion_id:
            self._mark_chosen(ctx, request, now)
        source = HsSource(request.source)
        updated = product.model_copy(
            update={
                "confirmed_hs6": request.hs6,
                "hs_source": source,
                "hs_confirmed_by": actor_of(ctx),
                "hs_confirmed_at": now,
                "hs_suggestion_id": request.suggestion_id,
                "updated_at": now,
            }
        )
        self._repos.products.save(updated)
        self._audit.record(
            ctx,
            product_id,
            AuditEventType.HS_CONFIRMED,
            f"HS code {format_hs(request.hs6)} confirmed ({source.value})",
            {"hs6": request.hs6, "suggestion_id": request.suggestion_id},
        )
        return updated

    def _mark_chosen(
        self, ctx: ExporterContext, request: ConfirmHsRequest, now: object
    ) -> None:
        suggestion = self._repos.suggestions.get(
            ctx.exporter_id, str(request.suggestion_id)
        )
        offered = {c.code for c in suggestion.candidates}
        if (
            request.source == HsSource.AI_SUGGESTION.value
            and request.hs6 not in offered
        ):
            raise BusinessRuleViolationError(
                "Code was not suggested", ApiErrorCode.HS_CODE_NOT_SUGGESTED
            )
        self._repos.suggestions.save(
            suggestion.model_copy(
                update={
                    "chosen_code": request.hs6,
                    "chosen_by": actor_of(ctx),
                    "chosen_at": now,
                }
            )
        )

    def _validate(
        self, raw: list[RawHsCandidate]
    ) -> tuple[list[HsCandidate], list[str]]:
        threshold_free: list[HsCandidate] = []
        dropped: list[str] = []
        seen: set[str] = set()
        for item in raw:
            description = self._tools.catalog.describe(item.code)
            if description is None or item.code in seen:
                dropped.append(item.code)
                continue
            seen.add(item.code)
            threshold_free.append(
                HsCandidate(
                    code=item.code,
                    description=description,
                    confidence=min(max(item.confidence, 0.0), 1.0),
                    reason=item.reason[:300] or "No reason given.",
                )
            )
        return threshold_free[: Limits.HS_SUGGESTIONS], dropped
