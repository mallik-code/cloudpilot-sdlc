"""Deterministic stand-in for the model: local runs, tests and CI need no AI access."""

from __future__ import annotations

from app.ai.gateway import (
    CallMeta,
    ExtractionResult,
    GroundedAnswer,
    Passage,
    RawHsCandidate,
)
from app.ai.prompts import (
    ASK_PROMPT_VERSION,
    EXTRACT_PROMPT_VERSION,
    HS_PROMPT_VERSION,
)
from app.constants import NOT_FOUND_IN_AGREEMENT

FAKE_MODEL_ID = "fake-keyword-model"
_CONFIDENCES = (0.82, 0.55, 0.31)


class FakeAiGateway:
    """Ranks the keyword shortlist and quotes the best passage. No network."""

    def suggest_hs(
        self, description: str, shortlist: list[tuple[str, str]]
    ) -> tuple[list[RawHsCandidate], CallMeta]:
        """Return the top three shortlist entries with fixed confidences.

        Args:
            description: Product or material description.
            shortlist: Keyword-search hints, best first.

        Returns:
            Candidates and call provenance.
        """
        del description
        candidates = [
            RawHsCandidate(code, confidence, f"Keyword match: {text[:120]}")
            for (code, text), confidence in zip(shortlist, _CONFIDENCES, strict=False)
        ]
        return candidates, CallMeta(FAKE_MODEL_ID, HS_PROMPT_VERSION)

    def extract(
        self, content: bytes, content_type: str
    ) -> tuple[ExtractionResult, CallMeta]:
        """Return no lines: document reading needs a real model.

        Args:
            content: Document bytes (unused).
            content_type: MIME type (unused).

        Returns:
            An empty result with an explanatory note.
        """
        del content, content_type
        result = ExtractionResult(
            document_type="other",
            notes=("Document reading is not switched on in this environment.",),
        )
        return result, CallMeta(FAKE_MODEL_ID, EXTRACT_PROMPT_VERSION)

    def answer(
        self, question: str, passages: list[Passage]
    ) -> tuple[GroundedAnswer, CallMeta]:
        """Quote the best passage, or decline when there is none.

        Args:
            question: The question (unused beyond retrieval).
            passages: Retrieved passages, best first.

        Returns:
            The answer and call provenance.
        """
        del question
        meta = CallMeta(FAKE_MODEL_ID, ASK_PROMPT_VERSION)
        if not passages:
            return GroundedAnswer(NOT_FOUND_IN_AGREEMENT, (), False), meta
        best = passages[0]
        return GroundedAnswer(best.text, (best.passage_id,), True), meta
