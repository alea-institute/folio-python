"""An alternative label that equals the hidden label survives in either order."""

import pytest

from folio.models import NSMAP

ALT = "<skos:altLabel>LLC</skos:altLabel>"
HIDDEN = "<skos:hiddenLabel>LLC</skos:hiddenLabel>"


@pytest.mark.parametrize("contents", [ALT + HIDDEN, HIDDEN + ALT, HIDDEN + ALT + ALT])
def test_both_roles_are_exported(local_graph, contents):
    graph = local_graph(
        '<owl:Class rdf:about="https://folio.openlegalstandard.org/Rexample">'
        f"<rdfs:label>Company</rdfs:label>{contents}</owl:Class>"
    )
    [parsed] = graph.classes

    element = parsed.to_owl_element()
    for name in ("altLabel", "hiddenLabel"):
        [exported] = element.findall(f"{{{NSMAP['skos']}}}{name}")
        assert exported.text == "LLC"
    jsonld = parsed.to_jsonld()
    assert jsonld["skos:altLabel"] == ["LLC"]
    assert jsonld["skos:hiddenLabel"] == "LLC"
    assert graph.get_by_alt_label("LLC") == [parsed]

    [restored] = local_graph(parsed.to_owl_xml()).classes
    assert restored == parsed


@pytest.mark.parametrize("contents", [HIDDEN + HIDDEN + ALT, ALT + HIDDEN + HIDDEN])
def test_a_repeated_hidden_label_adds_nothing(local_graph, contents):
    test_both_roles_are_exported(local_graph, contents)


@pytest.mark.parametrize("position", [0, 1, 2])
def test_an_earlier_hidden_label_is_not_exported_twice(local_graph, position):
    elements = [HIDDEN, "<skos:hiddenLabel>L.L.C.</skos:hiddenLabel>"]
    elements.insert(position, ALT)
    graph = local_graph(
        '<owl:Class rdf:about="https://folio.openlegalstandard.org/Rexample">'
        f"<rdfs:label>Company</rdfs:label>{''.join(elements)}</owl:Class>"
    )
    [parsed] = graph.classes

    assert parsed.to_jsonld()["skos:altLabel"] == ["LLC"]
    assert parsed.to_jsonld()["skos:hiddenLabel"] == "L.L.C."
    [restored] = local_graph(parsed.to_owl_xml()).classes
    assert restored == parsed


def test_a_label_that_is_only_hidden_is_not_an_alternative(local_graph):
    graph = local_graph(
        '<owl:Class rdf:about="https://folio.openlegalstandard.org/Rexample">'
        f"<rdfs:label>Company</rdfs:label>{HIDDEN}</owl:Class>"
    )

    assert "skos:altLabel" not in graph.classes[0].to_jsonld()
