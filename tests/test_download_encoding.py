"""Downloads are read in the encoding that the server or the XML itself names."""

import httpx
import pytest

import folio.graph
from folio import FOLIO

IRI = "https://example.org/company"
LABEL = "Société"


def document(encoding):
    declaration = f'<?xml version="1.0" encoding="{encoding}"?>\n' if encoding else ""
    return f"""{declaration}<rdf:RDF
      xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
      xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
      xmlns:owl="http://www.w3.org/2002/07/owl#">
      <owl:Class rdf:about="{IRI}"><rdfs:label>{LABEL}</rdfs:label></owl:Class>
    </rdf:RDF>"""


@pytest.fixture
def load(monkeypatch):
    monkeypatch.setattr(folio.graph, "alea_llm_client", None)
    client = httpx.Client

    def load_from(source_type, content, content_type):
        def respond(request):
            return httpx.Response(
                200, headers={"Content-Type": content_type}, content=content
            )

        monkeypatch.setattr(
            httpx,
            "Client",
            lambda **options: client(transport=httpx.MockTransport(respond), **options),
        )
        return FOLIO(source_type, http_url="https://example.org/o", use_cache=False)

    return load_from


@pytest.mark.parametrize("source_type", ["http", "github"])
@pytest.mark.parametrize(
    ("declared", "codec"),
    [
        ("ISO-8859-1", "latin-1"),
        ("windows-1252", "cp1252"),
        ("UTF-16", "utf-16"),
        ("UTF-8", "utf-8"),
        ("UTF-8", "utf-8-sig"),
        (None, "utf-8"),
        ("no-such-encoding", "utf-8"),
        ("UTF-16", "utf-8"),
    ],
)
def test_the_document_names_its_encoding(load, source_type, declared, codec):
    graph = load(source_type, document(declared).encode(codec), "application/rdf+xml")

    assert graph[IRI].label == LABEL


def test_the_server_overrides_the_document(load):
    content = document("ISO-8859-1").encode("utf-8")

    graph = load("http", content, "application/rdf+xml; charset=utf-8")

    assert graph[IRI].label == LABEL
