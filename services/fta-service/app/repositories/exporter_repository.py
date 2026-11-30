"""Persistence for exporter accounts."""

from app.models.domain import Exporter
from app.repositories.document_store import DocumentStore
from app.repositories.paths import exporter_path


class ExporterRepository:
    """Reads and writes exporter documents."""

    def __init__(self, store: DocumentStore) -> None:
        self._store = store

    def get(self, exporter_id: str) -> Exporter | None:
        """Return the exporter, or None when it has never signed in.

        Args:
            exporter_id: Verified user id.

        Returns:
            The exporter record or None.
        """
        document = self._store.get(exporter_path(exporter_id))
        return Exporter.model_validate(document) if document else None

    def save(self, exporter: Exporter) -> None:
        """Create or overwrite the exporter.

        Args:
            exporter: Record to persist.
        """
        self._store.set(
            exporter_path(exporter.exporter_id), exporter.model_dump(mode="json")
        )
