"""Ontology text is already decoded, so its XML declaration cannot block parsing."""

import pytest

from folio import FOLIO
from folio.models import NSMAP

IRI = "https://folio.openlegalstandard.org/Rcafe"
NAMESPACES = " ".join(
    f'xmlns:{prefix}="{uri}"' for prefix, uri in NSMAP.items() if prefix is not None
)
DOCUMENT = (
    f'<rdf:RDF {NAMESPACES}><owl:Class rdf:about="{IRI}">'
    "<rdfs:label>Café 法律</rdfs:label></owl:Class></rdf:RDF>"
)


@pytest.mark.parametrize(
    "declaration",
    [
        "",
        '<?xml version="1.0"?>\n',
        '<?xml version="1.0" encoding="UTF-8"?>\n',
        "<?xml version='1.0' encoding='utf-8' standalone='yes'?>\n",
        # The download was decoded to str; the original bytes' encoding is moot.
        '<?xml version="1.0" encoding="ISO-8859-1"?>\n',
        '\ufeff<?xml version="1.0" encoding="UTF-8"?>\n',
    ],
)
def test_ontology_loads_and_refreshes_with_any_declaration(monkeypatch, declaration):
    monkeypatch.setattr("folio.graph.alea_llm_client", None)
    monkeypatch.setattr(
        FOLIO, "load_owl", staticmethod(lambda **kwargs: declaration + DOCUMENT)
    )

    graph = FOLIO(use_cache=False)
    assert [item.label for item in graph.classes] == ["Café 法律"]
    graph.refresh()
    assert [item.label for item in graph.classes] == ["Café 法律"]


def test_parse_owl_still_accepts_utf8_bytes(local_graph):
    graph = local_graph()
    document = '<?xml version="1.0" encoding="UTF-8"?>\n' + DOCUMENT

    graph.parse_owl(document.encode("utf-8"))

    assert [item.label for item in graph.classes] == ["Café 法律"]
