"""Refresh failures keep the previous ontology queryable."""

import httpx
import lxml.etree
import pytest

from folio import FOLIO
from folio.models import NSMAP


BASE = "https://folio.openlegalstandard.org/"


def ontology(edition):
    namespaces = " ".join(
        f'xmlns:{prefix}="{uri}"' for prefix, uri in NSMAP.items() if prefix is not None
    )
    return f"""<rdf:RDF {namespaces}>
        <owl:Ontology>
            <dc:title>{edition} ontology</dc:title>
        </owl:Ontology>
        <owl:Class rdf:about="{BASE}R{edition}Parent">
            <rdfs:label>Parent of {edition}</rdfs:label>
        </owl:Class>
        <owl:Class rdf:about="{BASE}R{edition}Child">
            <rdfs:label>{edition} child</rdfs:label>
            <skos:altLabel>{edition} alias</skos:altLabel>
            <rdfs:subClassOf rdf:resource="{BASE}R{edition}Parent"/>
        </owl:Class>
        <owl:ObjectProperty rdf:about="{BASE}P{edition}">
            <rdfs:label>links {edition}</rdfs:label>
            <skos:prefLabel>{edition} link</skos:prefLabel>
            <rdfs:domain rdf:resource="{BASE}R{edition}Parent"/>
            <rdfs:range rdf:resource="{BASE}R{edition}Child"/>
        </owl:ObjectProperty>
    </rdf:RDF>"""


def assert_queries(graph, edition):
    parent = f"{BASE}R{edition}Parent"
    child = f"{BASE}R{edition}Child"
    property_iri = f"{BASE}P{edition}"
    relation = f"links {edition}"
    triple = (parent, relation, child)

    assert graph.title == f"{edition} ontology"
    assert graph[child].label == f"{edition} child"
    assert [item.iri for item in graph.get_children(parent)] == [child]
    assert [item.iri for item in graph.get_by_alt_label(f"{edition} alias")] == [child]
    assert [item.iri for item in graph.search_by_prefix(edition, True)] == [child]
    assert [item.iri for item in graph.search_by_prefix(edition.lower())] == [child]
    assert graph.get_property(property_iri).label == relation
    assert [item.iri for item in graph.get_properties_by_label(relation)] == [
        property_iri
    ]
    assert triple in graph.get_triples_by_subject(parent)
    assert graph.get_triples_by_predicate(relation) == [triple]
    assert triple in graph.get_triples_by_object(child)


@pytest.mark.parametrize(
    ("failure", "error"),
    [
        ("load", httpx.ConnectError),
        ("xml", lxml.etree.XMLSyntaxError),
        ("index", RuntimeError),
    ],
)
def test_refresh_failure_preserves_graph_and_retry_replaces_it(
    monkeypatch, failure, error
):
    monkeypatch.setattr("folio.graph.alea_llm_client", None)
    source = "https://example.org/ontology.owl"
    attempts = []

    def load_owl(**kwargs):
        attempts.append((kwargs["http_url"], kwargs["use_cache"]))
        if len(attempts) == 1:
            return ontology("Legacy")
        if len(attempts) == 2:
            if failure == "load":
                raise httpx.ConnectError("injected download failure")
            if failure == "xml":
                return "<broken>"
        return ontology("Renewed")

    monkeypatch.setattr(FOLIO, "load_owl", staticmethod(load_owl))
    # refresh() also caches the ontology; keep this one out of the real cache.
    monkeypatch.setattr(FOLIO, "save_cache", staticmethod(lambda **kwargs: None))
    graph = FOLIO(source_type="http", http_url=source)
    original_tree = graph.tree
    original_parser = graph.parser
    sentinel = object()
    graph._kaos_indices._labels[True] = sentinel
    graph._kaos_indices._definitions = sentinel
    assert_queries(graph, "Legacy")

    build_prefix_rank_bonus = FOLIO._build_prefix_rank_bonus

    def fail_during_index_build(candidate):
        build_prefix_rank_bonus(candidate)
        raise RuntimeError("injected index failure")

    with monkeypatch.context() as patch:
        if failure == "index":
            patch.setattr(FOLIO, "_build_prefix_rank_bonus", fail_during_index_build)
        with pytest.raises(error):
            graph.refresh()

    assert_queries(graph, "Legacy")
    assert graph.tree is original_tree
    assert graph.parser is original_parser
    assert graph._kaos_indices._labels[True] is sentinel
    assert graph._kaos_indices._definitions is sentinel

    graph.refresh()

    assert attempts == [(source, True), (source, False), (source, False)]
    assert_queries(graph, "Renewed")
    assert graph.tree is not original_tree
    assert graph[f"{BASE}RLegacyChild"] is None
    assert graph.get_by_alt_label("Legacy alias") == []
    assert graph.search_by_prefix("Legacy", True) == []
    assert graph.search_by_prefix("legacy") == []
    assert graph.get_property(f"{BASE}PLegacy") is None
    assert graph.get_properties_by_label("links Legacy") == []
    assert graph.get_triples_by_subject(f"{BASE}RLegacyParent") == []
    assert graph.get_triples_by_predicate("links Legacy") == []
    assert graph.get_triples_by_object(f"{BASE}RLegacyChild") == []
    assert graph._kaos_indices._labels == {}
    assert graph._kaos_indices._definitions is None
