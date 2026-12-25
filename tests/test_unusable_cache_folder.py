"""The disk cache is an optimization; losing it must not stop a load."""

from pathlib import Path

import pytest

from folio import FOLIO

HTTP_URL = "https://example.org/ontology.owl"


@pytest.fixture
def downloads(monkeypatch):
    calls = []

    def download(http_url=None):
        calls.append(http_url)
        return "<downloaded/>"

    monkeypatch.setattr(FOLIO, "load_owl_http", staticmethod(download))
    return calls


def use_cache_path(monkeypatch, cache_path):
    load, save = FOLIO.load_cache, FOLIO.save_cache
    monkeypatch.setattr(
        FOLIO, "load_cache", staticmethod(lambda **k: load(cache_path=cache_path, **k))
    )
    monkeypatch.setattr(
        FOLIO, "save_cache", staticmethod(lambda **k: save(cache_path=cache_path, **k))
    )


def test_folder_that_cannot_exist_falls_back_to_the_download(
    tmp_path, monkeypatch, downloads
):
    occupied = tmp_path / "occupied"
    occupied.write_text("not a folder")
    use_cache_path(monkeypatch, occupied)

    assert FOLIO.load_owl("http", HTTP_URL) == "<downloaded/>"
    assert downloads == [HTTP_URL]
    assert occupied.read_text() == "not a folder"


@pytest.mark.parametrize("method", ["mkdir", "replace"])
def test_read_only_folder_keeps_the_download(tmp_path, monkeypatch, downloads, method):
    use_cache_path(monkeypatch, tmp_path)

    def refuse(*args, **kwargs):
        raise PermissionError(30, "Read-only file system")

    monkeypatch.setattr(Path, method, refuse)

    assert FOLIO.load_owl("http", HTTP_URL) == "<downloaded/>"
    assert downloads == [HTTP_URL]


def test_direct_save_still_reports_the_failure(tmp_path):
    occupied = tmp_path / "occupied"
    occupied.write_text("not a folder")

    with pytest.raises(OSError):
        FOLIO.save_cache("<x/>", occupied, source_type="http", http_url=HTTP_URL)


def test_invalid_source_is_still_rejected(downloads):
    with pytest.raises(ValueError):
        FOLIO.load_owl("http", None)
    with pytest.raises(ValueError):
        FOLIO.load_owl("ftp", HTTP_URL)
    assert downloads == []
