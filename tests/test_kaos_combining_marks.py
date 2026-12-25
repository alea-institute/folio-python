"""Combining marks belong to their word, so vowel signs and accents count."""

import unicodedata

import pytest

from folio import kaos_search
from folio.kaos_search import tokenize_trigrams, tokenize_words

BASE = "https://folio.openlegalstandard.org/"


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("गवाही का बयान", ["गवाही", "का", "बयान"]),
        ("פִּתְקוּם, מְשַׁמֵּר", ["פִּתְקוּם", "מְשַׁמֵּר"]),
        ("Que\u0301bec re\u0301union", ["qu\u00e9bec", "r\u00e9union"]),
        ("snake_case  U.S. (Québec)", ["snake", "case", "u", "s", "québec"]),
        ("\u0301 !!!", []),
        ("", []),
    ],
    ids=["hindi", "hebrew", "decomposed", "punctuation", "lone-mark", "empty"],
)
def test_words_keep_their_marks(text, words):
    assert tokenize_words(text) == [unicodedata.normalize("NFC", w) for w in words]


def test_trigrams_do_not_depend_on_the_accent_form():
    composed = unicodedata.normalize("NFC", "Société Réunion")
    decomposed = unicodedata.normalize("NFD", composed)

    assert tokenize_trigrams(composed) == tokenize_trigrams(decomposed)


@pytest.mark.skipif(
    not kaos_search.KAOS_AVAILABLE, reason="kaos-nlp-core is not installed"
)
def test_words_that_differ_only_by_vowel_signs_are_distinct(local_graph, monkeypatch):
    monkeypatch.delenv(kaos_search.SEARCH_BACKEND_ENV, raising=False)
    graph = local_graph(
        "".join(
            f'<owl:Class rdf:about="{BASE}{iri}"><rdfs:label>{iri}</rdfs:label>'
            f'<skos:altLabel xml:lang="hi-in">{label}</skos:altLabel></owl:Class>'
            for iri, label in (("imprisonment", "कैद"), ("prisoner", "कैदी"))
        )
    )

    for query, expected in (("कैदी", "prisoner"), ("कैद", "imprisonment")):
        results = graph.search_by_label(query)
        assert [c.label for c, score in results if score == 100.0] == [expected]
        assert results[0][0].label == expected
