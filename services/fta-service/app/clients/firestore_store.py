"""Firestore adapter for the DocumentStore port. Driver errors become domain errors."""

from __future__ import annotations

import logging
from typing import Any

from google.api_core import exceptions as gexc
from google.cloud import firestore

from app.exceptions.exceptions import DatabaseError, ResourceAlreadyExistsError
from app.repositories.document_store import DocPath, Document

logger = logging.getLogger(__name__)
_BATCH_LIMIT = 400  # Firestore allows 500 writes per batch; keep headroom


def _doc_ref(client: firestore.Client, path: DocPath) -> Any:
    return client.document(*path)


class FirestoreDocumentStore:
    """DocumentStore backed by Firestore (Native mode), using the sync client."""

    def __init__(self, client: firestore.Client) -> None:
        self._client = client

    def get(self, path: DocPath) -> Document | None:
        """Return one document, or None."""
        try:
            snapshot = _doc_ref(self._client, path).get()
        except gexc.GoogleAPICallError as error:
            raise _db_error("read", path) from error
        return snapshot.to_dict() if snapshot.exists else None

    def create(self, path: DocPath, document: Document) -> None:
        """Create a document; raise ResourceAlreadyExistsError if it exists."""
        try:
            _doc_ref(self._client, path).create(document)
        except gexc.AlreadyExists as error:
            raise ResourceAlreadyExistsError(
                "Document already exists", "CONFLICT", {"collection": path[-2]}
            ) from error
        except gexc.GoogleAPICallError as error:
            raise _db_error("create", path) from error

    def set(self, path: DocPath, document: Document) -> None:
        """Create or overwrite a document."""
        try:
            _doc_ref(self._client, path).set(document)
        except gexc.GoogleAPICallError as error:
            raise _db_error("write", path) from error

    def delete(self, path: DocPath) -> None:
        """Delete a document if it exists."""
        try:
            _doc_ref(self._client, path).delete()
        except gexc.GoogleAPICallError as error:
            raise _db_error("delete", path) from error

    def list(
        self, collection: DocPath, where: tuple[tuple[str, Any], ...] = ()
    ) -> list[Document]:
        """Return documents in a collection matching every equality filter."""
        query: Any = self._client.collection(*collection)
        for field, value in where:
            query = query.where(filter=firestore.FieldFilter(field, "==", value))
        try:
            return [snap.to_dict() for snap in query.stream()]
        except gexc.GoogleAPICallError as error:
            raise _db_error("query", collection) from error

    def replace_collection(
        self, collection: DocPath, documents: dict[str, Document]
    ) -> None:
        """Delete then rewrite a sub-collection in batches."""
        coll = self._client.collection(*collection)
        try:
            writes: list[tuple[str, Any, Document | None]] = [
                ("delete", snap.reference, None) for snap in coll.stream()
            ]
            writes += [("set", coll.document(i), d) for i, d in documents.items()]
            for start in range(0, len(writes), _BATCH_LIMIT):
                batch = self._client.batch()
                for kind, ref, document in writes[start : start + _BATCH_LIMIT]:
                    if kind == "delete":
                        batch.delete(ref)
                    else:
                        batch.set(ref, document or {})
                batch.commit()
        except gexc.GoogleAPICallError as error:
            raise _db_error("replace", collection) from error


def _db_error(operation: str, path: DocPath) -> DatabaseError:
    collection = path[-2] if len(path) % 2 == 0 else path[-1]
    logger.error(
        "Datastore operation failed",
        extra={"operation": operation, "collection": collection},
        exc_info=True,
    )
    return DatabaseError(
        "Datastore operation failed", "INTERNAL_ERROR", {"operation": operation}
    )
