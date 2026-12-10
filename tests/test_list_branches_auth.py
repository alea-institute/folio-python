"""Test GitHub branch listing without network requests."""

import httpx
import pytest

from folio import FOLIO
from folio import graph


BRANCHES_URL = "https://github.example/api/v3/repos/example/ontology/branches"
NEXT_LINK = (
    "<https://github.example/api/v3/repositories/123/branches?per_page=30&page=2>; "
    'rel="next"'
)


@pytest.mark.parametrize(
    ("github_token", "gh_token", "expected_authorization"),
    [
        pytest.param("github-token", None, "Bearer github-token", id="github-token"),
        pytest.param(None, "gh-token", "Bearer gh-token", id="gh-token"),
        pytest.param(None, None, None, id="no-token"),
        pytest.param(
            "github-token", "gh-token", "Bearer github-token", id="precedence"
        ),
        pytest.param("", "gh-token", "Bearer gh-token", id="empty-github-token"),
    ],
)
def test_list_branches_auth(
    monkeypatch, github_token, gh_token, expected_authorization
):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    if github_token is not None:
        monkeypatch.setenv("GITHUB_TOKEN", github_token)
    if gh_token is not None:
        monkeypatch.setenv("GH_TOKEN", gh_token)

    def send(client, request, **kwargs):
        assert request.headers["Accept"] == "application/vnd.github.v3+json"
        assert request.headers.get("Authorization") == expected_authorization
        return httpx.Response(200, json=[{"name": "main"}], request=request)

    monkeypatch.setattr(httpx.Client, "send", send)

    assert FOLIO.list_branches() == ["main"]


@pytest.fixture
def fake_branch_pages(monkeypatch):
    monkeypatch.setattr(
        graph, "DEFAULT_GITHUB_API_URL", "https://github.example/api/v3"
    )
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")

    def install(*responses):
        pages = iter(responses)
        urls = []

        def send(client, request, **kwargs):
            assert request.headers["Accept"] == "application/vnd.github.v3+json"
            assert request.headers["Authorization"] == "Bearer test-token"
            urls.append(str(request.url))
            response = next(pages)
            response.request = request
            return response

        monkeypatch.setattr(httpx.Client, "send", send)
        return urls

    return install


def test_list_branches_follows_next_link(fake_branch_pages):
    urls = fake_branch_pages(
        httpx.Response(
            200, headers={"Link": NEXT_LINK}, json=[{"name": "zeta"}, {"name": "main"}]
        ),
        httpx.Response(
            200,
            headers={"Link": f'<{BRANCHES_URL}>; rel="prev"'},
            json=[{"name": "alpha"}],
        ),
    )

    assert FOLIO.list_branches("example", "ontology") == ["zeta", "main", "alpha"]
    assert urls == [BRANCHES_URL, f"{BRANCHES_URL}?per_page=30&page=2"]


def test_list_branches_empty_first_page(fake_branch_pages):
    urls = fake_branch_pages(httpx.Response(200, json=[]))

    assert FOLIO.list_branches("example", "ontology") == []
    assert urls == [BRANCHES_URL]


def test_list_branches_wraps_later_http_error(fake_branch_pages):
    urls = fake_branch_pages(
        httpx.Response(200, headers={"Link": NEXT_LINK}, json=[{"name": "main"}]),
        httpx.Response(503, json={"message": "Service Unavailable"}),
    )

    with pytest.raises(
        RuntimeError, match="^Error listing branches for example/ontology$"
    ) as exc:
        FOLIO.list_branches("example", "ontology")

    cause = exc.value.__cause__
    assert isinstance(cause, httpx.HTTPStatusError)
    assert cause.response.status_code == 503
    assert urls == [BRANCHES_URL, f"{BRANCHES_URL}?per_page=30&page=2"]
