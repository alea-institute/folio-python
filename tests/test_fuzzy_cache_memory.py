"""Cached fuzzy searches must share one copy of the searched text."""

import unicodedata

import pytest

import folio.graph
from folio import FOLIO, kaos_search

BASE = "https://folio.openlegalstandard.org/"

pytestmark = pytest.mark.skipif(
    folio.graph.rapidfuzz is None, reason="rapidfuzz is not installed"
)


@pytest.fixture
def graph(local_graph, monkeypatch):
    monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, "rapidfuzz")
    search = FOLIO._basic_search
    search.cache_clear()
    # Each class owns enough aliases to fill a page of hits by itself.
    yield local_graph(
        "".join(
            f'<owl:Class rdf:about="{BASE}{index}">'
            f"<rdfs:label>Contract {index}</rdfs:label>"
            + "".join(
                f"<skos:altLabel>Contract {index} alias {alias}</skos:altLabel>"
                for alias in range(30)
            )
            + f"<skos:definition>Definition {index}.</skos:definition></owl:Class>"
            for index in range(20)
        )
    )
    search.cache_clear()


def test_unique_queries_share_the_searched_text(graph, monkeypatch):
    corpora = set()
    search = FOLIO._basic_search

    def recording(query, search_list, **kwargs):
        corpora.add(id(search_list))
        return search(query, search_list, **kwargs)

    monkeypatch.setattr(FOLIO, "_basic_search", staticmethod(recording))
    for index in range(20):
        assert len(graph.search_by_label(f"contract {index}", limit=8)) == 8
        graph.search_by_label(f"contract {index}", include_alt_labels=False)
        graph.search_by_definition(f"definition {index}")

    # Labels with aliases, primary labels, and definitions.
    assert len(corpora) == 3


def test_changed_text_replaces_the_shared_copy(graph, local_graph):
    assert graph.search_by_label("Contract 1", limit=1)[0][0].iri == BASE + "1"

    # local_graph replaces the loader that refresh() uses.
    local_graph(
        f'<owl:Class rdf:about="{BASE}new"><rdfs:label>Lease</rdfs:label>'
        "<skos:definition>A lease.</skos:definition></owl:Class>"
    )
    graph.refresh()

    assert [c.iri for c, _ in graph.search_by_label("lease")] == [BASE + "new"]
    assert [c.iri for c, _ in graph.search_by_definition("lease")] == [BASE + "new"]


@pytest.mark.parametrize("limit", [1, 3, 10, 25])
def test_alias_heavy_classes_do_not_crowd_out_others(graph, limit):
    results = graph.search_by_label("contract", limit=limit)

    iris = [item.iri for item, _ in results]
    assert len(iris) == len(set(iris)) == min(limit, 20)
    scores = [score for _, score in results]
    assert scores == sorted(scores, reverse=True)


def test_later_searches_do_not_compose_the_ontology_again(graph, monkeypatch):
    graph.search_by_label("contract 1")
    graph.search_by_label("contract 1", include_alt_labels=False)
    graph.search_by_definition("definition 1")

    composed = []
    normalize = unicodedata.normalize

    def recording(form, text):
        composed.append(text)
        return normalize(form, text)

    monkeypatch.setattr(unicodedata, "normalize", recording)
    for query in ("contract 1", "contract 2"):
        graph.search_by_label(query)
        graph.search_by_label(query, include_alt_labels=False)
        graph.search_by_definition(query)

    assert set(composed) == {"contract 1", "contract 2"}


def test_edited_definition_reaches_the_next_search(graph):
    assert graph.search_by_definition("maritime salvage")[0][0].iri != BASE + "7"

    graph[BASE + "7"].definition = "A maritime salvage claim."

    assert graph.search_by_definition("maritime salvage")[0][0].iri == BASE + "7"


def test_classes_without_a_definition_are_not_returned(local_graph, graph):
    mixed = local_graph(
        f'<owl:Class rdf:about="{BASE}bare"><rdfs:label>Lease</rdfs:label></owl:Class>'
        f'<owl:Class rdf:about="{BASE}defined"><rdfs:label>Rent</rdfs:label>'
        "<skos:definition>A lease payment.</skos:definition></owl:Class>"
    )

    assert [c.iri for c, _ in mixed.search_by_definition("lease")] == [BASE + "defined"]
    mixed["defined"].definition = None
    assert mixed.search_by_definition("lease") == []
