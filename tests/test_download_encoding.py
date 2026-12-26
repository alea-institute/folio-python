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
        ("UTF-32", "utf-8"),
        ("US-ASCII", "utf-8"),
        ("IBM500", "utf-8"),
        ("rot13", "utf-8"),
    ],
)
def test_the_document_names_its_encoding(load, source_type, declared, codec):
    graph = load(source_type, document(declared).encode(codec), "application/rdf+xml")

    assert graph[IRI].label == LABEL


def test_the_server_overrides_the_document(load):
    content = document("ISO-8859-1").encode("utf-8")

    graph = load("http", content, "application/rdf+xml; charset=utf-8")

    assert graph[IRI].label == LABEL


@pytest.mark.parametrize("charset", ["utf-8", "iso-8859-1", "utf-16be"])
@pytest.mark.parametrize(
    ("declared", "codec"), [("UTF-16", "utf-16"), ("UTF-8", "utf-8-sig")]
)
def test_a_byte_order_mark_overrides_the_server(load, charset, declared, codec):
    content = document(declared).encode(codec)

    graph = load("http", content, f"application/rdf+xml; charset={charset}")

    assert graph[IRI].label == LABEL


@pytest.mark.parametrize("charset", [None, "utf-8", "utf-32", "utf-32le", "utf-32be"])
@pytest.mark.parametrize("order", ["le", "be"])
def test_a_utf_32_mark_is_not_read_as_utf_16(load, charset, order):
    content = ("\N{BYTE ORDER MARK}" + document("UTF-32")).encode(f"utf-32-{order}")
    parameter = f"; charset={charset}" if charset else ""

    graph = load("http", content, f"application/rdf+xml{parameter}")

    assert graph[IRI].label == LABEL


@pytest.mark.parametrize("source_type", ["http", "github"])
@pytest.mark.parametrize("charset", ["utf-8", "us-ascii", "no-such-charset"])
def test_a_charset_that_cannot_decode_the_file_is_passed_over(
    load, source_type, charset
):
    content = document("ISO-8859-1").encode("latin-1")

    graph = load(source_type, content, f"text/plain; charset={charset}")

    assert graph[IRI].label == LABEL


@pytest.mark.parametrize("declared", ["UTF-8", "windows-1252"])
def test_a_damaged_byte_does_not_stop_the_load(load, declared):
    # 0x81 is invalid in both encodings
    content = document(declared).encode("cp1252" if declared != "UTF-8" else "utf-8")
    content = content.replace(b"</rdfs:label>", b"\x81</rdfs:label>")

    graph = load("http", content, "application/rdf+xml")

    assert graph[IRI].label == LABEL + "\N{REPLACEMENT CHARACTER}"


def test_the_cache_keeps_the_text(load, tmp_path):
    content = document("ISO-8859-1").encode("latin-1")
    source = {"source_type": "http", "http_url": "https://example.org/o"}
    load("http", content, "application/rdf+xml")

    FOLIO.save_cache(FOLIO.load_owl_http(source["http_url"]), tmp_path, **source)

    assert LABEL in FOLIO.load_cache(tmp_path, **source)
