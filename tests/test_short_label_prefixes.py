"""Prefix search covers labels of every length, with and without marisa-trie."""

import pytest

import folio.graph

BASE = "https://folio.openlegalstandard.org/"


def owl_class(name, label, alias=None):
    alt = f"<skos:altLabel>{alias}</skos:altLabel>" if alias else ""
    return (
        f'<owl:Class rdf:about="{BASE}{name}"><rdfs:label>{label}</rdfs:label>'
        f"{alt}</owl:Class>"
    )


CLASSES = (
    owl_class("law", "NY Penal Law")
    + owl_class("state", "New York", "NY")
    + owl_class("grade", "N")
    + owl_class("lower", "nylon")
)


@pytest.fixture(params=["marisa-trie", "scan"])
def graph(request, local_graph, monkeypatch):
    if request.param == "scan":
        monkeypatch.setattr(folio.graph, "marisa_trie", None)
    elif folio.graph.marisa_trie is None:
        pytest.skip("requires marisa-trie")
    return local_graph(CLASSES)


@pytest.mark.parametrize(
    ("prefix", "case_sensitive", "expected"),
    [
        ("NY", True, ["law", "state"]),
        ("ny", False, ["lower", "law", "state"]),
        ("N", True, ["grade", "state", "law"]),
        ("n", False, ["grade", "lower", "state", "law"]),
    ],
)
def test_short_labels_match(graph, prefix, case_sensitive, expected):
    results = graph.search_by_prefix(prefix, case_sensitive=case_sensitive)

    assert [item.iri for item in results] == [BASE + name for name in expected]


def test_an_exact_short_label_comes_first(local_graph):
    graph = local_graph(owl_class("law", "UK law") + owl_class("country", "UK"))

    assert [item.label for item in graph.search_by_prefix("UK")] == ["UK", "UK law"]
