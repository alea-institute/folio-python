"""dc:source and rdfs:isDefinedBy keep both references and text."""

import pytest

from folio import OWLClass

IRI = "https://folio.openlegalstandard.org/Rexample"
LINK = "https://example.org/standard#5_05"
TEXT = "From LEDES (an exchange standard). https://ledes.org/"
REFERENCE = '<{0} rdf:resource="' + LINK + '"/>'
LITERAL = "<{0}>" + TEXT + "</{0}>"
FIELDS = pytest.mark.parametrize(
    ("tag", "field"),
    [("dc:source", "source"), ("rdfs:isDefinedBy", "is_defined_by")],
)


def parse(graph_factory, contents):
    graph = graph_factory(
        f'<owl:Class rdf:about="{IRI}"><rdfs:label>Fee</rdfs:label>{contents}'
        "</owl:Class>"
    )
    [parsed] = graph.classes
    return graph, parsed


@FIELDS
@pytest.mark.parametrize(
    ("form", "value"), [(REFERENCE, LINK), (LITERAL, TEXT)], ids=["reference", "text"]
)
def test_both_forms_are_parsed_and_survive_reload(local_graph, tag, field, form, value):
    graph, parsed = parse(local_graph, form.format(tag))

    assert getattr(parsed, field) == value
    assert graph.get_triples_by_predicate(tag) == [(IRI, tag, value)]
    assert OWLClass.from_json(parsed.to_json()) == parsed

    # The exported element keeps the form that was declared.
    [declared] = graph.tree[0].findall(tag, graph.tree.nsmap)
    [exported] = parsed.to_owl_element().findall(tag, graph.tree.nsmap)
    assert dict(exported.attrib) == dict(declared.attrib)
    assert exported.text == declared.text

    [restored] = local_graph(parsed.to_owl_xml()).classes
    assert restored == parsed


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    ("tag", "field", "value"),
    [("dc:source", "source", TEXT), ("rdfs:isDefinedBy", "is_defined_by", LINK)],
)
def test_previously_parsed_form_wins_when_both_are_present(
    local_graph, tag, field, value, reverse
):
    forms = [REFERENCE.format(tag), LITERAL.format(tag)]
    if reverse:
        forms.reverse()
    graph, parsed = parse(local_graph, "".join(forms))

    assert getattr(parsed, field) == value
    assert len(graph.get_triples_by_predicate(tag)) == 2


@FIELDS
def test_blank_elements_are_ignored(local_graph, tag, field):
    graph, parsed = parse(local_graph, f"<{tag}/><{tag}>\n  </{tag}>")

    assert (getattr(parsed, field) or "").strip() == ""
    if field == "is_defined_by":
        assert graph.get_triples_by_predicate(tag) == []


def test_jsonld_distinguishes_references_from_text():
    links = OWLClass(iri=IRI, is_defined_by=LINK, source=LINK).to_jsonld()
    texts = OWLClass(iri=IRI, is_defined_by=TEXT, source=TEXT).to_jsonld()

    # isDefinedBy is typed "@id" in the context, so its text needs a value object.
    assert links["rdfs:isDefinedBy"] == LINK
    assert texts["rdfs:isDefinedBy"] == {"@value": TEXT}
    assert links["dc:source"] == {"@id": LINK}
    assert texts["dc:source"] == TEXT
