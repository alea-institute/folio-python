"""Triple queries use one index per position instead of a scan per value."""

import pytest

BASE = "https://folio.openlegalstandard.org/"
COUNT = 300  # More than the 128 results the former cache retained.


@pytest.fixture
def graph(local_graph):
    return local_graph(
        "".join(
            f'<owl:Class rdf:about="{BASE}{index}"><rdfs:label>Class {index % 7}'
            f'</rdfs:label><rdfs:subClassOf rdf:resource="{BASE}{index // 2}"/>'
            "</owl:Class>"
            for index in range(1, COUNT)
        )
    )


def queries(graph):
    return (
        graph.get_triples_by_subject,
        graph.get_triples_by_predicate,
        graph.get_triples_by_object,
    )


def test_queries_match_a_scan_in_graph_order(graph):
    for position, query in enumerate(queries(graph)):
        for value in {triple[position] for triple in graph.triples}:
            expected = [t for t in graph.triples if t[position] == value]
            assert query(value) == expected
        assert query("absent") == []


def test_repeated_queries_do_not_rescan_the_graph(graph):
    class CountingTriples(tuple):
        scans = 0

        def __iter__(self):
            CountingTriples.scans += 1
            return super().__iter__()

    graph._set_triple_snapshot(CountingTriples(graph.triples))
    for query in queries(graph):
        for index in range(COUNT):
            query(f"{BASE}{index}")
    assert CountingTriples.scans == 3


def test_results_are_independent_and_follow_refresh(graph, local_graph):
    subject = f"{BASE}1"
    for query in queries(graph):
        query(subject).clear()
    assert len(graph.get_triples_by_subject(subject)) == 2

    # local_graph replaces the loader that refresh() uses.
    local_graph(
        f'<owl:Class rdf:about="{subject}"><rdfs:label>New</rdfs:label></owl:Class>'
    )
    graph.refresh()
    assert graph.get_triples_by_subject(subject) == [(subject, "rdfs:label", "New")]
    assert graph.get_triples_by_object("Class 1") == []
