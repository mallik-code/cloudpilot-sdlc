"""Registry of long-lived services and clients, filled once at start-up."""

from __future__ import annotations

import threading
from typing import Any, cast


class ServiceLocator:
    """Maps a type (or protocol) to its single instance."""

    def __init__(self) -> None:
        self._instances: dict[type[Any], Any] = {}
        self._lock = threading.Lock()

    def register[T](self, key: type[T], instance: T) -> None:
        """Register (or replace) the instance for a type.

        Args:
            key: The type or protocol used to look the instance up.
            instance: The instance.
        """
        with self._lock:
            self._instances[key] = instance

    def get[T](self, key: type[T]) -> T:
        """Return the instance registered for a type.

        Args:
            key: The type or protocol.

        Returns:
            The instance.

        Raises:
            LookupError: If nothing was registered (a start-up bug).
        """
        with self._lock:
            if key not in self._instances:
                raise LookupError(f"{key.__name__} is not registered")
            return cast(T, self._instances[key])

    def clear(self) -> None:
        """Remove every registration (tests only)."""
        with self._lock:
            self._instances.clear()


service_locator = ServiceLocator()
