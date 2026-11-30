"""Opaque cursor pagination over an already-ordered list."""

from __future__ import annotations

import base64
import binascii

from app.constants import FieldErrorCode
from app.exceptions.exceptions import FieldValidationError

_CURSOR_PREFIX = "o:"


def encode_cursor(offset: int) -> str:
    """Encode a list offset as an opaque cursor.

    Args:
        offset: Index of the next item.

    Returns:
        URL-safe cursor text.
    """
    return base64.urlsafe_b64encode(f"{_CURSOR_PREFIX}{offset}".encode()).decode()


def decode_cursor(cursor: str | None) -> int:
    """Decode a cursor produced by `encode_cursor`.

    Args:
        cursor: Cursor text, or None for the first page.

    Returns:
        The offset.

    Raises:
        FieldValidationError: If the cursor is malformed.
    """
    if cursor is None:
        return 0
    try:
        text = base64.urlsafe_b64decode(cursor.encode()).decode()
        if not text.startswith(_CURSOR_PREFIX):
            raise ValueError("bad prefix")
        offset = int(text[len(_CURSOR_PREFIX) :])
    except (ValueError, binascii.Error, UnicodeDecodeError) as error:
        raise _bad_cursor() from error
    if offset < 0:
        raise _bad_cursor()
    return offset


def paginate[T](
    items: list[T], cursor: str | None, limit: int
) -> tuple[list[T], str | None]:
    """Slice one page from an ordered list.

    Args:
        items: All items, already ordered.
        cursor: Cursor from the previous page, or None.
        limit: Page size.

    Returns:
        The page and the next cursor (None on the last page).

    Raises:
        FieldValidationError: If the cursor is malformed.
    """
    offset = decode_cursor(cursor)
    page = items[offset : offset + limit]
    has_more = offset + limit < len(items)
    return page, encode_cursor(offset + limit) if has_more else None


def _bad_cursor() -> FieldValidationError:
    return FieldValidationError(
        "Malformed cursor",
        [
            {
                "field": "query.cursor",
                "code": FieldErrorCode.FORMAT,
                "message": "Invalid query.cursor: the format is not valid.",
            }
        ],
        "VALIDATION_ERROR",
    )
