"""JSON-LD exports each label once, in the role the ontology declares."""

import pytest

from folio import OWLClass
from folio.models import NSMAP

IRI = "https://folio.openlegalstandard.org/Rexample"
ALT_LABEL = f"{{{NSMAP['skos']}}}altLabel"
LANG = f"{{{NSMAP['xml']}}}lang"


def exported_labels(owl_class):
    return [
        (label["@value"], label["@language"])
        if isinstance(label, dict)
        else (label, None)
        for label in owl_class.to_jsonld().get("skos:altLabel", [])
    ]


@pytest.mark.parametrize(
    "labels",
    [
        '<skos:altLabel xml:lang="fr-fr">Rue</skos:altLabel>',
        "<skos:hiddenLabel>ROAD</skos:hiddenLabel>",
        "<skos:altLabel>Street</skos:altLabel>"
        '<skos:altLabel xml:lang="es-es">Calle</skos:altLabel>'
        '<skos:altLabel xml:lang="es-mx">Calle</skos:altLabel>'
        "<skos:altLabel>Avenue</skos:altLabel>"
        "<skos:hiddenLabel>ROAD</skos:hiddenLabel>",
        "<skos:altLabel>ROAD</skos:altLabel><skos:hiddenLabel>ROAD</skos:hiddenLabel>",
    ],
    ids=["translation", "hidden", "mixed", "hidden-and-alias"],
)
def test_parsed_labels_keep_their_role(local_graph, labels):
    graph = local_graph(
        f'<owl:Class rdf:about="{IRI}"><rdfs:label>Road</rdfs:label>{labels}'
        "</owl:Class>"
    )
    [parsed] = graph.classes
    declared = [(n.text, n.get(LANG)) for n in graph.tree[0].findall(ALT_LABEL)]

    assert exported_labels(parsed) == declared


def test_hidden_label_alone_exports_no_alternative_label():
    exported = OWLClass(
        iri=IRI, label="Road", alternative_labels=["ROAD"], hidden_label="ROAD"
    ).to_jsonld()

    assert "skos:altLabel" not in exported
    assert exported["skos:hiddenLabel"] == "ROAD"
