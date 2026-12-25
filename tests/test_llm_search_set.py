"""LLM search returns only classes from the set it was asked to search."""

import asyncio
from types import SimpleNamespace

import pytest

pytest.importorskip("alea_llm_client")

BASE = "https://folio.openlegalstandard.org/"


@pytest.fixture
def graph(local_graph):
    graph = local_graph(
        "".join(
            f'<owl:Class rdf:about="{BASE}{name}"><rdfs:label>{name}</rdfs:label>'
            "</owl:Class>"
            for name in ("road", "street", "avenue")
        )
    )

    class EveryClassLLM:
        """Name real classes whether or not the prompt offered them."""

        async def json_async(self, prompt, **kwargs):
            return SimpleNamespace(
                data={
                    "results": [
                        {"iri": BASE + "avenue", "relevance": 10},
                        {"iri": BASE + "road", "relevance": 9},
                        {"iri": BASE + "street", "relevance": 8},
                    ]
                }
            )

    graph.llm = EveryClassLLM()
    return graph


@pytest.mark.parametrize("include_reason", [False, True])
def test_classes_outside_the_search_set_are_dropped(graph, include_reason):
    offered = [graph[BASE + "road"], graph[BASE + "street"]]

    results = asyncio.run(
        graph.search_by_llm("road", offered, include_reason=include_reason)
    )

    assert [result[0].label for result in results] == ["road", "street"]
    assert [result[1] for result in results] == [9, 8]


@pytest.mark.parametrize(
    "make_set", [iter, tuple, lambda classes: (c for c in classes)]
)
def test_search_set_may_be_any_iterable(graph, make_set):
    offered = make_set([graph[BASE + "road"], graph[BASE + "street"]])

    results = asyncio.run(graph.search_by_llm("road", offered))

    assert [result[0].label for result in results] == ["road", "street"]


def test_parallel_search_keeps_to_the_union_of_its_sets(graph):
    sets = [[graph[BASE + "road"]], [graph[BASE + "street"]]]

    results = asyncio.run(graph.parallel_search_by_llm("road", sets))

    assert [result[0].label for result in results] == ["road", "street"]
