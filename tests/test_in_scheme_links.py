"""skos:inScheme keeps both references and text."""

import pytest

from folio import OWLClass
from folio.models import NSMAP

IRI = "https://folio.openlegalstandard.org/Rexample"
LINK = "https://example.org/scheme"
REFERENCE = f'<skos:inScheme rdf:resource="{LINK}"/>'
LITERAL = "<skos:inScheme>California</skos:inScheme>"


def parse(local_graph, contents):
    graph = local_graph(
        f'<owl:Class rdf:about="{IRI}"><rdfs:label>Fee</rdfs:label>{contents}'
        "</owl:Class>"
    )
    [parsed] = graph.classes
    return graph, parsed


@pytest.mark.parametrize(
    ("element", "value", "jsonld"),
    [(REFERENCE, LINK, {"@id": LINK}), (LITERAL, "California", "California")],
    ids=["reference", "text"],
)
def test_both_forms_are_parsed_and_exported(local_graph, element, value, jsonld):
    graph, parsed = parse(local_graph, element)

    assert parsed.in_scheme == value
    assert graph.get_triples_by_predicate("skos:inScheme") == [
        (IRI, "skos:inScheme", value)
    ]
    assert parsed.to_jsonld()["skos:inScheme"] == jsonld
    assert OWLClass.from_json(parsed.to_json()) == parsed

    # The exported element keeps the form that was declared.
    [declared] = graph.tree[0].findall("skos:inScheme", graph.tree.nsmap)
    [exported] = parsed.to_owl_element().findall(f"{{{NSMAP['skos']}}}inScheme")
    assert dict(exported.attrib) == dict(declared.attrib)
    assert exported.text == declared.text

    [restored] = local_graph(parsed.to_owl_xml()).classes
    assert restored == parsed


@pytest.mark.parametrize("contents", [REFERENCE + LITERAL, LITERAL + REFERENCE])
def test_text_wins_when_both_are_present(local_graph, contents):
    graph, parsed = parse(local_graph, contents)

    assert parsed.in_scheme == "California"
    assert len(graph.get_triples_by_predicate("skos:inScheme")) == 2
