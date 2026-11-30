"""Read-only HS6 nomenclature (data/hs6.csv, from the UN Comtrade HS reference)."""

from __future__ import annotations

import csv
import gzip
from pathlib import Path

from app.repositories.text_index import TextIndex


class HsCatalogRepository:
    """Looks up and searches 6-digit HS codes."""

    def __init__(self, descriptions: dict[str, str]) -> None:
        self._descriptions = descriptions
        self._index = TextIndex(descriptions)

    @classmethod
    def load(cls, csv_path: Path) -> HsCatalogRepository:
        """Load the catalogue from CSV with columns ``code,description``.

        Args:
            csv_path: Path to the CSV file.

        Returns:
            The catalogue.
        """
        opener = gzip.open if csv_path.suffix == ".gz" else open
        with opener(csv_path, "rt", encoding="utf-8", newline="") as handle:
            rows = {row["code"]: row["description"] for row in csv.DictReader(handle)}
        return cls(rows)

    def exists(self, code: str) -> bool:
        """Return True when the 6-digit code is in the nomenclature.

        Args:
            code: Six digits.

        Returns:
            Whether it exists.
        """
        return code in self._descriptions

    def describe(self, code: str) -> str | None:
        """Return the official description of a code.

        Args:
            code: Six digits.

        Returns:
            Description or None.
        """
        return self._descriptions.get(code)

    def search(self, text: str, limit: int) -> list[tuple[str, str]]:
        """Return codes whose descriptions best match free text.

        Args:
            text: Product or material description.
            limit: Maximum results.

        Returns:
            (code, description) pairs, best first.
        """
        return [
            (code, self._descriptions[code])
            for code, _ in self._index.search(text, limit)
        ]
