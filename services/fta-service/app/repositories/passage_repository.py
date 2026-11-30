"""Agreement passages for rules Q&A: corpus files plus the product-specific rules."""

from __future__ import annotations

import re
from pathlib import Path

from app.ai.gateway import Passage
from app.engine.formatting import format_hs
from app.repositories.text_index import TextIndex
from app.rules.rule_book import AgreementRules

_HEADING = re.compile(r"^## \[(?P<id>[A-Z0-9-]+)\] (?P<title>.+?) \| (?P<cite>.+)$")
MIN_SCORE = 1.5


def parse_corpus(text: str) -> list[Passage]:
    """Parse a corpus file of ``## [ID] Title | Citation`` sections.

    Args:
        text: Markdown file content.

    Returns:
        Passages in file order.
    """
    passages: list[Passage] = []
    current: dict[str, str] | None = None
    body: list[str] = []
    for line in text.splitlines():
        match = _HEADING.match(line)
        if match:
            if current:
                passages.append(_passage(current, body))
            current, body = match.groupdict(), []
        elif current is not None:
            body.append(line)
    if current:
        passages.append(_passage(current, body))
    return passages


def _passage(header: dict[str, str], body: list[str]) -> Passage:
    text = " ".join(part.strip() for part in body if part.strip())
    return Passage(header["id"], header["title"], header["cite"], text)


class PassageRepository:
    """Retrieves the passages most relevant to a question."""

    def __init__(self, passages: list[Passage]) -> None:
        self._passages = {p.passage_id: p for p in passages}
        self._index = TextIndex({p.passage_id: f"{p.title} {p.text}" for p in passages})

    @classmethod
    def load(cls, corpus_dir: Path, rules: AgreementRules) -> PassageRepository:
        """Load corpus markdown files and add one passage per product rule.

        Args:
            corpus_dir: Folder with ``*.md`` corpus files.
            rules: The agreement's rules.

        Returns:
            The repository.
        """
        passages: list[Passage] = []
        for path in sorted(corpus_dir.glob("*.md")):
            passages.extend(parse_corpus(path.read_text(encoding="utf-8")))
        for rule in rules.rules:
            title = f"Rule for HS {format_hs(rule.hs_from)} to {format_hs(rule.hs_to)}"
            cite = f"{rule.source.annex}"
            passages.append(Passage(rule.id, title, cite, rule.text))
        return cls(passages)

    def search(self, question: str, limit: int) -> list[Passage]:
        """Return relevant passages, dropping weak matches.

        Args:
            question: The question.
            limit: Maximum passages.

        Returns:
            Passages, best first. Empty when nothing is relevant.
        """
        hits = self._index.search(question, limit)
        return [self._passages[pid] for pid, score in hits if score >= MIN_SCORE]

    def get(self, passage_id: str) -> Passage | None:
        """Return one passage by id.

        Args:
            passage_id: Passage id.

        Returns:
            The passage or None.
        """
        return self._passages.get(passage_id)
