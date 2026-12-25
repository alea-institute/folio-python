"""RDF/XML exports must parse back into the class that produced them."""

import lxml.etree
import pytest

from folio import OWLClass
from folio.models import NSMAP

IRI = "https://folio.openlegalstandard.org/Rexample"
ALT_LABEL = f"{{{NSMAP['skos']}}}altLabel"
LANG = f"{{{NSMAP['xml']}}}lang"


def reload(graph_factory, owl_class):
    [restored] = graph_factory(owl_class.to_owl_xml()).classes
    return restored


def alternative_labels(owl_class):
    return [
        (node.text, node.get(LANG))
        for node in owl_class.to_owl_element().findall(ALT_LABEL)
    ]


def test_every_field_survives_export_and_reload(local_graph):
    original = OWLClass(
        iri=IRI,
        label="Road & street",
        sub_class_of=["https://folio.openlegalstandard.org/Rparent"],
        is_defined_by="https://example.org/ontology",
        see_also=["https://example.org/related", "Related text"],
        comment="A comment.",
        deprecated=True,
        preferred_label="Road",
        alternative_labels=["Street", "Rue", "Straße", "ROAD"],
        translations={"fr-fr": "Rue", "de-de": "Straße"},
        hidden_label="ROAD",
        definition="A route for travel <on land>.",
        examples=["Main Street"],
        notes=["A note"],
        history_note="Historical <note>",
        editorial_note="Editorial & note",
        in_scheme="https://example.org/scheme",
        identifier="road-1",
        description="A description",
        source="A source",
        country="US",
    )

    restored = reload(local_graph, original)

    assert restored == original
    assert restored.to_owl_xml() == original.to_owl_xml()


@pytest.mark.parametrize(
    "labels",
    [
        # A translation, a hidden label, and both beside an untagged alias.
        '<skos:altLabel xml:lang="fr-fr">Rue</skos:altLabel>',
        "<skos:hiddenLabel>ROAD</skos:hiddenLabel>",
        "<skos:altLabel>Street</skos:altLabel>"
        '<skos:altLabel xml:lang="es-es">Calle</skos:altLabel>'
        '<skos:altLabel xml:lang="es-mx">Calle</skos:altLabel>'
        "<skos:altLabel>Avenue</skos:altLabel>"
        "<skos:hiddenLabel>ROAD</skos:hiddenLabel>",
        # The hidden label is also a genuine alias.
        "<skos:altLabel>ROAD</skos:altLabel><skos:hiddenLabel>ROAD</skos:hiddenLabel>",
    ],
    ids=["translation", "hidden", "mixed", "hidden-and-alias"],
)
def test_parsed_labels_are_exported_once_with_their_own_role(local_graph, labels):
    source = (
        f'<owl:Class rdf:about="{IRI}"><rdfs:label>Road</rdfs:label>{labels}'
        "</owl:Class>"
    )
    graph = local_graph(source)
    [parsed] = graph.classes
    declared = [(n.text, n.get(LANG)) for n in graph.tree[0].findall(ALT_LABEL)]

    assert alternative_labels(parsed) == declared
    for _ in range(3):  # Repeated exports used to accumulate aliases.
        restored = reload(local_graph, parsed)
        assert restored == parsed
        parsed = restored


def test_absent_label_is_not_exported_as_an_empty_literal():
    root = OWLClass(iri=IRI).to_owl_element()

    assert isinstance(root, lxml.etree._Element)
    assert len(root) == 0
