"""parse_owl() adds an ontology to a graph without repeating or losing links."""

import pytest

from folio import kaos_search
from folio.models import NSMAP

BASE = "https://folio.openlegalstandard.org/"


def concept(name, parent=None):
    link = f'<rdfs:subClassOf rdf:resource="{BASE}{parent}"/>' if parent else ""
    return (
        f'<owl:Class rdf:about="{BASE}{name}"><rdfs:label>{name}</rdfs:label>'
        f"<skos:definition>About {name}.</skos:definition>{link}</owl:Class>"
    )


def ontology(*concepts):
    namespaces = " ".join(f'xmlns:{k}="{v}"' for k, v in NSMAP.items() if k)
    return f"<rdf:RDF {namespaces}>{''.join(concepts)}</rdf:RDF>"


def test_additional_ontology_adds_each_link_once(local_graph):
    graph = local_graph(concept("root") + concept("leaf", "root"))

    graph.parse_owl(ontology(concept("extra", "root")))
    graph.parse_owl(ontology(concept("later", "leaf")))

    assert graph["root"].parent_class_of == [BASE + "leaf", BASE + "extra"]
    assert graph["leaf"].parent_class_of == [BASE + "later"]
    assert graph.class_edges == {
        BASE + "root": [BASE + "leaf", BASE + "extra"],
        BASE + "leaf": [BASE + "later"],
    }


def test_additional_ontology_can_supply_a_missing_parent(local_graph):
    graph = local_graph(concept("leaf", "root"))

    graph.parse_owl(ontology(concept("root")))

    assert [c.iri for c in graph.get_children("root")] == [BASE + "leaf"]
    assert graph.class_edges == {BASE + "root": [BASE + "leaf"]}


@pytest.mark.parametrize("backend", ["auto", "rapidfuzz"])
def test_searches_see_an_additional_ontology(local_graph, monkeypatch, backend):
    pytest.importorskip("rapidfuzz")
    monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, backend)
    graph = local_graph(concept("root"))
    assert graph.search_by_label("extra", limit=1) != [(graph["extra"], 100.0)]
    graph.search_by_definition("extra")

    graph.parse_owl(ontology(concept("extra", "root")))

    assert graph.search_by_label("extra")[0] == (graph["extra"], 100.0)
    assert graph.search_by_definition("extra")[0][0].iri == BASE + "extra"
