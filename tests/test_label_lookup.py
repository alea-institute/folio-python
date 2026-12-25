"""Exact label lookups return each match once and honour their filters."""

import pytest

BASE = "https://folio.openlegalstandard.org/"


def names(items):
    return [item.iri.removeprefix(BASE) for item in items]


@pytest.fixture
def graph(local_graph):
    return local_graph(f"""
        <owl:Class rdf:about="{BASE}every-role">
            <rdfs:label>Shared</rdfs:label><skos:prefLabel>Shared</skos:prefLabel>
            <skos:altLabel>Shared</skos:altLabel>
            <skos:altLabel xml:lang="en-gb">Shared</skos:altLabel>
            <skos:hiddenLabel>Shared</skos:hiddenLabel>
        </owl:Class>
        <owl:Class rdf:about="{BASE}preferred">
            <rdfs:label>Other</rdfs:label><skos:prefLabel>Shared</skos:prefLabel>
            <skos:hiddenLabel>Shared</skos:hiddenLabel>
        </owl:Class>
        <owl:Class rdf:about="{BASE}hidden-first">
            <rdfs:label>Another</rdfs:label><skos:hiddenLabel>Shared</skos:hiddenLabel>
            <skos:altLabel>Shared</skos:altLabel>
        </owl:Class>
        <owl:Class rdf:about="{BASE}hidden">
            <rdfs:label>Third</rdfs:label><skos:hiddenLabel>Shared</skos:hiddenLabel>
        </owl:Class>
        <owl:ObjectProperty rdf:about="{BASE}property">
            <rdfs:label>linked</rdfs:label><skos:prefLabel>linked</skos:prefLabel>
        </owl:ObjectProperty>
    """)


def test_get_by_label_returns_each_class_once(graph):
    assert names(graph.get_by_label("Shared")) == ["every-role"]
    assert names(graph.get_by_label("Shared", include_alt_labels=True)) == [
        "every-role",
        "preferred",
        "hidden-first",
        "hidden",
    ]


def test_get_by_alt_label_returns_each_class_once(graph):
    assert names(graph.get_by_alt_label("Shared")) == [
        "every-role",
        "preferred",
        "hidden-first",
        "hidden",
    ]
    # The default also accepts a primary label.
    assert names(graph.get_by_alt_label("Third")) == ["hidden"]


def test_get_by_alt_label_can_exclude_hidden_labels(graph):
    matches = graph.get_by_alt_label("Shared", include_hidden_labels=False)

    assert names(matches) == ["every-role", "preferred", "hidden-first"]
    assert graph.get_by_alt_label("Third", include_hidden_labels=False) == []


def test_hidden_label_filter_follows_refresh(graph, local_graph):
    # local_graph replaces the loader that refresh() uses.
    local_graph(
        f'<owl:Class rdf:about="{BASE}now-alias"><rdfs:label>New</rdfs:label>'
        "<skos:altLabel>Shared</skos:altLabel></owl:Class>"
    )
    graph.refresh()

    matches = graph.get_by_alt_label("Shared", include_hidden_labels=False)
    assert names(matches) == ["now-alias"]


def test_get_properties_by_label_returns_each_property_once(graph):
    assert names(graph.get_properties_by_label("linked")) == ["property"]


def test_label_indexes_hold_each_position_once(graph):
    for index in (
        graph.label_to_index,
        graph.alt_label_to_index,
        graph.property_label_to_index,
    ):
        for positions in index.values():
            assert len(positions) == len(set(positions))
