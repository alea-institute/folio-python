"""Nonpositive limits return no results from every ranked search method."""

import asyncio

import pytest

import folio.graph
from folio import kaos_search

BASE = "https://folio.openlegalstandard.org/"
CLASSES = "".join(
    f'<owl:Class rdf:about="{BASE}{index}"><rdfs:label>Road {index}</rdfs:label>'
    f"<skos:definition>A road numbered {index}.</skos:definition></owl:Class>"
    for index in range(4)
)


@pytest.fixture(params=["rapidfuzz", "kaos"])
def search_backend(request, monkeypatch):
    if request.param == "kaos":
        if not kaos_search.KAOS_AVAILABLE:
            pytest.skip("kaos-nlp-core is not installed")
        monkeypatch.delenv(kaos_search.SEARCH_BACKEND_ENV, raising=False)
    else:
        if folio.graph.rapidfuzz is None:
            pytest.skip("rapidfuzz is not installed")
        monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, "rapidfuzz")
    return request.param


@pytest.mark.parametrize("limit", [0, -1, -5])
def test_nonpositive_limits_return_nothing(local_graph, search_backend, limit):
    graph = local_graph(CLASSES)

    for include_alt_labels in (True, False):
        assert graph.search_by_label("road", include_alt_labels, limit=limit) == []
    assert graph.search_by_definition("road", limit=limit) == []


def test_positive_limits_still_bound_results(local_graph, search_backend):
    graph = local_graph(CLASSES)

    assert len(graph.search_by_label("road", limit=3)) == 3
    assert len(graph.search_by_definition("road", limit=3)) == 3


@pytest.mark.parametrize("limit", [0, -1])
def test_nonpositive_llm_limits_skip_the_provider(local_graph, limit):
    class UnexpectedLLM:
        async def json_async(self, *args, **kwargs):
            raise AssertionError("A search for no results called the provider")

    graph = local_graph(CLASSES)
    graph.llm = UnexpectedLLM()

    async def search():
        return (
            await graph.search_by_llm("road", graph.classes, limit=limit),
            await graph.parallel_search_by_llm("road", [graph.classes], limit=limit),
        )

    assert asyncio.run(search()) == ([], [])
