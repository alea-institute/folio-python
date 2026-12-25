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


def test_a_label_that_is_only_hidden_is_not_an_alternative(local_graph):
    graph = local_graph(
        '<owl:Class rdf:about="https://folio.openlegalstandard.org/Rexample">'
        f"<rdfs:label>Company</rdfs:label>{HIDDEN}</owl:Class>"
    )

    assert "skos:altLabel" not in graph.classes[0].to_jsonld()
