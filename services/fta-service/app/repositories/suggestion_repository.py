"""Persistence for HS-code suggestions and the human choice made on them."""

from app.constants import Collections
from app.exceptions.exceptions import ResourceNotFoundError
from app.models.domain import HsSuggestion
from app.repositories.document_store import DocumentStore
from app.repositories.paths import exporter_collection


class SuggestionRepository:
    """Reads and writes HS suggestions within one exporter."""

    def __init__(self, store: DocumentStore) -> None:
        self._store = store

    def save(self, suggestion: HsSuggestion) -> None:
        """Create or overwrite a suggestion.

        Args:
            suggestion: Record to persist.
        """
        path = exporter_collection(suggestion.exporter_id, Collections.HS_SUGGESTIONS)
        self._store.set(
            (*path, suggestion.suggestion_id), suggestion.model_dump(mode="json")
        )

    def get(self, exporter_id: str, suggestion_id: str) -> HsSuggestion:
        """Return one suggestion.

        Args:
            exporter_id: Owner.
            suggestion_id: Suggestion id.

        Returns:
            The suggestion.

        Raises:
            ResourceNotFoundError: If it does not exist for this exporter.
        """
        path = exporter_collection(exporter_id, Collections.HS_SUGGESTIONS)
        document = self._store.get((*path, suggestion_id))
        if document is None:
            raise ResourceNotFoundError(
                "suggestion", "Suggestion not found", {"suggestion_id": suggestion_id}
            )
        return HsSuggestion.model_validate(document)
