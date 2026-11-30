"""Tiny keyword index (TF-IDF-lite) for HS descriptions and agreement passages."""

from __future__ import annotations

import math
import re
from collections import defaultdict

_TOKEN = re.compile(r"[a-z]{3,}")
_STOPWORDS = frozenset(
    {
        "and",
        "the",
        "for",
        "with",
        "not",
        "other",
        "than",
        "from",
        "of",
        "its",
        "made",
        "such",
        "whether",
        "including",
        "excluding",
        "kind",
        "used",
        "are",
        "this",
        "that",
        "which",
        "what",
        "does",
        "how",
        "can",
        "any",
        "has",
        "have",
    }
)


def tokenize(text: str) -> list[str]:
    """Split text into lowercase, crudely stemmed keyword tokens.

    Args:
        text: Free text.

    Returns:
        Tokens without stop words.
    """
    tokens = []
    for token in _TOKEN.findall(text.lower()):
        if token in _STOPWORDS:
            continue
        tokens.append(token[:-1] if token.endswith("s") and len(token) > 4 else token)
    return tokens


class TextIndex:
    """Ranks documents by summed IDF of query tokens they contain."""

    def __init__(self, documents: dict[str, str]) -> None:
        self._postings: dict[str, set[str]] = defaultdict(set)
        for doc_id, text in documents.items():
            for token in set(tokenize(text)):
                self._postings[token].add(doc_id)
        total = max(len(documents), 1)
        self._idf = {
            token: math.log(1 + total / len(ids))
            for token, ids in self._postings.items()
        }

    def search(self, query: str, limit: int) -> list[tuple[str, float]]:
        """Return the best-matching document ids with scores.

        Args:
            query: Free-text query.
            limit: Maximum results.

        Returns:
            (doc_id, score) pairs, best first; ties broken by id.
        """
        scores: dict[str, float] = defaultdict(float)
        for token in set(tokenize(query)):
            for doc_id in self._postings.get(token, ()):
                scores[doc_id] += self._idf[token]
        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        return ranked[:limit]
