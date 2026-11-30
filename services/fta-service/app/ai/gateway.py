"""Model-agnostic AI port. Services depend on this, never on a vendor SDK.

AI may suggest an HS code, read a document or answer from passages. It never
decides origin: nothing returned here reaches the engine without a recorded
human confirmation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class CallMeta:
    """Provenance of one model call."""

    model_id: str
    prompt_version: str
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0


@dataclass(frozen=True)
class RawHsCandidate:
    """An HS code as the model proposed it, before validation."""

    code: str
    confidence: float
    reason: str


@dataclass(frozen=True)
class ExtractedValue:
    """One value read from a document, with where it was found."""

    value: str | None
    page: int | None = None


@dataclass(frozen=True)
class ExtractedLine:
    """A candidate BOM line read from an invoice or declaration."""

    material: ExtractedValue
    hs_code: ExtractedValue
    quantity: ExtractedValue
    value_inr: ExtractedValue
    origin_country: ExtractedValue
    supplier: ExtractedValue


@dataclass(frozen=True)
class ExtractionResult:
    """Everything read from one document."""

    document_type: str
    lines: tuple[ExtractedLine, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Passage:
    """A retrievable passage of agreement text."""

    passage_id: str
    title: str
    citation: str
    text: str


@dataclass(frozen=True)
class GroundedAnswer:
    """An answer built only from the supplied passages."""

    answer: str
    cited_ids: tuple[str, ...] = field(default=())
    is_found: bool = True


class AiGateway(Protocol):
    """What the services need from a language model."""

    def suggest_hs(
        self, description: str, shortlist: list[tuple[str, str]]
    ) -> tuple[list[RawHsCandidate], CallMeta]:
        """Suggest up to three HS6 codes for a product or material description."""
        ...

    def extract(
        self, content: bytes, content_type: str
    ) -> tuple[ExtractionResult, CallMeta]:
        """Read BOM-relevant fields from an invoice or supplier declaration."""
        ...

    def answer(
        self, question: str, passages: list[Passage]
    ) -> tuple[GroundedAnswer, CallMeta]:
        """Answer a rules question using only the given passages."""
        ...
