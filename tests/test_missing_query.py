"""A missing query, such as an absent definition, finds nothing on either backend."""

import pytest

from folio import kaos_search

BASE = "https://folio.openlegalstandard.org/"


@pytest.fixture(params=["auto", "rapidfuzz"])
def graph(request, local_graph, monkeypatch):
    if request.param == "auto" and not kaos_search.KAOS_AVAILABLE:
        pytest.skip("kaos-nlp-core is not installed")
    if request.param == "rapidfuzz":
        pytest.importorskip("rapidfuzz")
    monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, request.param)
    return local_graph(
        f'<owl:Class rdf:about="{BASE}lease"><rdfs:label>Lease</rdfs:label>'
        "</owl:Class>"
        f'<owl:Class rdf:about="{BASE}rent"><rdfs:label>Rent</rdfs:label>'
        "<skos:definition>A lease payment.</skos:definition></owl:Class>"
    )


def test_missing_queries_find_nothing(graph):
    lease = graph["lease"]

    assert graph.search_by_definition(lease.definition) == []
    assert graph.search_by_label(lease.preferred_label) == []
    assert graph.search_by_label(lease.preferred_label, include_alt_labels=False) == []


def test_present_queries_still_match(graph):
    assert graph.search_by_label("Lease")[0][0].iri == BASE + "lease"
    assert graph.search_by_definition("lease payment")[0][0].iri == BASE + "rent"
