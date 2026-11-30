"""Gemini on Vertex AI behind the AiGateway port."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.ai.gateway import (
    CallMeta,
    ExtractedLine,
    ExtractedValue,
    ExtractionResult,
    GroundedAnswer,
    Passage,
    RawHsCandidate,
)
from app.ai.prompts import (
    ASK_PROMPT_VERSION,
    ASK_SCHEMA,
    ASK_SYSTEM,
    EXTRACT_PROMPT_VERSION,
    EXTRACT_SCHEMA,
    EXTRACT_SYSTEM,
    HS_PROMPT_VERSION,
    HS_SCHEMA,
    HS_SYSTEM,
    ask_user_prompt,
    hs_user_prompt,
)
from app.exceptions.exceptions import UpstreamServiceError

logger = logging.getLogger(__name__)

_TRANSIENT_STATUS = frozenset({429, 500, 502, 503, 504})
_MAX_ATTEMPTS = 3
_BASE_DELAY_SECONDS = 0.5
_LINE_FIELDS = (
    "material",
    "hs_code",
    "quantity",
    "value_inr",
    "origin_country",
    "supplier",
)


def _is_transient(error: Exception) -> bool:
    if isinstance(error, genai_errors.APIError):
        return getattr(error, "code", None) in _TRANSIENT_STATUS
    return isinstance(error, ConnectionError | TimeoutError)


class VertexAiGateway:
    """Calls a Gemini model through Vertex AI with JSON-schema output."""

    def __init__(
        self,
        client: genai.Client,
        model_id: str,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client
        self._model_id = model_id
        self._sleep = sleep

    def suggest_hs(
        self, description: str, shortlist: list[tuple[str, str]]
    ) -> tuple[list[RawHsCandidate], CallMeta]:
        """Suggest up to three HS6 codes.

        Args:
            description: Product or material description.
            shortlist: Keyword-search hints.

        Returns:
            Raw candidates and call provenance.
        """
        contents = [hs_user_prompt(description, shortlist)]
        payload, meta = self._generate(
            HS_SYSTEM, HS_SCHEMA, contents, HS_PROMPT_VERSION
        )
        candidates = [
            RawHsCandidate(
                code=str(item.get("code", "")).replace(".", "").strip(),
                confidence=float(item.get("confidence", 0.0)),
                reason=str(item.get("reason", "")).strip(),
            )
            for item in payload.get("candidates", [])
        ]
        return candidates, meta

    def extract(
        self, content: bytes, content_type: str
    ) -> tuple[ExtractionResult, CallMeta]:
        """Read BOM fields from a document.

        Args:
            content: Document bytes.
            content_type: Its MIME type.

        Returns:
            Extracted lines and call provenance.
        """
        part = types.Part.from_bytes(data=content, mime_type=content_type)
        payload, meta = self._generate(
            EXTRACT_SYSTEM, EXTRACT_SCHEMA, [part], EXTRACT_PROMPT_VERSION
        )
        lines = tuple(_to_line(item) for item in payload.get("lines", []))
        doc_type = str(payload.get("document_type", "other"))
        return ExtractionResult(document_type=doc_type, lines=lines), meta

    def answer(
        self, question: str, passages: list[Passage]
    ) -> tuple[GroundedAnswer, CallMeta]:
        """Answer from passages only.

        Args:
            question: The question.
            passages: Retrieved passages.

        Returns:
            The grounded answer and call provenance.
        """
        triples = [(p.passage_id, p.citation, p.text) for p in passages]
        contents = [ask_user_prompt(question, triples)]
        payload, meta = self._generate(
            ASK_SYSTEM, ASK_SCHEMA, contents, ASK_PROMPT_VERSION
        )
        answer = GroundedAnswer(
            answer=str(payload.get("answer", "")),
            cited_ids=tuple(str(i) for i in payload.get("cited_ids", [])),
            is_found=bool(payload.get("found", False)),
        )
        return answer, meta

    def _generate(
        self, system: str, schema: dict[str, Any], contents: list[Any], version: str
    ) -> tuple[dict[str, Any], CallMeta]:
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0.0,
        )
        response = self._call_with_retry(contents, config)
        try:
            payload = json.loads(response.text or "{}")
        except json.JSONDecodeError as error:
            logger.error("Model returned non-JSON output", extra={"prompt": version})
            raise UpstreamServiceError(
                "Model returned non-JSON output", "UPSTREAM_UNAVAILABLE"
            ) from error
        if not isinstance(payload, dict):
            raise UpstreamServiceError(
                "Model output is not an object", "UPSTREAM_UNAVAILABLE"
            )
        return payload, self._meta(response, version)

    def _call_with_retry(self, contents: list[Any], config: Any) -> Any:
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                logger.debug("Calling model", extra={"model_id": self._model_id})
                return self._client.models.generate_content(
                    model=self._model_id, contents=contents, config=config
                )
            except (genai_errors.APIError, ConnectionError, TimeoutError) as error:
                if not _is_transient(error) or attempt == _MAX_ATTEMPTS:
                    logger.error(
                        "Model call failed",
                        extra={"model_id": self._model_id, "attempt": attempt},
                        exc_info=True,
                    )
                    raise UpstreamServiceError(
                        "Model call failed", "UPSTREAM_UNAVAILABLE"
                    ) from error
                logger.warning(
                    "Model call failed, retrying",
                    extra={"model_id": self._model_id, "attempt": attempt},
                )
                self._sleep(_BASE_DELAY_SECONDS * 2 ** (attempt - 1))
        raise UpstreamServiceError("Model call failed", "UPSTREAM_UNAVAILABLE")

    def _meta(self, response: Any, version: str) -> CallMeta:
        usage = getattr(response, "usage_metadata", None)
        meta = CallMeta(
            model_id=self._model_id,
            prompt_version=version,
            input_tokens=getattr(usage, "prompt_token_count", 0) or 0,
            output_tokens=getattr(usage, "candidates_token_count", 0) or 0,
            cached_tokens=getattr(usage, "cached_content_token_count", 0) or 0,
        )
        logger.info(
            "Model call completed",
            extra={
                "model_id": meta.model_id,
                "prompt_version": version,
                "input_tokens": meta.input_tokens,
                "output_tokens": meta.output_tokens,
                "cached_tokens": meta.cached_tokens,
            },
        )
        return meta


def _to_value(raw: object) -> ExtractedValue:
    if not isinstance(raw, dict):
        return ExtractedValue(None)
    value = raw.get("value")
    page = raw.get("page")
    return ExtractedValue(
        str(value).strip() if value not in (None, "") else None,
        int(page) if isinstance(page, int) else None,
    )


def _to_line(item: dict[str, Any]) -> ExtractedLine:
    values = {name: _to_value(item.get(name)) for name in _LINE_FIELDS}
    return ExtractedLine(**values)
