"""Minimal document-store port used by repositories, plus an in-memory adapter.

Paths alternate collection and document ids, e.g.
``("exporters", "e1", "products", "p1")``. Every repository builds paths under
``exporters/{exporter_id}``, so isolation between exporters holds by construction.
"""

from __future__ import annotations

import copy
import threading
from typing import Any, Protocol

from app.exceptions.exceptions import ResourceAlreadyExistsError

DocPath = tuple[str, ...]
Document = dict[str, Any]


class DocumentStore(Protocol):
    """Operations the repositories need from a document database."""

    def get(self, path: DocPath) -> Document | None:
        """Return one document, or None."""
        ...

    def create(self, path: DocPath, document: Document) -> None:
        """Create a document; raise ResourceAlreadyExistsError if it exists."""
        ...

    def set(self, path: DocPath, document: Document) -> None:
        """Create or overwrite a document."""
        ...

    def delete(self, path: DocPath) -> None:
        """Delete a document if it exists."""
        ...

    def list(
        self, collection: DocPath, where: tuple[tuple[str, Any], ...] = ()
    ) -> list[Document]:
        """Return documents in a collection matching every equality filter."""
        ...

    def replace_collection(
        self, collection: DocPath, documents: dict[str, Document]
    ) -> None:
        """Delete every document in the collection, then write the given ones."""
        ...


class MemoryDocumentStore:
    """Thread-safe in-memory store for local runs and tests."""

    def __init__(self) -> None:
        self._documents: dict[DocPath, Document] = {}
        self._lock = threading.Lock()

    def get(self, path: DocPath) -> Document | None:
        """Return a deep copy of one document, or None."""
        with self._lock:
            found = self._documents.get(path)
            return copy.deepcopy(found) if found is not None else None

    def create(self, path: DocPath, document: Document) -> None:
        """Create a document; raise if it already exists."""
        with self._lock:
            if path in self._documents:
                raise ResourceAlreadyExistsError(
                    "Document already exists", "CONFLICT", {"collection": path[-2]}
                )
            self._documents[path] = copy.deepcopy(document)

    def set(self, path: DocPath, document: Document) -> None:
        """Create or overwrite a document."""
        with self._lock:
            self._documents[path] = copy.deepcopy(document)

    def delete(self, path: DocPath) -> None:
        """Delete a document if it exists."""
        with self._lock:
            self._documents.pop(path, None)

    def list(
        self, collection: DocPath, where: tuple[tuple[str, Any], ...] = ()
    ) -> list[Document]:
        """Return copies of matching documents directly inside a collection."""
        depth = len(collection) + 1
        with self._lock:
            matches = [
                copy.deepcopy(doc)
                for path, doc in self._documents.items()
                if len(path) == depth
                and path[:-1] == collection
                and all(doc.get(field) == value for field, value in where)
            ]
        return matches

    def replace_collection(
        self, collection: DocPath, documents: dict[str, Document]
    ) -> None:
        """Atomically replace a collection's documents."""
        depth = len(collection) + 1
        with self._lock:
            stale = [
                p for p in self._documents if len(p) == depth and p[:-1] == collection
            ]
            for path in stale:
                del self._documents[path]
            for doc_id, document in documents.items():
                self._documents[(*collection, doc_id)] = copy.deepcopy(document)
