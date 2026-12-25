"""A refreshed ontology is also what the next process loads from the cache."""

import lxml.etree
import pytest

import folio.graph
from folio import FOLIO

HTTP_URL = "https://example.org/ontology.owl"
TEMPLATE = """<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
    xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
    xmlns:owl="http://www.w3.org/2002/07/owl#">
<owl:Class rdf:about="https://example.org/road"><rdfs:label>{}</rdfs:label></owl:Class>
</rdf:RDF>"""


@pytest.fixture
def source(tmp_path, monkeypatch):
    """Serve a changing URL, with the disk cache in tmp_path."""
    monkeypatch.setattr(folio.graph, "alea_llm_client", None)
    load, save = FOLIO.load_cache, FOLIO.save_cache
    monkeypatch.setattr(
        FOLIO, "load_cache", staticmethod(lambda **k: load(cache_path=tmp_path, **k))
    )
    monkeypatch.setattr(
        FOLIO, "save_cache", staticmethod(lambda **k: save(cache_path=tmp_path, **k))
    )
    state = {"response": TEMPLATE.format("Old"), "root": tmp_path}
    monkeypatch.setattr(
        FOLIO, "load_owl_http", staticmethod(lambda http_url: state["response"])
    )
    return state


def labels(graph):
    return [owl_class.label for owl_class in graph.classes]


def test_next_graph_loads_the_refreshed_ontology(source):
    graph = FOLIO("http", HTTP_URL)
    source["response"] = TEMPLATE.format("New")
    graph.refresh()

    assert labels(graph) == ["New"]
    assert labels(FOLIO("http", HTTP_URL)) == ["New"]


def test_uncached_graph_does_not_write_the_cache(source):
    FOLIO("http", HTTP_URL, use_cache=False).refresh()

    assert list(source["root"].rglob("*.owl")) == []


def test_failed_refresh_keeps_the_cached_ontology(source):
    graph = FOLIO("http", HTTP_URL)
    source["response"] = "<broken"

    with pytest.raises(lxml.etree.XMLSyntaxError):
        graph.refresh()

    assert labels(graph) == labels(FOLIO("http", HTTP_URL)) == ["Old"]


def test_unwritable_cache_does_not_undo_a_refresh(source, monkeypatch):
    graph = FOLIO("http", HTTP_URL)
    source["response"] = TEMPLATE.format("New")

    def refuse(**kwargs):
        raise PermissionError(30, "Read-only file system")

    monkeypatch.setattr(FOLIO, "save_cache", staticmethod(refuse))
    graph.refresh()

    assert labels(graph) == ["New"]
