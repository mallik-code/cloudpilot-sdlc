"""Object storage for uploaded BOM files and generated worksheets.

Object names are always built from server-generated ids, never from user input.
"""

from __future__ import annotations

import logging
import threading
from typing import Protocol

from google.api_core import exceptions as gexc
from google.cloud import storage  # type: ignore[attr-defined]

from app.exceptions.exceptions import UpstreamServiceError

logger = logging.getLogger(__name__)


class BlobStore(Protocol):
    """Operations the services need from object storage."""

    def put(self, name: str, content: bytes, content_type: str) -> None:
        """Store bytes under a name."""
        ...

    def get(self, name: str) -> bytes | None:
        """Return stored bytes, or None when absent."""
        ...


class MemoryBlobStore:
    """In-memory blob store for local runs and tests."""

    def __init__(self) -> None:
        self._blobs: dict[str, bytes] = {}
        self._lock = threading.Lock()

    def put(self, name: str, content: bytes, content_type: str) -> None:
        """Store bytes under a name."""
        del content_type
        with self._lock:
            self._blobs[name] = content

    def get(self, name: str) -> bytes | None:
        """Return stored bytes, or None."""
        with self._lock:
            return self._blobs.get(name)


class GcsBlobStore:
    """Blob store backed by one private Cloud Storage bucket."""

    def __init__(
        self, client: storage.Client, bucket_name: str, timeout: float
    ) -> None:
        self._bucket = client.bucket(bucket_name)
        self._timeout = timeout

    def put(self, name: str, content: bytes, content_type: str) -> None:
        """Upload bytes; raise UpstreamServiceError on failure."""
        try:
            blob = self._bucket.blob(name)
            blob.upload_from_string(
                content, content_type=content_type, timeout=self._timeout
            )
        except gexc.GoogleAPICallError as error:
            logger.error("Object upload failed", extra={"object": name}, exc_info=True)
            raise UpstreamServiceError(
                "Object upload failed", "UPSTREAM_UNAVAILABLE"
            ) from error

    def get(self, name: str) -> bytes | None:
        """Download bytes, or None when the object does not exist."""
        try:
            blob = self._bucket.get_blob(name, timeout=self._timeout)
            if blob is None:
                return None
            content: bytes = blob.download_as_bytes(timeout=self._timeout)
        except gexc.GoogleAPICallError as error:
            logger.error(
                "Object download failed", extra={"object": name}, exc_info=True
            )
            raise UpstreamServiceError(
                "Object download failed", "UPSTREAM_UNAVAILABLE"
            ) from error
        return content
