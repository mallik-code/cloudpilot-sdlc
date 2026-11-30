"""Run and read origin assessments (FR-5, FR-6, FR-8), idempotently."""

from __future__ import annotations

import logging
from datetime import timedelta

from app.constants import ApiErrorCode, AuditEventType
from app.engine.evaluator import assess
from app.exceptions.exceptions import (
    BusinessRuleViolationError,
    ResourceAlreadyExistsError,
    ResourceNotFoundError,
)
from app.helpers.pagination import paginate
from app.models.assessment import Assessment
from app.models.domain import ExporterContext, IdempotencyRecord, Product
from app.services.assessment_builder import (
    AssessmentHeader,
    build_assessment,
    build_engine_input,
)
from app.services.audit_trail import AuditTrail, actor_of
from app.services.context import Repositories, Runtime
from app.services.rules_service import RulesService, rule_view

logger = logging.getLogger(__name__)


class AssessmentService:
    """Runs the deterministic engine and stores immutable assessments."""

    def __init__(
        self,
        repos: Repositories,
        runtime: Runtime,
        audit: AuditTrail,
        rules: RulesService,
    ) -> None:
        self._repos = repos
        self._runtime = runtime
        self._audit = audit
        self._rules = rules

    def run(
        self, ctx: ExporterContext, product_id: str, idempotency_key: str | None
    ) -> tuple[Assessment, bool]:
        """Run the origin check for a product.

        A repeated Idempotency-Key within the configured window returns the
        original assessment instead of creating another.

        Args:
            ctx: The caller.
            product_id: Product id.
            idempotency_key: Optional client-generated key.

        Returns:
            The assessment and whether it was newly created.

        Raises:
            ResourceNotFoundError: If the product is not found for this exporter.
            BusinessRuleViolationError: If the HS code is unconfirmed, the BOM is
                empty, or no rule covers the code.
        """
        product = self._repos.products.get(ctx.exporter_id, product_id)
        assessment_id = self._runtime.new_id()
        if idempotency_key:
            previous = self._claim(ctx, idempotency_key, assessment_id)
            if previous is not None:
                return previous, False
        try:
            assessment = self._assess(ctx, product, assessment_id)
        except Exception:
            if idempotency_key:
                self._repos.assessments.release_idempotency(
                    ctx.exporter_id, idempotency_key
                )
            raise
        return assessment, True

    def get(self, ctx: ExporterContext, assessment_id: str) -> Assessment:
        """Return one stored assessment.

        Args:
            ctx: The caller.
            assessment_id: Assessment id.

        Returns:
            The assessment.

        Raises:
            ResourceNotFoundError: If not found for this exporter.
        """
        return self._repos.assessments.get(ctx.exporter_id, assessment_id)

    def list_for_product(
        self, ctx: ExporterContext, product_id: str, page: tuple[str | None, int]
    ) -> tuple[list[Assessment], str | None]:
        """Return one page of a product's assessment history, newest first.

        Args:
            ctx: The caller.
            product_id: Product id.
            page: (cursor, limit).

        Returns:
            The page and the next cursor.

        Raises:
            ResourceNotFoundError: If the product is not found for this exporter.
        """
        self._repos.products.get(ctx.exporter_id, product_id)
        items = self._repos.assessments.list_for_product(ctx.exporter_id, product_id)
        cursor, limit = page
        return paginate(items, cursor, limit)

    def _claim(
        self, ctx: ExporterContext, key: str, assessment_id: str
    ) -> Assessment | None:
        now = self._runtime.clock()
        record = IdempotencyRecord(
            key=key,
            exporter_id=ctx.exporter_id,
            assessment_id=assessment_id,
            created_at=now,
        )
        existing = self._repos.assessments.claim_idempotency(record)
        if existing is None:
            return None
        ttl = timedelta(hours=self._runtime.settings.IDEMPOTENCY_TTL_HOURS)
        if now - existing.created_at > ttl:
            self._repos.assessments.release_idempotency(ctx.exporter_id, key)
            self._repos.assessments.claim_idempotency(record)
            return None
        try:
            return self._repos.assessments.get(ctx.exporter_id, existing.assessment_id)
        except ResourceNotFoundError as error:
            raise ResourceAlreadyExistsError(
                "Assessment with this key is still running",
                ApiErrorCode.IDEMPOTENCY_IN_PROGRESS,
            ) from error

    def _assess(
        self, ctx: ExporterContext, product: Product, assessment_id: str
    ) -> Assessment:
        if product.confirmed_hs6 is None:
            raise BusinessRuleViolationError(
                "HS code not confirmed", ApiErrorCode.HS_CODE_NOT_CONFIRMED
            )
        lines = self._repos.products.get_bom(ctx.exporter_id, product.product_id)
        if not lines:
            raise BusinessRuleViolationError("BOM is empty", ApiErrorCode.BOM_MISSING)
        try:
            rule, agreement = self._rules.find(product.agreement, product.confirmed_hs6)
        except ResourceNotFoundError as error:
            raise BusinessRuleViolationError(
                "No rule covers the HS code", ApiErrorCode.RULE_NOT_FOUND
            ) from error
        now = self._runtime.clock()
        engine_input = build_engine_input(product, lines, rule, agreement, now.date())
        result = assess(engine_input)
        header = AssessmentHeader(assessment_id, ctx.exporter_id, now, actor_of(ctx))
        assessment = build_assessment(
            header, product, lines, rule_view(rule, agreement), (engine_input, result)
        )
        self._repos.assessments.create(assessment)
        self._repos.products.save(
            product.model_copy(
                update={
                    "latest_assessment_id": assessment_id,
                    "latest_verdict": result.verdict,
                    "last_checked_at": now,
                }
            )
        )
        self._audit.record(
            ctx,
            product.product_id,
            AuditEventType.ASSESSMENT_CREATED,
            f"Origin check: {result.verdict.value} under rule {rule.id}",
            {"assessment_id": assessment_id, "verdict": result.verdict.value},
        )
        logger.info(
            "Assessment created",
            extra={
                "exporter_id": ctx.exporter_id,
                "product_id": product.product_id,
                "assessment_id": assessment_id,
                "verdict": result.verdict.value,
            },
        )
        return assessment
