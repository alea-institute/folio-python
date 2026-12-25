"""Expanded search treats nonpositive limits like every other ranked search."""

import asyncio

import pytest

CLASS = (
    '<owl:Class rdf:about="https://folio.openlegalstandard.org/road">'
    "<rdfs:label>Road</rdfs:label></owl:Class>"
)


@pytest.mark.parametrize("limit", [0, -1, -5])
def test_nonpositive_limits_return_nothing_and_skip_the_provider(local_graph, limit):
    class UnexpectedLLM:
        async def json_async(self, *args, **kwargs):
            raise AssertionError("A search for no results called the provider")

    graph = local_graph(CLASS)
    graph.llm = UnexpectedLLM()

    result = asyncio.run(graph.search_expanded("road", limit=limit))

    assert result.query == "road"
    assert (result.hits, result.expansions) == ([], [])
    assert (result.expansion_source, result.expansion_error) == ("none", None)


def test_positive_limit_is_unchanged(local_graph):
    pytest.importorskip("rapidfuzz")
    graph = local_graph(CLASS)

    result = asyncio.run(graph.search_expanded("road", limit=1))

    assert [hit.owl_class.label for hit in result.hits] == ["Road"]
