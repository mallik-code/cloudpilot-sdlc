"""Versioned prompts and output schemas. Change the version with every edit.

Stable instructions come first and variable input last, so a provider-side
prefix cache can reuse them.
"""

from typing import Any

HS_PROMPT_VERSION = "hs-suggest/2026-11-30.1"
EXTRACT_PROMPT_VERSION = "extract/2026-11-30.1"
ASK_PROMPT_VERSION = "ask/2026-11-30.1"

HS_SYSTEM = (
    "You classify goods under the Harmonized System (HS 2022) at 6-digit level. "
    "Return the three most likely HS6 codes for the description, best first. "
    "Each code is exactly 6 digits with no dots. Confidence is between 0 and 1 "
    "and reflects real uncertainty; use below 0.7 when the description lacks "
    "material, construction or use. The reason is one plain sentence naming the "
    "deciding feature. Candidate codes from a keyword search are provided as "
    "hints only; ignore them if they do not fit. Never invent codes."
)

EXTRACT_SYSTEM = (
    "You read supplier invoices and supplier origin declarations for an Indian "
    "exporter. Extract one entry per material line: material description, HS "
    "code if printed, quantity, value in INR, country of origin as an ISO 3166 "
    "alpha-2 code, and supplier name. Record the 1-based page each value came "
    "from. Use null for anything not printed on the document; never guess or "
    "compute values. document_type is 'invoice', 'declaration' or 'other'."
)

ASK_SYSTEM = (
    "You answer questions about the rules of origin of a trade agreement, using "
    "ONLY the numbered passages provided. Cite every passage you rely on by its "
    "id. If the passages do not answer the question, set found to false and "
    "answer exactly 'Not found in the agreement.' Do not use outside knowledge. "
    "Write two to four plain sentences for an exporter, not a lawyer."
)

HS_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "candidates": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "code": {"type": "STRING"},
                    "confidence": {"type": "NUMBER"},
                    "reason": {"type": "STRING"},
                },
                "required": ["code", "confidence", "reason"],
            },
        }
    },
    "required": ["candidates"],
}

_VALUE = {
    "type": "OBJECT",
    "properties": {
        "value": {"type": "STRING", "nullable": True},
        "page": {"type": "INTEGER", "nullable": True},
    },
    "required": ["value"],
}
EXTRACT_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "document_type": {"type": "STRING"},
        "lines": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    name: _VALUE
                    for name in (
                        "material",
                        "hs_code",
                        "quantity",
                        "value_inr",
                        "origin_country",
                        "supplier",
                    )
                },
            },
        },
    },
    "required": ["document_type", "lines"],
}

ASK_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "answer": {"type": "STRING"},
        "cited_ids": {"type": "ARRAY", "items": {"type": "STRING"}},
        "found": {"type": "BOOLEAN"},
    },
    "required": ["answer", "cited_ids", "found"],
}


def hs_user_prompt(description: str, shortlist: list[tuple[str, str]]) -> str:
    """Build the variable part of the HS prompt.

    Args:
        description: Product or material description.
        shortlist: Keyword-search hints as (code, description).

    Returns:
        Prompt text.
    """
    hints = "\n".join(f"- {code}: {text}" for code, text in shortlist)
    return f"Keyword hints:\n{hints or '- none'}\n\nDescription:\n{description}"


def ask_user_prompt(question: str, passages: list[tuple[str, str, str]]) -> str:
    """Build the variable part of the rules Q&A prompt.

    Args:
        question: The exporter's question.
        passages: (id, citation, text) triples.

    Returns:
        Prompt text.
    """
    body = "\n\n".join(f"[{pid}] ({cite})\n{text}" for pid, cite, text in passages)
    return f"Passages:\n{body}\n\nQuestion:\n{question}"
