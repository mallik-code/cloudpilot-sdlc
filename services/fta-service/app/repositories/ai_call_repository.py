"""Log of model calls: model id, prompt version, input hash and output."""

from app.constants import Collections
from app.models.domain import AiCallRecord
from app.repositories.document_store import DocumentStore
from app.repositories.paths import exporter_collection


class AiCallRepository:
    """Appends model-call records."""

    def __init__(self, store: DocumentStore) -> None:
        self._store = store

    def append(self, record: AiCallRecord) -> None:
        """Store one call record.

        Args:
            record: The call.
        """
        path = exporter_collection(record.exporter_id, Collections.AI_CALLS)
        self._store.create((*path, record.call_id), record.model_dump(mode="json"))
