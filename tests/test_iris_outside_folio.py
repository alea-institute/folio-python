"""An ontology's own IRIs find its classes, whatever form they take."""

import pytest

KINDS = pytest.mark.parametrize(
    "base",
    ["urn:example:", "https://soli.openlegalstandard.org/", "https://example.org/a#"],
)


def load(local_graph, base):
    return local_graph(
        f"""
        <owl:Class rdf:about="{base}asset"><rdfs:label>Asset</rdfs:label></owl:Class>
        <owl:Class rdf:about="{base}lease"><rdfs:label>Lease</rdfs:label>
          <rdfs:subClassOf rdf:resource="{base}asset"/></owl:Class>
        <owl:ObjectProperty rdf:about="{base}covers"><rdfs:label>covers</rdfs:label>
          <rdfs:domain rdf:resource="{base}lease"/>
          <rdfs:range rdf:resource="{base}asset"/></owl:ObjectProperty>
        """
    )


@KINDS
def test_lookups(local_graph, base):
    graph = load(local_graph, base)
    asset, lease = graph.classes

    assert graph[base + "asset"] is asset
    assert base + "lease" in graph
    assert base + "missing" not in graph
    assert graph.get_property(base + "covers") is graph.object_properties[0]


@KINDS
def test_hierarchy(local_graph, base):
    graph = load(local_graph, base)
    asset, lease = graph.classes

    assert asset.parent_class_of == [lease.iri]
    assert graph.get_children(asset.iri) == [lease]
    assert graph.get_parents(lease.iri) == [lease, asset]
    assert graph.query(parent_iri=asset.iri) == [lease]


@KINDS
def test_properties_between_classes(local_graph, base):
    graph = load(local_graph, base)
    asset, lease = graph.classes
    [covers] = graph.object_properties

    assert graph.query_properties(domain_iri=lease.iri) == [covers]
    assert graph.query_properties(range_iri=asset.iri) == [covers]
    assert graph.find_connections(lease.iri, covers.iri, asset.iri) == [
        (lease, covers, asset)
    ]


@KINDS
def test_properties_of_undeclared_classes(local_graph, base):
    graph = local_graph(
        f"""
        <owl:ObjectProperty rdf:about="{base}covers"><rdfs:label>covers</rdfs:label>
          <rdfs:domain rdf:resource="{base}lease"/>
          <rdfs:range rdf:resource="{base}asset"/></owl:ObjectProperty>
        """
    )
    [covers] = graph.object_properties

    assert graph.query_properties(domain_iri=base + "lease") == [covers]
    assert graph.query_properties(range_iri=base + "asset") == [covers]
    assert graph.query_properties(domain_iri=base + "asset") == []


def test_an_own_iri_and_its_folio_form_are_two_classes(local_graph):
    old, new = (
        f"https://{name}.openlegalstandard.org/lease" for name in ("soli", "folio")
    )
    graph = local_graph(
        f"""
        <owl:Class rdf:about="{old}"><rdfs:label>Old</rdfs:label></owl:Class>
        <owl:Class rdf:about="{new}"><rdfs:label>New</rdfs:label></owl:Class>
        """
    )

    assert [graph[iri].label for iri in (old, new, "lease")] == ["Old", "New", "New"]


def test_short_and_old_forms_still_reach_folio_classes(local_graph):
    graph = load(local_graph, "https://folio.openlegalstandard.org/")
    lease = graph.classes[1]

    for iri in ("lease", "folio:lease", "https://soli.openlegalstandard.org/lease"):
        assert graph[iri] is lease
        assert iri in graph
