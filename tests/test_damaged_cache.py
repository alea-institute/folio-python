"""A damaged cache entry is replaced by a fresh download instead of failing forever."""

import lxml.etree
import pytest

import folio.graph
from folio import FOLIO

HTTP_URL = "https://example.org/ontology.owl"
ONTOLOGY = """<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
    xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
    xmlns:owl="http://www.w3.org/2002/07/owl#">
<owl:Class rdf:about="https://example.org/road"><rdfs:label>Café</rdfs:label></owl:Class>
</rdf:RDF>"""
ENCODED = ONTOLOGY.encode("utf-8")
DAMAGED = {
    "truncated": ENCODED[:200],
    "inside-a-character": ENCODED[: ENCODED.index("é".encode()) + 1],
    "zero-filled": b"\0" * 64,
    "login-page": b"<!doctype html><p>Sign in",
    "blank": b"\n",
}


@pytest.fixture
def cached_source(tmp_path, monkeypatch):
    """Serve a URL from a mutable response, with the disk cache in tmp_path."""
    monkeypatch.setattr(folio.graph, "alea_llm_client", None)
    load, save = FOLIO.load_cache, FOLIO.save_cache
    monkeypatch.setattr(
        FOLIO, "load_cache", staticmethod(lambda **k: load(cache_path=tmp_path, **k))
    )
    monkeypatch.setattr(
        FOLIO, "save_cache", staticmethod(lambda **k: save(cache_path=tmp_path, **k))
    )
    state = {"response": ONTOLOGY, "downloads": 0}

    def download(http_url=None):
        state["downloads"] += 1
        if isinstance(state["response"], Exception):
            raise state["response"]
        return state["response"]

    monkeypatch.setattr(FOLIO, "load_owl_http", staticmethod(download))
    FOLIO.save_cache(buffer=ONTOLOGY, source_type="http", http_url=HTTP_URL)
    [state["entry"]] = tmp_path.rglob("*.owl")
    return state


def open_graph(**options):
    return FOLIO("http", HTTP_URL, **options)


@pytest.mark.parametrize("damage", DAMAGED.values(), ids=DAMAGED.keys())
def test_damaged_entry_is_downloaded_again_and_repaired(cached_source, damage):
    cached_source["entry"].write_bytes(damage)

    assert [c.label for c in open_graph().classes] == ["Café"]
    assert cached_source["downloads"] == 1
    assert cached_source["entry"].read_bytes() == ENCODED

    open_graph()
    assert cached_source["downloads"] == 1  # The repaired entry is a normal hit.


def test_damaged_entry_survives_a_failed_download(cached_source):
    cached_source["entry"].write_bytes(DAMAGED["truncated"])
    cached_source["response"] = RuntimeError("offline")

    with pytest.raises(RuntimeError, match="offline"):
        open_graph()

    assert cached_source["entry"].read_bytes() == DAMAGED["truncated"]


def test_bad_replacement_is_reported_and_not_cached(cached_source):
    cached_source["entry"].write_bytes(DAMAGED["truncated"])
    cached_source["response"] = "<still broken"

    with pytest.raises(lxml.etree.XMLSyntaxError):
        open_graph()

    assert cached_source["downloads"] == 1
    assert cached_source["entry"].read_bytes() == DAMAGED["truncated"]


def test_uncached_download_is_not_repeated(cached_source):
    cached_source["response"] = "<broken"

    with pytest.raises(lxml.etree.XMLSyntaxError):
        open_graph(use_cache=False)

    assert cached_source["downloads"] == 1


def test_healthy_entry_is_not_downloaded(cached_source):
    assert len(open_graph()) == 1
    assert cached_source["downloads"] == 0
