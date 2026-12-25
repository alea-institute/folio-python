"""A disk-cache hit is read-only; only a download writes the cache."""

import pytest

from folio import FOLIO


@pytest.fixture
def cache_calls(monkeypatch):
    """Replace the disk cache and the download with in-memory recorders."""
    state = {"cached": None, "saved": [], "downloads": 0}

    def download(**kwargs):
        state["downloads"] += 1
        return "<downloaded/>"

    monkeypatch.setattr(
        FOLIO, "load_cache", staticmethod(lambda **kwargs: state["cached"])
    )
    monkeypatch.setattr(
        FOLIO,
        "save_cache",
        staticmethod(lambda buffer, **kwargs: state["saved"].append(buffer)),
    )
    monkeypatch.setattr(FOLIO, "load_owl_github", staticmethod(download))
    monkeypatch.setattr(FOLIO, "load_owl_http", staticmethod(download))
    return state


SOURCES = pytest.mark.parametrize(
    "source",
    [
        {"source_type": "github"},
        {"source_type": "http", "http_url": "https://example.org/ontology.owl"},
    ],
    ids=["github", "http"],
)


@SOURCES
def test_cache_hit_does_not_write(cache_calls, source):
    cache_calls["cached"] = "<cached/>"

    assert FOLIO.load_owl(**source) == "<cached/>"
    assert cache_calls["saved"] == []
    assert cache_calls["downloads"] == 0


@SOURCES
@pytest.mark.parametrize("cached", [None, ""], ids=["absent", "empty"])
def test_cache_miss_saves_the_download(cache_calls, source, cached):
    cache_calls["cached"] = cached

    assert FOLIO.load_owl(**source) == "<downloaded/>"
    assert cache_calls["saved"] == ["<downloaded/>"]
    assert cache_calls["downloads"] == 1


@SOURCES
def test_uncached_load_neither_reads_nor_writes(cache_calls, source):
    cache_calls["cached"] = "<cached/>"

    assert FOLIO.load_owl(**source, use_cache=False) == "<downloaded/>"
    assert cache_calls["saved"] == []
