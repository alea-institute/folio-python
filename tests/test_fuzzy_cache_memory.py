"""Cached fuzzy searches must share one copy of the searched text."""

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
