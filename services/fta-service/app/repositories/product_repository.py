"""Persistence for products and their bills of materials."""

from app.constants import Collections
from app.exceptions.exceptions import ResourceNotFoundError
from app.models.domain import BomLine, Product
from app.repositories.document_store import DocumentStore
from app.repositories.paths import (
    exporter_collection,
    product_collection,
    product_path,
)


class ProductRepository:
    """Reads and writes products and BOM lines, always within one exporter."""

    def __init__(self, store: DocumentStore) -> None:
        self._store = store

    def list_active(self, exporter_id: str) -> list[Product]:
        """Return the exporter's products that are not deleted, newest first.

        Args:
            exporter_id: Owner.

        Returns:
            Products sorted by creation time, newest first.
        """
        path = exporter_collection(exporter_id, Collections.PRODUCTS)
        products = [Product.model_validate(d) for d in self._store.list(path)]
        active = [p for p in products if p.deleted_at is None]
        return sorted(active, key=lambda p: (p.created_at, p.product_id), reverse=True)

    def get(self, exporter_id: str, product_id: str) -> Product:
        """Return one active product.

        Args:
            exporter_id: Owner.
            product_id: Product id.

        Returns:
            The product.

        Raises:
            ResourceNotFoundError: If absent, deleted, or owned by someone else.
        """
        document = self._store.get(product_path(exporter_id, product_id))
        product = Product.model_validate(document) if document else None
        if product is None or product.deleted_at is not None:
            raise ResourceNotFoundError(
                "product", "Product not found", {"product_id": product_id}
            )
        return product

    def create(self, product: Product) -> None:
        """Create a product.

        Args:
            product: New product.
        """
        path = product_path(product.exporter_id, product.product_id)
        self._store.create(path, product.model_dump(mode="json"))

    def save(self, product: Product) -> None:
        """Overwrite a product.

        Args:
            product: Updated product.
        """
        path = product_path(product.exporter_id, product.product_id)
        self._store.set(path, product.model_dump(mode="json"))

    def get_bom(self, exporter_id: str, product_id: str) -> list[BomLine]:
        """Return the product's BOM lines in line order.

        Args:
            exporter_id: Owner.
            product_id: Product id.

        Returns:
            BOM lines sorted by line number.
        """
        path = product_collection(exporter_id, product_id, Collections.BOM_LINES)
        lines = [BomLine.model_validate(d) for d in self._store.list(path)]
        return sorted(lines, key=lambda line: line.line_no)

    def replace_bom(
        self, exporter_id: str, product_id: str, lines: list[BomLine]
    ) -> None:
        """Replace the product's whole BOM.

        Args:
            exporter_id: Owner.
            product_id: Product id.
            lines: New lines.
        """
        path = product_collection(exporter_id, product_id, Collections.BOM_LINES)
        documents = {
            f"{line.line_no:04d}": line.model_dump(mode="json") for line in lines
        }
        self._store.replace_collection(path, documents)
