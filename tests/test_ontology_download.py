"""Exercise ontology downloads without sending network requests."""

from functools import partial

import httpx
import pytest

from folio import FOLIO
from folio import graph


HTTP_URL = "https://example.org/ontology.owl"
ONTOLOGY = "<owl:Ontology/>"


@pytest.fixture
def mock_download(monkeypatch):
    client = httpx.Client
    delays = []
    monkeypatch.setattr(graph.time, "sleep", delays.append)

    def install(handler):
        transport = httpx.MockTransport(handler)
        monkeypatch.setattr(httpx, "Client", partial(client, transport=transport))
        return delays

    return install


@pytest.fixture(params=["github", "http"])
def download(request):
    if request.param == "github":
        return partial(FOLIO.load_owl_github, "owner", "repo", "ref"), "owner/repo/ref"
    return partial(FOLIO.load_owl_http, HTTP_URL), HTTP_URL


def test_download_recovers_from_transient_errors(download, mock_download):
    load, _ = download
    errors = iter(
        [httpx.ConnectTimeout("connect timed out"), httpx.ReadError("lost connection")]
    )

    def handler(request):
        assert request.method == "GET"
        error = next(errors, None)
        if error is not None:
            raise error
        return httpx.Response(200, text=ONTOLOGY)

    delays = mock_download(handler)

    assert load() == ONTOLOGY
    assert delays == [0.25, 0.5]


def test_download_propagates_final_transport_error(download, mock_download):
    load, _ = download
    errors = [httpx.RemoteProtocolError(f"peer disconnected {n}") for n in range(3)]
    failures = iter(errors)

    def handler(request):
        raise next(failures)

    delays = mock_download(handler)

    with pytest.raises(httpx.RemoteProtocolError) as caught:
        load()

    assert caught.value is errors[-1]
    assert delays == [0.25, 0.5]


def test_download_does_not_retry_http_status_errors(download, mock_download):
    load, source = download
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(404)

    delays = mock_download(handler)

    with pytest.raises(RuntimeError) as caught:
        load()

    assert str(caught.value) == f"Error loading ontology from {source}"
    assert isinstance(caught.value.__cause__, httpx.HTTPStatusError)
    assert len(requests) == 1
    assert delays == []


def test_http_download_follows_redirects(mock_download):
    urls = []
    redirect_url = f"{HTTP_URL}.redirected"

    def handler(request):
        urls.append(str(request.url))
        if str(request.url) == HTTP_URL:
            return httpx.Response(302, headers={"Location": redirect_url})
        return httpx.Response(200, text=ONTOLOGY)

    delays = mock_download(handler)

    assert FOLIO.load_owl_http(HTTP_URL) == ONTOLOGY
    assert urls == [HTTP_URL, redirect_url]
    assert delays == []
