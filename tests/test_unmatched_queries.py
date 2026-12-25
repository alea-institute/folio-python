"""A query that matches nothing returns nothing from the RapidFuzz backend."""

import pytest

import folio.graph
from folio import kaos_search

BASE = "https://folio.openlegalstandard.org/"

pytestmark = pytest.mark.skipif(
    folio.graph.rapidfuzz is None, reason="rapidfuzz is not installed"
)


@pytest.fixture
def graph(local_graph, monkeypatch):
    monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, "rapidfuzz")
    return local_graph(
        "".join(
            f'<owl:Class rdf:about="{BASE}{label}"><rdfs:label>{label}</rdfs:label>'
            f"<skos:altLabel>{label} alias</skos:altLabel>"
            f"<skos:definition>A public {label}.</skos:definition></owl:Class>"
            for label in ("Road", "Street", "Avenue")
        )
    )


@pytest.mark.parametrize("query", ["", "   ", "!!!", "\u2014", "\U0001f642", "\u7834"])
def test_query_without_a_match_returns_no_classes(graph, query):
    assert graph.search_by_label(query) == []
    assert graph.search_by_label(query, include_alt_labels=False) == []
    assert graph.search_by_definition(query) == []


def test_only_unmatched_classes_are_dropped(graph):
    labels = graph.search_by_label("road")
    definitions = graph.search_by_definition("road")

    assert (labels[0][0].label, labels[0][1]) == ("Road", 100.0)
    assert (definitions[0][0].label, definitions[0][1]) == ("Road", 100.0)
    assert all(score > 0 for _, score in labels + definitions)
