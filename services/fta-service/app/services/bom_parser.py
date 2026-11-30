"""Parse and validate BOM files (CSV/XLSX) into lines plus row-level errors (FR-2).

Pure functions apart from reading the bytes given. Messages say what to fix.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from app.constants import BOM_COLUMNS, EvidenceStatus, FieldErrorCode, Limits
from app.helpers.money import rupees_to_paise
from app.models.domain import BomLine

REQUIRED_COLUMNS = ("material", "hs_code", "quantity", "value_inr", "origin_country")
_EVIDENCE = {
    "": EvidenceStatus.NONE,
    "no": EvidenceStatus.NONE,
    "n": EvidenceStatus.NONE,
    "none": EvidenceStatus.NONE,
    "false": EvidenceStatus.NONE,
    "requested": EvidenceStatus.REQUESTED,
    "yes": EvidenceStatus.RECEIVED,
    "y": EvidenceStatus.RECEIVED,
    "true": EvidenceStatus.RECEIVED,
    "received": EvidenceStatus.RECEIVED,
}
_UNKNOWN_COUNTRY = frozenset({"", "UNKNOWN", "NA", "N/A", "-"})
_MONEY_NOISE = re.compile(r"[,\s₹]|^INR|^Rs\.?", re.IGNORECASE)


class UnsupportedFileError(ValueError):
    """The bytes are not a readable CSV or XLSX file."""


@dataclass(frozen=True)
class RowError:
    """One problem in one cell."""

    row: int
    column: str
    code: str
    message: str


@dataclass
class ParseResult:
    """Parsed lines and every problem found."""

    lines: list[BomLine] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)
    row_count: int = 0


def read_rows(content: bytes, filename: str) -> list[dict[str, str]]:
    """Read a CSV or XLSX file into header-keyed rows of text.

    Args:
        content: File bytes.
        filename: Original name, used only for its extension.

    Returns:
        Rows keyed by normalised header name.

    Raises:
        UnsupportedFileError: If the file cannot be read.
    """
    name = filename.lower()
    if name.endswith(".xlsx"):
        return _read_xlsx(content)
    if name.endswith(".csv"):
        return _read_csv(content)
    raise UnsupportedFileError("Only .csv and .xlsx files are supported")


def _normalise_header(header: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", header.strip().lower()).strip("_")


def _read_csv(content: bytes) -> list[dict[str, str]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise UnsupportedFileError("CSV must be UTF-8") from error
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        return []
    headers = [_normalise_header(h) for h in rows[0]]
    return [
        dict(zip(headers, (c.strip() for c in row), strict=False)) for row in rows[1:]
    ]


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def _read_xlsx(content: bytes) -> list[dict[str, str]]:
    from openpyxl import load_workbook  # noqa: PLC0415 - heavy import, only for XLSX

    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as error:
        raise UnsupportedFileError("Not a readable .xlsx file") from error
    sheet = workbook.worksheets[0]
    values = [[_cell_text(c) for c in row] for row in sheet.iter_rows(values_only=True)]
    workbook.close()
    if not values:
        return []
    headers = [_normalise_header(h) for h in values[0]]
    return [dict(zip(headers, row, strict=False)) for row in values[1:]]


def parse_bom(
    rows: list[dict[str, str]], hs_exists: Callable[[str], bool]
) -> ParseResult:
    """Validate rows and build BOM lines.

    Args:
        rows: Header-keyed text rows.
        hs_exists: Returns True when a 6-digit code is in the nomenclature.

    Returns:
        Lines for every valid row, and errors for every invalid cell.
    """
    result = ParseResult()
    present = set(rows[0]) if rows else set()
    missing = [c for c in REQUIRED_COLUMNS if rows and c not in present]
    for column in missing:
        result.errors.append(
            RowError(
                0,
                column,
                FieldErrorCode.REQUIRED,
                f"The file has no '{column}' column. Download the template and "
                "copy your rows into it.",
            )
        )
    if missing:
        return result
    data_rows = [r for r in rows if any(r.get(c, "") for c in BOM_COLUMNS)]
    result.row_count = len(data_rows)
    if not data_rows:
        result.errors.append(
            RowError(
                0, "material", FieldErrorCode.REQUIRED, "The file has no material rows."
            )
        )
    if len(data_rows) > Limits.BOM_MAX_LINES:
        result.errors.append(
            RowError(
                0,
                "material",
                FieldErrorCode.LENGTH,
                f"The file has {len(data_rows)} rows; the limit is "
                f"{Limits.BOM_MAX_LINES}.",
            )
        )
        return result
    for index, row in enumerate(data_rows, start=1):
        line, errors = _parse_row(index, row, hs_exists)
        result.errors.extend(errors)
        if line is not None:
            result.lines.append(line)
    return result


@dataclass
class _RowParser:
    row_no: int
    row: dict[str, str]
    errors: list[RowError] = field(default_factory=list)

    def cell(self, column: str) -> str:
        return self.row.get(column, "") or ""

    def fail(self, column: str, code: str, message: str) -> None:
        self.errors.append(
            RowError(self.row_no, column, code, f"Row {self.row_no}: {message}")
        )


def _parse_row(
    row_no: int, row: dict[str, str], hs_exists: Callable[[str], bool]
) -> tuple[BomLine | None, list[RowError]]:
    parser = _RowParser(row_no, row)
    material = _material(parser)
    hs6 = _hs_code(parser, hs_exists)
    quantity = _positive_decimal(parser, "quantity", "quantity")
    value = _value_paise(parser)
    origin = _origin(parser)
    supplier = parser.cell("supplier")[: Limits.SUPPLIER_MAX] or None
    evidence = _evidence(parser)
    expiry = _expiry(parser)
    if parser.errors or material is None or quantity is None or value is None:
        return None, parser.errors
    line = BomLine(
        line_no=row_no,
        material=material,
        hs6=hs6,
        quantity=str(quantity.normalize()),
        value_paise=value,
        origin_country=origin,
        supplier=supplier,
        evidence=evidence,
        declaration_expiry=expiry,
    )
    return line, []


def _material(parser: _RowParser) -> str | None:
    text = parser.cell("material")
    if not text:
        parser.fail("material", FieldErrorCode.REQUIRED, "enter the material name.")
        return None
    if len(text) > Limits.MATERIAL_MAX:
        parser.fail(
            "material",
            FieldErrorCode.LENGTH,
            f"material name must be {Limits.MATERIAL_MAX} characters or fewer.",
        )
        return None
    return text


def _hs_code(parser: _RowParser, hs_exists: Callable[[str], bool]) -> str | None:
    raw = parser.cell("hs_code")
    code = re.sub(r"[.\s]", "", raw)
    if not code:
        return None
    if not re.fullmatch(r"\d{6}", code):
        parser.fail(
            "hs_code",
            FieldErrorCode.FORMAT,
            f"HS code '{raw}' must have 6 digits, for example 620342.",
        )
        return None
    if not hs_exists(code):
        parser.fail(
            "hs_code",
            FieldErrorCode.INVALID,
            f"HS code '{raw}' is not in the HS nomenclature. Check the code.",
        )
        return None
    return code


def _positive_decimal(parser: _RowParser, column: str, label: str) -> Decimal | None:
    raw = parser.cell(column)
    if not raw:
        parser.fail(column, FieldErrorCode.REQUIRED, f"enter the {label}.")
        return None
    try:
        number = Decimal(_MONEY_NOISE.sub("", raw))
    except InvalidOperation:
        parser.fail(column, FieldErrorCode.FORMAT, f"{label} '{raw}' must be a number.")
        return None
    if not number.is_finite() or number <= 0:
        parser.fail(column, FieldErrorCode.RANGE, f"{label} must be more than 0.")
        return None
    return number


def _value_paise(parser: _RowParser) -> int | None:
    value = _positive_decimal(parser, "value_inr", "value in INR")
    if value is None:
        return None
    try:
        return rupees_to_paise(value)
    except ValueError:
        parser.fail(
            "value_inr",
            FieldErrorCode.FORMAT,
            "value in INR can have at most 2 decimal places, for example 410.50.",
        )
        return None


def _origin(parser: _RowParser) -> str | None:
    raw = parser.cell("origin_country").upper()
    if raw in _UNKNOWN_COUNTRY:
        return None
    if raw == "UK":
        return "GB"
    if not re.fullmatch(r"[A-Z]{2}", raw):
        parser.fail(
            "origin_country",
            FieldErrorCode.FORMAT,
            f"country '{parser.cell('origin_country')}' must be a two-letter code "
            "such as IN, GB or CN, or blank if unknown.",
        )
        return None
    return raw


def _evidence(parser: _RowParser) -> EvidenceStatus:
    raw = parser.cell("origin_evidence").lower()
    status = _EVIDENCE.get(raw)
    if status is None:
        parser.fail(
            "origin_evidence",
            FieldErrorCode.FORMAT,
            "origin evidence must be yes, no or requested.",
        )
        return EvidenceStatus.NONE
    return status


def _expiry(parser: _RowParser) -> date | None:
    raw = parser.cell("declaration_expiry")
    if not raw:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        parser.fail(
            "declaration_expiry",
            FieldErrorCode.FORMAT,
            f"date '{raw}' must be written as YYYY-MM-DD, for example 2027-03-31.",
        )
        return None


def to_csv_template() -> str:
    """Return the BOM template header plus one example row.

    Returns:
        CSV text.
    """
    example = (
        "Cotton fabric",
        "520942",
        "1.4",
        "410.00",
        "IN",
        "Asha Mills",
        "yes",
        "2027-03-31",
    )
    return ",".join(BOM_COLUMNS) + "\n" + ",".join(example) + "\n"
