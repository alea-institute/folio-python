"""The JSON-LD context must stay valid once it is serialized."""

import json

from folio import NSMAP, OWLClass

IRI = "https://folio.openlegalstandard.org/Rexample"


def test_context_survives_json_serialization():
    exported = OWLClass(iri=IRI, label="Road").to_jsonld()

    # A None key became the term "null" and made sort_keys raise TypeError.
    assert json.loads(json.dumps(exported, sort_keys=True)) == exported


def test_context_declares_the_default_vocabulary_and_prefixes():
    context = OWLClass(iri=IRI, label="Road").to_jsonld()["@context"]

    assert context["@vocab"] == NSMAP[None]
    for prefix, namespace in NSMAP.items():
        if prefix is not None:
            assert context[prefix] == namespace


def test_is_defined_by_is_a_reference_not_a_literal():
    exported = OWLClass(
        iri=IRI, label="Road", is_defined_by="https://example.org/ontology"
    ).to_jsonld()

    # Type coercion keeps the exported value a plain string.
    assert exported["rdfs:isDefinedBy"] == "https://example.org/ontology"
    assert exported["@context"]["rdfs:isDefinedBy"] == {"@type": "@id"}
