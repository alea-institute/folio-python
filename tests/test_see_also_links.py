"""rdfs:seeAlso exports links as links and prose as text."""

import pytest

from folio.models import NSMAP

SEE_ALSO = f"{{{NSMAP['rdfs']}}}seeAlso"
RESOURCE = f"{{{NSMAP['rdf']}}}resource"


def export(local_graph, element):
    graph = local_graph(
        '<owl:Class rdf:about="https://folio.openlegalstandard.org/Rexample">'
        f"<rdfs:label>Fee</rdfs:label>{element}</owl:Class>"
    )
    [parsed] = graph.classes
    [exported] = parsed.to_owl_element().findall(SEE_ALSO)
    [restored] = local_graph(parsed.to_owl_xml()).classes
    assert restored == parsed
    return exported, parsed.to_jsonld()["rdfs:seeAlso"]


@pytest.mark.parametrize(
    "link",
    ["https://example.org/fee", "urn:isbn:9780314199492", "mailto:info@example.org"],
)
def test_links(local_graph, link):
    exported, jsonld = export(local_graph, f'<rdfs:seeAlso rdf:resource="{link}"/>')

    assert exported.get(RESOURCE) == link
    assert exported.text is None
    assert jsonld == [{"@id": link}]


@pytest.mark.parametrize(
    "text", ["http headers and cookies", "https is a protocol", "Billing Rate"]
)
def test_prose(local_graph, text):
    exported, jsonld = export(local_graph, f"<rdfs:seeAlso>{text}</rdfs:seeAlso>")

    assert exported.get(RESOURCE) is None
    assert exported.text == text
    assert jsonld == [text]
