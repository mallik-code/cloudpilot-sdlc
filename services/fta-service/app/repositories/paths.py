"""Document paths. Every path is rooted at the exporter, so scoping is structural."""

from app.constants import Collections
from app.repositories.document_store import DocPath


def exporter_path(exporter_id: str) -> DocPath:
    """Return the path of the exporter document."""
    return (Collections.EXPORTERS, exporter_id)


def exporter_collection(exporter_id: str, collection: str) -> DocPath:
    """Return the path of a collection owned by the exporter."""
    return (*exporter_path(exporter_id), collection)


def product_path(exporter_id: str, product_id: str) -> DocPath:
    """Return the path of one product."""
    return (*exporter_collection(exporter_id, Collections.PRODUCTS), product_id)


def product_collection(exporter_id: str, product_id: str, collection: str) -> DocPath:
    """Return the path of a collection under one product."""
    return (*product_path(exporter_id, product_id), collection)
