"""Reusable, documented path, query and header parameters."""

from typing import Annotated
from uuid import UUID

from fastapi import Header, Path, Query

from app.constants import Limits

ProductIdPath = Annotated[
    UUID,
    Path(description="Product id", examples=["6f1c2a9e-8d4b-4c1e-9a77-2b3c4d5e6f70"]),
]
AssessmentIdPath = Annotated[
    UUID,
    Path(
        description="Assessment id", examples=["0b7e5f2a-1c3d-4e5f-8a9b-0c1d2e3f4a5b"]
    ),
]
CursorQuery = Annotated[
    str | None,
    Query(
        max_length=200,
        description="Cursor from the previous page's `next_cursor`",
        examples=["bzo1MA=="],
    ),
]
LimitQuery = Annotated[
    int,
    Query(
        ge=1,
        le=Limits.PAGE_SIZE_MAX,
        description="Maximum items to return",
        examples=[Limits.PAGE_SIZE_DEFAULT],
    ),
]
IdempotencyKeyHeader = Annotated[
    str | None,
    Header(
        alias="Idempotency-Key",
        pattern=r"^[A-Za-z0-9_-]{8,128}$",
        description="Client-generated key; a repeat within 24 hours returns the "
        "original result",
        examples=["9b2f6a1e-3c4d-4e5f-a6b7-c8d9e0f1a2b3"],
    ),
]
