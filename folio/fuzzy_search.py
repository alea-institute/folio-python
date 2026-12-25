"""Text that RapidFuzz searches, prepared once and shared by every query."""

from __future__ import annotations

import heapq
import math
import unicodedata
from collections.abc import Iterable
from functools import cached_property
from typing import Dict, List, NamedTuple, Optional, Tuple


def compose_accents(text: Optional[str]) -> Optional[str]:
    """Compose accents, so both Unicode spellings of a letter compare equal."""
    # A missing text, such as an absent definition, stays missing.
    return unicodedata.normalize("NFC", text) if text else text


_ARTICLES = frozenset({"a", "an", "the"})
_DEFINING_VERBS = frozenset({"is", "are", "means", "mean", "refers", "refer"})


def phrase_rank(phrase: str, text: str) -> int | float:
    """Rank a definition by how it uses a whole phrase; lower is better.

    A text that opens by defining the phrase ("A book is ...") ranks -1. Any other
    text ranks by where the phrase starts, and a text without it ranks last. Both
    arguments are texts that RapidFuzz has processed: lowercase words and spaces.
    """
    words, wanted = text.split(), phrase.split()
    opening = words[1:] if words[:1] and words[0] in _ARTICLES else words
    defined = wanted[1:] if wanted[:1] and wanted[0] in _ARTICLES else wanted
    size = len(defined)
    if (
        defined
        and opening[:size] == defined
        and _DEFINING_VERBS.intersection(opening[size : size + 1])
    ):
        return -1
    start = f" {' '.join(words)} ".find(f" {' '.join(wanted)} ")
    return start if start >= 0 else math.inf


def _joined_length(words: Iterable[str]) -> int:
    """Length of the words joined by spaces, plus one trailing space."""
    return sum(len(word) + 1 for word in words)


class _WordIndex(NamedTuple):
    """The distinct words of every text, as RapidFuzz splits them."""

    texts: List[str]
    lengths: List[int]
    postings: Dict[str, List[int]]


class FuzzyCorpus(Tuple[Optional[str], ...]):
    """The searched texts with accents composed, in the order of ``source``."""

    source: Tuple[Optional[str], ...]

    def __new__(cls, source: Iterable[Optional[str]]) -> FuzzyCorpus:
        source = tuple(source)
        corpus = super().__new__(cls, map(compose_accents, source))
        corpus.source = source
        return corpus

    @cached_property
    def _words(self) -> _WordIndex:
        """Index the words on first use; one index serves every query."""
        from rapidfuzz.utils import default_process

        index = _WordIndex([], [], {})
        for position, text in enumerate(self):
            processed = default_process(text or "")
            words = set(processed.split())
            index.texts.append(processed)
            index.lengths.append(_joined_length(words))
            for word in words:
                index.postings.setdefault(word, []).append(position)
        return index

    def closest_with_shared_word(
        self, query: str, limit: int
    ) -> Optional[List[Tuple[str, int | float, int]]]:
        """
        Rank the texts that share a word with the query, most similar first.

        ``partial_token_set_ratio`` scores each of these texts 100, so they lead
        every other text. They are ordered by ``token_set_ratio``, then by
        ``phrase_rank``, then length, then position. The lengths of the shared
        words bound the similarity, and only texts that can still reach the page
        are compared.

        Args:
            query (str): The search query.
            limit (int): The number of texts to return; must be positive.

        Returns:
            Optional[List[Tuple[str, int | float, int]]]: ``limit`` tuples of
                text, score, and position, or None if fewer texts share a word.
        """
        from rapidfuzz.fuzz import token_set_ratio
        from rapidfuzz.utils import default_process

        texts, lengths, postings = self._words
        query = default_process(query or "")
        words = set(query.split())
        shared: Dict[int, int] = {}
        for word in words:
            for position in postings.get(word, ()):
                shared[position] = shared.get(position, 0) + len(word) + 1
        if len(shared) < limit:
            return None

        # Lengths below leave out the trailing space that _joined_length() counts.
        query_length = _joined_length(words) - 1

        def highest_similarity(position: int, common: int) -> float:
            # token_set_ratio keeps the best of three comparisons: the shared words
            # with either whole text, and both whole texts with each other.
            text_length = lengths[position] - 1
            return max(
                200 * common / (common + min(query_length, text_length)),
                200 * min(query_length, text_length) / (query_length + text_length),
            )

        hits: List[Tuple[float, int]] = []
        candidates: List[Tuple[float, int]] = []
        for position, length in shared.items():
            common = length - 1
            if common in (query_length, lengths[position] - 1):
                # one side holds every word of the other
                hits.append((100.0, position))
            else:
                candidates.append((highest_similarity(position, common), position))

        if len(hits) < limit:
            candidates.sort(reverse=True)
            page = [similarity for similarity, _ in hits]
            for bound, position in candidates:
                # The margin keeps rounding from dropping an equal similarity.
                if len(page) == limit and bound + 1e-6 < page[0]:
                    break
                similarity = token_set_ratio(query, texts[position])
                hits.append((similarity, position))
                if len(page) < limit:
                    heapq.heappush(page, similarity)
                else:
                    heapq.heappushpop(page, similarity)

        def rank(hit: Tuple[float, int]) -> Tuple[float, float, int, int]:
            similarity, position = hit
            usage = phrase_rank(query, texts[position])
            return -similarity, usage, len(self[position] or ""), position

        ranked = heapq.nsmallest(limit, hits, key=rank)
        return [(self[position] or "", 100.0, position) for _, position in ranked]
