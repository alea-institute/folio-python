"""Text that RapidFuzz searches, prepared once and shared by every query."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from typing import Optional, Tuple


def compose_accents(text: Optional[str]) -> Optional[str]:
    """Compose accents, so both Unicode spellings of a letter compare equal."""
    # A missing text, such as an absent definition, stays missing.
    return unicodedata.normalize("NFC", text) if text else text


class FuzzyCorpus(Tuple[Optional[str], ...]):
    """The searched texts with accents composed, in the order of ``source``."""

    source: Tuple[Optional[str], ...]

    def __new__(cls, source: Iterable[Optional[str]]) -> FuzzyCorpus:
        source = tuple(source)
        corpus = super().__new__(cls, map(compose_accents, source))
        corpus.source = source
        return corpus
