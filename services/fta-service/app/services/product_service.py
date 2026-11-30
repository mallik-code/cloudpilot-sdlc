"""Products: list, create, update, soft delete, audit trail (FR-1, FR-8)."""

from __future__ import annotations

import logging

from app.constants import AuditEventType, FieldErrorCode
from app.exceptions.exceptions import FieldValidationError
from app.helpers.money import rupees_to_paise
from app.helpers.pagination import paginate
from app.models.api import CreateProductRequest, UpdateProductRequest
from app.models.domain import AuditEvent, ExporterContext, Product
from app.services.audit_trail import AuditTrail
from app.services.context import Repositories, Runtime

logger = logging.getLogger(__name__)


class ProductService:
    """Business rules for products."""

    def __init__(
        self, repos: Repositories, runtime: Runtime, audit: AuditTrail
    ) -> None:
        self._repos = repos
        self._runtime = runtime
        self._audit = audit

    def list_products(
        self, ctx: ExporterContext, cursor: str | None, limit: int
    ) -> tuple[list[Product], str | None]:
        """Return one page of the caller's products, newest first.

        Args:
            ctx: The caller.
            cursor: Opaque cursor from a previous page, or None.
            limit: Page size.

        Returns:
            The page and the next cursor (None on the last page).

        Raises:
            FieldValidationError: If the cursor is malformed.
        """
        products = self._repos.products.list_active(ctx.exporter_id)
        return paginate(products, cursor, limit)

    def get_product(self, ctx: ExporterContext, product_id: str) -> Product:
        """Return one of the caller's products.

        Args:
            ctx: The caller.
            product_id: Product id.

        Returns:
            The product.

        Raises:
            ResourceNotFoundError: If not found for this exporter.
        """
        return self._repos.products.get(ctx.exporter_id, product_id)

    def create_product(
        self, ctx: ExporterContext, request: CreateProductRequest
    ) -> Product:
        """Create a product for the caller.

        Args:
            ctx: The caller.
            request: Validated fields.

        Returns:
            The new product.
        """
        now = self._runtime.clock()
        product = Product(
            product_id=self._runtime.new_id(),
            exporter_id=ctx.exporter_id,
            name=request.name,
            description=request.description,
            declared_hs6=request.declared_hs6,
            fob_paise=rupees_to_paise(request.fob_inr),
            ex_works_paise=rupees_to_paise(request.ex_works_inr),
            destination=request.destination,
            created_at=now,
            updated_at=now,
        )
        self._repos.products.create(product)
        self._audit.record(
            ctx, product.product_id, AuditEventType.PRODUCT_CREATED, "Product created"
        )
        logger.info(
            "Product created",
            extra={"exporter_id": ctx.exporter_id, "product_id": product.product_id},
        )
        return product

    def update_product(
        self, ctx: ExporterContext, product_id: str, request: UpdateProductRequest
    ) -> Product:
        """Apply a partial update. Changing values re-opens the check step.

        Args:
            ctx: The caller.
            product_id: Product id.
            request: Fields to change.

        Returns:
            The updated product.

        Raises:
            ResourceNotFoundError: If not found for this exporter.
            FieldValidationError: If ex-works would exceed FOB.
        """
        product = self._repos.products.get(ctx.exporter_id, product_id)
        changes = _product_changes(request)
        if not changes:
            return product
        updated = product.model_copy(update=changes)
        if updated.ex_works_paise > updated.fob_paise:
            raise FieldValidationError(
                "Ex-works above FOB",
                [
                    {
                        "field": "ex_works_inr",
                        "code": FieldErrorCode.RANGE,
                        "message": (
                            "Invalid ex_works_inr: must not be more than fob_inr."
                        ),
                    }
                ],
                "VALIDATION_ERROR",
            )
        updated = updated.model_copy(update={"updated_at": self._runtime.clock()})
        self._repos.products.save(updated)
        self._audit.record(
            ctx,
            product_id,
            AuditEventType.PRODUCT_UPDATED,
            "Product updated",
            {"fields": sorted(request.model_dump(exclude_unset=True))},
        )
        return updated

    def delete_product(self, ctx: ExporterContext, product_id: str) -> None:
        """Soft-delete a product; its assessments are kept.

        Args:
            ctx: The caller.
            product_id: Product id.

        Raises:
            ResourceNotFoundError: If not found for this exporter.
        """
        product = self._repos.products.get(ctx.exporter_id, product_id)
        now = self._runtime.clock()
        self._repos.products.save(
            product.model_copy(update={"deleted_at": now, "updated_at": now})
        )
        logger.info(
            "Product deleted",
            extra={"exporter_id": ctx.exporter_id, "product_id": product_id},
        )

    def list_audit(self, ctx: ExporterContext, product_id: str) -> list[AuditEvent]:
        """Return the product's audit trail, oldest first.

        Args:
            ctx: The caller.
            product_id: Product id.

        Returns:
            Audit events.

        Raises:
            ResourceNotFoundError: If not found for this exporter.
        """
        self._repos.products.get(ctx.exporter_id, product_id)
        return self._repos.audits.list(ctx.exporter_id, product_id)


def _product_changes(request: UpdateProductRequest) -> dict[str, object]:
    raw = request.model_dump(exclude_unset=True)
    changes: dict[str, object] = {
        key: raw[key] for key in ("name", "description", "declared_hs6") if key in raw
    }
    if request.fob_inr is not None:
        changes["fob_paise"] = rupees_to_paise(request.fob_inr)
    if request.ex_works_inr is not None:
        changes["ex_works_paise"] = rupees_to_paise(request.ex_works_inr)
    return changes
