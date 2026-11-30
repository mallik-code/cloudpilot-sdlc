"""Render the origin worksheet PDF (FR-7). Pure: assessment in, bytes out."""

from __future__ import annotations

from decimal import Decimal

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from app.engine.formatting import format_hs, format_inr
from app.models.assessment import Assessment

_VERDICT_TEXT = {
    "QUALIFIES": "QUALIFIES (indicative)",
    "DOES_NOT_QUALIFY": "DOES NOT QUALIFY (indicative)",
    "INSUFFICIENT_EVIDENCE": "NEEDS EVIDENCE (indicative)",
}
_COLUMNS = (
    ("#", 8),
    ("Material", 52),
    ("HS", 22),
    ("Origin", 16),
    ("Value", 30),
    ("Originating", 26),
    ("Shift", 26),
)
_LINE_HEIGHT = 5


def _latin(text: str) -> str:
    """Core PDF fonts are Latin-1; replace anything else safely."""
    replacements = {
        "₹": "INR ",
        "≥": ">=",
        "≤": "<=",
        "≠": "!=",
        "→": "->",
        chr(0x2013): "-",  # en dash
        "—": "-",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text.encode("latin-1", "replace").decode("latin-1")


def _paise(amount: Decimal) -> int:
    return int(amount * 100)


class _Worksheet(FPDF):
    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "I", 7)
        self.cell(0, 5, _latin(f"Page {self.page_no()}"), align="R")


def render_worksheet_pdf(assessment: Assessment) -> bytes:
    """Render the worksheet: inputs, rule and source, materials, working, stamps.

    Args:
        assessment: A stored assessment.

    Returns:
        PDF bytes.
    """
    pdf = _Worksheet(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    _heading(pdf, assessment)
    _rule(pdf, assessment)
    _materials(pdf, assessment)
    _working(pdf, assessment)
    _trace(pdf, assessment)
    _stamps(pdf, assessment)
    return bytes(pdf.output())


def _text(pdf: FPDF, text: str, size: int = 9, style: str = "") -> None:
    pdf.set_font("Helvetica", style, size)
    pdf.multi_cell(0, _LINE_HEIGHT, _latin(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def _section(pdf: FPDF, title: str) -> None:
    pdf.ln(2)
    _text(pdf, title, 11, "B")


def _heading(pdf: FPDF, a: Assessment) -> None:
    _text(pdf, "Origin worksheet - India-UK CETA", 15, "B")
    _text(pdf, a.disclaimer, 9, "I")
    _section(pdf, f"Result: {_VERDICT_TEXT[a.verdict.value]}")
    _text(pdf, a.explanation)
    _section(pdf, "Product")
    p = a.product
    _text(pdf, f"{p.name} - HS {format_hs(p.hs6)}")
    _text(pdf, p.description)
    _text(
        pdf,
        f"FOB {format_inr(_paise(p.fob_inr))}; "
        f"ex-works {format_inr(_paise(p.ex_works_inr))}; destination {p.destination}",
    )


def _rule(pdf: FPDF, a: Assessment) -> None:
    rule = a.rule
    _section(pdf, f"Rule {rule.rule_id}: {rule.criteria_label}")
    _text(pdf, rule.text)
    page = f", page {rule.source.page}" if rule.source.page else ""
    _text(pdf, f"Source: {rule.source.document}, {rule.source.annex}{page}", 8, "I")
    if not a.rules_verified:
        _text(pdf, f"Rules data status: {rule.verification_note}", 8, "I")


def _materials(pdf: FPDF, a: Assessment) -> None:
    _section(pdf, "Materials")
    pdf.set_font("Helvetica", "B", 8)
    for title, width in _COLUMNS:
        pdf.cell(width, 6, title, border=1)
    pdf.ln()
    pdf.set_font("Helvetica", "", 8)
    for m in a.materials:
        originating = "yes" if m.is_originating else f"no ({m.origin_reason})"
        cells = (
            str(m.line_no),
            m.material[:32],
            format_hs(m.hs6) if m.hs6 else "-",
            m.origin_country or "unknown",
            format_inr(_paise(m.value_inr)),
            originating[:18],
            (m.shift or "-").lower(),
        )
        for (_, width), value in zip(_COLUMNS, cells, strict=True):
            pdf.cell(width, 6, _latin(value), border=1)
        pdf.ln()


def _working(pdf: FPDF, a: Assessment) -> None:
    v = a.value_content
    _section(pdf, "Value content")
    _text(pdf, v.formula)
    _text(
        pdf,
        f"(FOB {format_inr(_paise(v.fob_inr))} - VNM {format_inr(_paise(v.vnm_inr))}) "
        f"/ FOB x 100 = {v.rvc_percent}%",
    )
    if v.min_percent is not None:
        _text(pdf, f"Threshold: {v.min_percent}% - {'met' if v.is_met else 'not met'}")
    _section(pdf, "What would change the result")
    for item in a.what_would_change:
        _text(pdf, f"- {item}")


def _trace(pdf: FPDF, a: Assessment) -> None:
    _section(pdf, "Trace")
    for line in a.trace:
        _text(pdf, line, 7)


def _stamps(pdf: FPDF, a: Assessment) -> None:
    _section(pdf, "Stamps")
    _text(
        pdf,
        f"Assessment {a.assessment_id}; created {a.created_at.isoformat()} by "
        f"{a.created_by}; rules {a.rules_version}; engine {a.engine_version}",
        8,
    )
    _text(pdf, a.disclaimer, 9, "B")
