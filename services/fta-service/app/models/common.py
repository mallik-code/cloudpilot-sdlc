"""Shared API model pieces: strict request base, field types and the envelope."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.constants import Limits


class StrictRequestModel(BaseModel):
    """Base for request bodies: unknown fields rejected, whitespace stripped."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Money = Annotated[
    Decimal,
    Field(
        gt=0,
        max_digits=Limits.MONEY_MAX_DIGITS,
        decimal_places=2,
        description="Amount in INR with at most two decimal places",
        examples=["125000.00"],
    ),
]
Hs6 = Annotated[
    str,
    Field(
        pattern=r"^\d{6}$",
        description="Six-digit HS code without dots",
        examples=["620342"],
    ),
]
CountryCode = Annotated[
    str,
    Field(
        pattern=r"^[A-Z]{2}$",
        description="ISO 3166-1 alpha-2 country code",
        examples=["IN"],
    ),
]


class FieldError(BaseModel):
    """One invalid field."""

    field: str = Field(description="Dotted path of the field", examples=["fob_inr"])
    code: str = Field(description="Error code", examples=["RANGE"])
    message: str = Field(
        description="What is wrong", examples=["Invalid fob_inr: must be above 0."]
    )


class Meta(BaseModel):
    """Response metadata, present on every response."""

    message: str = Field(description="Outcome message", examples=["OK"])
    trace_id: str = Field(description="Request trace id", examples=["3f1c..."])
    status: Literal["SUCCESS", "FAILURE"] = Field(description="Overall status")
    timestamp: datetime = Field(description="Server time (UTC)")
    error_code: str | None = Field(default=None, description="Set on failures")
    errors: list[FieldError] | None = Field(
        default=None, description="Per-field errors (validation failures only)"
    )


class Envelope[T](BaseModel):
    """Success envelope: ``{data, meta}``."""

    data: T
    meta: Meta


class ErrorEnvelope(BaseModel):
    """Failure envelope: ``{data: null, meta}``."""

    data: None = None
    meta: Meta


class Page[T](BaseModel):
    """A page of items with an opaque cursor for the next page."""

    items: list[T]
    next_cursor: str | None = Field(description="Pass as `cursor` to get the next page")
    has_more: bool


PageLimit = Annotated[
    int,
    Field(
        ge=1,
        le=Limits.PAGE_SIZE_MAX,
        description="Maximum items to return",
        examples=[Limits.PAGE_SIZE_DEFAULT],
    ),
]
