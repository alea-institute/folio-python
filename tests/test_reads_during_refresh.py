"""Reading a graph while another thread refreshes it.

A trace function runs refresh() before one chosen line of the reading method, and
the test repeats that for every line. Each result must match the old or the new
ontology. Threads would hit the same gaps, but only by chance.
"""

import sys

import pytest

import folio.graph
from folio import FOLIO

BASE = "https://folio.openlegalstandard.org/"
THING = "http://www.w3.org/2002/07/owl#Thing"
MARKUP = (
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
    'xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#" '
    'xmlns:owl="http://www.w3.org/2002/07/owl#" '
    'xmlns:skos="http://www.w3.org/2004/02/skos/core#">{}</rdf:RDF>'
)


def ontology(names):
    """Return a chain of classes, each with a property that links it to the last."""
    last = names[-1]
    properties = [
        f'<owl:ObjectProperty rdf:about="{BASE}P{name}">'
        f"<rdfs:label>has {name}</rdfs:label>"
        f'<rdfs:domain rdf:resource="{BASE}{name}"/>'
        f'<rdfs:range rdf:resource="{BASE}{last}"/></owl:ObjectProperty>'
        for name in names
    ]
    classes = [
        f'<owl:Class rdf:about="{BASE}{name}"><rdfs:label>Lease {name}</rdfs:label>'
        f"<skos:altLabel>rental {name}</skos:altLabel>"
        f"<skos:definition>A lease {name} grants land.</skos:definition>"
        f'<rdfs:subClassOf rdf:resource="{parent}"/>'
        f"<rdfs:subClassOf><owl:Restriction>"
        f'<owl:onProperty rdf:resource="{BASE}P{name}"/>'
        f'<owl:someValuesFrom rdf:resource="{BASE}{last}"/>'
        f"</owl:Restriction></rdfs:subClassOf></owl:Class>"
        for name, parent in zip(names, [THING, *(BASE + name for name in names)])
    ]
    return MARKUP.format("".join(properties + classes))


# R1 and R2 are in both, at other positions; the new one is shorter.
OLD = ontology(["R5", "R4", "R3", "R1", "R2"])
NEW = ontology(["R1", "R2"])


def iris(items):
    return [item.iri for item in items]


def scored(items):
    return [(item.iri, score) for item, score in items]


READS = {
    "getitem": lambda g: g["R2"] and g["R2"].iri,
    "get_property": lambda g: g.get_property("PR2") and g.get_property("PR2").iri,
    "get_by_label": lambda g: iris(g.get_by_label("Lease R2")),
    "get_by_alt_label": lambda g: iris(g.get_by_alt_label("rental R2")),
    "get_properties_by_label": lambda g: iris(g.get_properties_by_label("has R2")),
    "get_children": lambda g: iris(g.get_children("R1")),
    "get_parents": lambda g: iris(g.get_parents("R2")),
    "get_subgraph": lambda g: iris(g.get_subgraph("R1")),
    "search_by_prefix": lambda g: iris(g.search_by_prefix("Lease")),
    "case_sensitive_prefix": lambda g: iris(
        g.search_by_prefix("Lease", case_sensitive=True)
    ),
    "search_by_label": lambda g: scored(g.search_by_label("lease R2")),
    "search_by_definition": lambda g: scored(g.search_by_definition("lease land")),
    "query": lambda g: iris(g.query(label="lease", parent_iri="R1")),
    "query_properties": lambda g: iris(g.query_properties(label="has")),
    "find_connections": lambda g: [
        (s.iri, p.iri, o.iri) for s, p, o in g.find_connections("R1")
    ],
}


@pytest.fixture
def make_graph(monkeypatch):
    """Return a function that loads the old ontology; refresh() then loads the new."""

    def make():
        source = iter([OLD, NEW])
        monkeypatch.setattr(FOLIO, "load_owl", lambda *args, **kwargs: next(source))
        return FOLIO(use_cache=False)

    if folio.graph.alea_llm_client is not None:
        monkeypatch.setattr(folio.graph, "alea_llm_client", None)
    return make


def read_with_refresh_at(graph, read, stop):
    """Refresh before the given traced line; report whether that line was reached."""
    lines = 0

    def trace(frame, event, _):
        nonlocal lines
        if not frame.f_code.co_filename.endswith("graph.py"):
            return None
        if event == "line":
            if lines == stop:
                sys.settrace(None)
                frame.f_trace = None
                graph.refresh()
            lines += 1
        return trace

    previous = sys.gettrace()
    sys.settrace(trace)
    try:
        result = read(graph)
    finally:
        sys.settrace(previous)
    return result, lines > stop


@pytest.mark.parametrize("name", READS)
@pytest.mark.parametrize("backend", ["auto", "rapidfuzz"])
def test_a_read_sees_one_ontology(monkeypatch, make_graph, name, backend):
    monkeypatch.setenv("FOLIO_SEARCH_BACKEND", backend)
    if name.startswith("search_by_") and name != "search_by_prefix":
        pytest.importorskip("rapidfuzz")
    read = READS[name]
    graph = make_graph()
    old = read(graph)
    graph.refresh()
    new = read(graph)
    assert old and new

    stop, reached = 0, True
    while reached:
        graph = make_graph()
        result, reached = read_with_refresh_at(graph, read, stop)
        assert result in (old, new), f"refresh before line {stop}"
        assert read(graph) == (new if reached else old)
        stop += 1
    assert stop > 1


def test_a_view_shares_the_graph_and_its_caches(make_graph):
    graph = make_graph()
    view = graph._view()
    assert view.classes is graph.classes
    assert view._prefix_cache is graph._prefix_cache
    assert view._view() is view
    assert not graph._is_view
