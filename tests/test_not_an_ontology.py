"""A web page served in place of the ontology must not become an empty graph."""

import httpx
import pytest

import folio.graph
from folio import FOLIO
from folio.models import NSMAP

BASE = "https://folio.openlegalstandard.org/"
URL = "https://example.org/ontology.owl"
PAGE = "<html><head><title>Sign in</title></head><body>Please wait.</body></html>"
NAMESPACES = " ".join(f'xmlns:{k}="{v}"' for k, v in NSMAP.items() if k)
CONCEPT = (
    f'<owl:Class rdf:about="{BASE}lease"><rdfs:label>Lease</rdfs:label></owl:Class>'
)
ONTOLOGY = f"<rdf:RDF {NAMESPACES}>{CONCEPT}</rdf:RDF>"


@pytest.fixture
def serve(monkeypatch, tmp_path):
    """Answer each download with the next body; the last one repeats."""
    monkeypatch.setattr(folio.graph, "alea_llm_client", None)
    for name in ("load_cache", "save_cache"):
        method = getattr(FOLIO, name)

        def cached(*args, _method=method, **kwargs):
            return _method(*args, cache_path=tmp_path, **kwargs)

        monkeypatch.setattr(FOLIO, name, staticmethod(cached))

    def start(*bodies):
        queue = list(bodies)

        def respond(client, url):
            body = queue.pop(0) if len(queue) > 1 else queue[0]
            return httpx.Response(200, text=body, request=httpx.Request("GET", url))

        monkeypatch.setattr(folio.graph, "_get_ontology", respond)

    return start


def load(use_cache=True):
    return FOLIO(source_type="http", http_url=URL, use_cache=use_cache)


@pytest.mark.parametrize("use_cache", [True, False])
def test_a_web_page_is_an_error(serve, use_cache):
    serve(PAGE)

    with pytest.raises(ValueError, match="root element is <html>"):
        load(use_cache)


def test_a_page_served_once_does_not_stay_in_the_cache(serve):
    serve(PAGE, ONTOLOGY)
    assert [c.label for c in load().classes] == ["Lease"]

    serve(PAGE)
    assert [c.label for c in load().classes] == ["Lease"]


def test_refresh_keeps_the_live_graph(serve):
    serve(ONTOLOGY)
    graph = load()

    serve(PAGE)
    with pytest.raises(ValueError):
        graph.refresh()

    assert [c.label for c in graph.classes] == ["Lease"]
    assert [c.label for c in load().classes] == ["Lease"]


@pytest.mark.parametrize(
    "document, count",
    [
        (f"<rdf:RDF {NAMESPACES}/>", 0),
        (f"<bundle {NAMESPACES}>{CONCEPT}</bundle>", 1),
    ],
)
def test_other_roots_that_parsed_before_still_parse(local_graph, document, count):
    graph = local_graph()

    graph.parse_owl(document)

    assert len(graph) == count
