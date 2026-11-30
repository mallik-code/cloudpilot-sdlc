"""Injectable time and id sources, so services stay deterministic in tests."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

Clock = Callable[[], datetime]
IdFactory = Callable[[], str]


def utc_now() -> datetime:
    """Return the current UTC time.

    Returns:
        Timezone-aware UTC datetime.
    """
    return datetime.now(UTC)


def new_id() -> str:
    """Return a new random UUID as text.

    Returns:
        UUID4 string.
    """
    return str(uuid.uuid4())
