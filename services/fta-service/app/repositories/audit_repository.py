"""Append-only audit trail per product (FR-8)."""

from app.constants import Collections
from app.models.domain import AuditEvent
from app.repositories.document_store import DocumentStore
from app.repositories.paths import product_collection


class AuditRepository:
    """Appends and lists audit events. There is no update or delete."""

    def __init__(self, store: DocumentStore) -> None:
        self._store = store

    def append(self, event: AuditEvent) -> None:
        """Append one event; `create` guarantees an event is never overwritten.

        Args:
            event: The event.
        """
        path = product_collection(
            event.exporter_id, event.product_id, Collections.AUDIT_EVENTS
        )
        self._store.create((*path, event.event_id), event.model_dump(mode="json"))

    def list(self, exporter_id: str, product_id: str) -> list[AuditEvent]:
        """Return the product's events, oldest first.

        Args:
            exporter_id: Owner.
            product_id: Product id.

        Returns:
            Events in time order.
        """
        path = product_collection(exporter_id, product_id, Collections.AUDIT_EVENTS)
        events = [AuditEvent.model_validate(d) for d in self._store.list(path)]
        return sorted(events, key=lambda e: (e.at, e.event_id))
