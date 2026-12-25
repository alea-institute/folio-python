"""Reading a graph while another thread refreshes it.

A trace function runs refresh() before one chosen line of the reading method, and
the test repeats that for every line. Each result must match the old or the new
ontology. Threads would hit the same gaps, but only by chance.
"""

import asyncio
import sys
import threading
from types import SimpleNamespace

import pytest

import folio.graph
from folio import FOLIO, FOLIO_TYPE_IRIS, FOLIOTypes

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

    def make(old=OLD, new=NEW):
        source = iter([old, new])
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


BRANCHES = (FOLIOTypes.AREA_OF_LAW, FOLIOTypes.EVENT)


def branches(version):
    """Return two branches with the same IRIs in every version, but other labels."""
    return MARKUP.format(
        "".join(
            f'<owl:Class rdf:about="{BASE}{FOLIO_TYPE_IRIS[branch]}">'
            f"<rdfs:label>{branch.value}</rdfs:label></owl:Class>"
            f'<owl:Class rdf:about="{BASE}{branch.name}">'
            f"<rdfs:label>lease {version}</rdfs:label>"
            f"<skos:definition>A lease of land, {version}.</skos:definition>"
            f'<rdfs:subClassOf rdf:resource="{BASE}{FOLIO_TYPE_IRIS[branch]}"/>'
            "</owl:Class>"
            for branch in BRANCHES
        )
    )


class Model:
    """Answer an expansion prompt with terms, and a search prompt with classes."""

    async def json_async(self, prompt, **kwargs):
        await asyncio.sleep(0)
        if "relevance" in str(prompt):
            return SimpleNamespace(
                data=[{"iri": BASE + b.name, "relevance": 5} for b in BRANCHES]
            )
        return SimpleNamespace(data=["land", "rent"], metadata={})


def leases(classes):
    return sorted(c.label for c in classes if c.label.startswith("lease"))


SEVERAL_READS = {
    "get_folio_branches": lambda g: leases(
        c for classes in g.get_folio_branches().values() for c in classes
    ),
    "format_classes_for_llm": lambda g: g.format_classes_for_llm(
        folio.graph.OWLClass(iri=b.name, sub_class_of=[BASE + b.name]) for b in BRANCHES
    ),
    "search_by_llm": lambda g: leases(
        c for c, _ in asyncio.run(g.search_by_llm("lease", list(g)))
    ),
    "parallel_search_by_llm": lambda g: leases(
        c for c, _ in asyncio.run(g.parallel_search_by_llm("lease"))
    ),
    "search_expanded": lambda g: leases(
        hit.owl_class for hit in asyncio.run(g.search_expanded("lease")).hits
    ),
}


@pytest.mark.parametrize("name", SEVERAL_READS)
def test_a_method_with_several_reads_sees_one_ontology(monkeypatch, make_graph, name):
    if "search" in name:
        pytest.importorskip("rapidfuzz")
        pytest.importorskip("alea_llm_client")
    monkeypatch.setattr(
        folio.graph, "FOLIO_TYPE_IRIS", {b: FOLIO_TYPE_IRIS[b] for b in BRANCHES}
    )
    read = SEVERAL_READS[name]

    def make():
        graph = make_graph(branches("old"), branches("new"))
        graph.llm, graph.llm_kwargs = Model(), {}
        return graph

    graph = make()
    old = read(graph)
    graph.refresh()
    new = read(graph)
    assert "old" in str(old) and "new" in str(new)

    stop, reached = 0, True
    while reached:
        result, reached = read_with_refresh_at(make(), read, stop)
        assert result in (old, new), f"refresh before line {stop}"
        stop += 1
    assert stop > 1


def test_expansions_stay_cached_for_the_graph(make_graph):
    """The view that a search reads must not become the owner of the cache."""
    pytest.importorskip("rapidfuzz")
    graph = make_graph()
    graph.llm, graph.llm_kwargs = Model(), {}
    sources = [
        asyncio.run(graph.search_expanded("lease")).expansion_source for _ in range(2)
    ]
    assert sources == ["llm", "cache"]


def test_a_lookup_copies_the_graph_only_when_a_refresh_overlaps(
    monkeypatch, make_graph
):
    graph = make_graph()
    graph.search_by_prefix("Lease")  # a new search takes a view; a cached one does not
    views = []
    view = FOLIO._view
    monkeypatch.setattr(FOLIO, "_view", lambda self: views.append(1) or view(self))

    graph.get_by_label("Lease R2")
    graph.search_by_prefix("Lease")
    graph.get_children("R1")
    with pytest.raises(TypeError):
        graph.find_connections("R1", 5)

    assert views == []


def test_threads_read_whole_ontologies_during_refreshes(monkeypatch, make_graph):
    graph = make_graph(branches("old"), branches("new"))
    versions = [branches("old"), branches("new"), "<not xml"]
    calls = iter(versions * 20)
    monkeypatch.setattr(FOLIO, "load_owl", lambda *args, **kwargs: next(calls))
    done = threading.Event()
    problems = []

    def reader():
        while not done.is_set():
            try:
                found = SEVERAL_READS["get_folio_branches"](graph)
                if len(found) != 2 or len(set(found)) != 1:
                    problems.append(found)
            except Exception as error:  # reported below, from the main thread
                problems.append(repr(error))

    def refresher():
        for _ in range(30):
            try:
                graph.refresh()
            except folio.graph.lxml.etree.XMLSyntaxError:
                pass  # every third download is damaged

    readers = [threading.Thread(target=reader) for _ in range(6)]
    refreshers = [threading.Thread(target=refresher) for _ in range(2)]
    for thread in readers + refreshers:
        thread.start()
    for thread in refreshers:
        thread.join()
    done.set()
    for thread in readers:
        thread.join()

    assert problems == []
