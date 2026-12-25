"""Iterating over a graph visits each class once and then stops."""

from itertools import islice

import pytest

BASE = "https://folio.openlegalstandard.org/"


@pytest.fixture
def graph(local_graph):
    return local_graph(
        "".join(
            f'<owl:Class rdf:about="{BASE}{name}"><rdfs:label>{name}</rdfs:label>'
            "</owl:Class>"
            for name in ("lease", "rent", "tenant")
        )
    )


def test_iteration_ends_after_the_last_class(graph):
    # islice() keeps a failure from hanging the suite.
    assert list(islice(graph, len(graph) + 5)) == graph.classes


def test_each_iteration_starts_over(graph):
    first, second = iter(graph), iter(graph)

    assert next(first) is graph.classes[0]
    assert next(second) is graph.classes[0]


def test_index_lookups_are_unchanged(graph):
    assert graph[1] is graph.classes[1]
    assert graph[len(graph)] is None
