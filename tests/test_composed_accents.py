"""Composed and decomposed accents are the same text to every RapidFuzz and prefix search."""

import unicodedata

import pytest

import folio.graph
from folio import kaos_search

BASE = "https://folio.openlegalstandard.org/"
LABELS = ("Réunion", "Labor Union", "Reunification")
FORMS = pytest.mark.parametrize("stored", ["NFC", "NFD"])
QUERY_FORMS = pytest.mark.parametrize("queried", ["NFC", "NFD"])


def build(local_graph, stored):
    return local_graph(
        "".join(
            f'<owl:Class rdf:about="{BASE}{index}">'
            f"<rdfs:label>{unicodedata.normalize(stored, label)}</rdfs:label>"
            f"<skos:altLabel>{unicodedata.normalize(stored, 'Île ' + label)}"
            "</skos:altLabel><skos:definition>"
            f"{unicodedata.normalize(stored, label)} is defined here."
            "</skos:definition></owl:Class>"
            for index, label in enumerate(LABELS)
        )
    )


@FORMS
@QUERY_FORMS
@pytest.mark.skipif(folio.graph.rapidfuzz is None, reason="rapidfuzz is not installed")
def test_fuzzy_searches_match_both_forms(local_graph, monkeypatch, stored, queried):
    monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, "rapidfuzz")
    graph = build(local_graph, stored)
    query = unicodedata.normalize(queried, "Réunion")

    for include_alt_labels in (True, False):
        found, score = graph.search_by_label(query, include_alt_labels)[0]
        assert (found.iri, score) == (BASE + "0", 100.0)
    # Results keep the ontology's own spelling.
    assert found.label == unicodedata.normalize(stored, "Réunion")
    found, score = graph.search_by_definition(query)[0]
    assert (found.iri, score) == (BASE + "0", 100.0)


@FORMS
@QUERY_FORMS
@pytest.mark.parametrize("case_sensitive", [True, False])
@pytest.mark.parametrize("trie", [True, False])
def test_prefix_search_matches_both_forms(
    local_graph, monkeypatch, stored, queried, case_sensitive, trie
):
    if not trie:
        monkeypatch.setattr(folio.graph, "marisa_trie", None)
    graph = build(local_graph, stored)

    for prefix in ("Réu", "Réunion", "Île Ré"):
        query = unicodedata.normalize(queried, prefix)
        found = graph.search_by_prefix(query, case_sensitive=case_sensitive)
        assert [c.iri for c in found] == [BASE + "0"]


@QUERY_FORMS
def test_exact_match_bonus_ignores_the_form(local_graph, queried):
    graph = local_graph(
        f'<owl:Class rdf:about="{BASE}a"><rdfs:label>Caféx</rdfs:label></owl:Class>'
        f'<owl:Class rdf:about="{BASE}b"><rdfs:label>'
        f"{unicodedata.normalize('NFD', 'Café')}</rdfs:label></owl:Class>"
    )

    for case_sensitive in (True, False):
        found = graph.search_by_prefix(
            unicodedata.normalize(queried, "Café"), case_sensitive=case_sensitive
        )
        assert [c.iri for c in found] == [BASE + "b", BASE + "a"]


@pytest.mark.skipif(folio.graph.rapidfuzz is None, reason="rapidfuzz is not installed")
def test_missing_query_still_finds_nothing(local_graph, monkeypatch):
    """OWLClass.label and .definition can be None, and callers pass them on."""
    monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, "rapidfuzz")
    graph = build(local_graph, "NFC")

    assert graph.search_by_label(None) == []
    assert graph.search_by_label(None, include_alt_labels=False) == []
    assert graph.search_by_definition(None) == []


@pytest.mark.skipif(
    folio.graph.marisa_trie is None, reason="marisa-trie is not installed"
)
@pytest.mark.parametrize("prefix", [None, ""])
def test_missing_prefix_still_lists_every_class(local_graph, prefix):
    graph = build(local_graph, "NFC")

    assert len(graph.search_by_prefix(prefix, case_sensitive=True)) == len(LABELS)
