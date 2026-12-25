"""Equal definition scores are ordered by similarity, not by graph position."""

import pytest

import folio.graph
from folio import FOLIO, kaos_search

BASE = "https://folio.openlegalstandard.org/"

pytestmark = pytest.mark.skipif(
    folio.graph.rapidfuzz is None, reason="rapidfuzz is not installed"
)

DEFINITIONS = {
    **{f"filler-{n}": f"Manufacturing of item {n}." for n in range(20)},
    "partial": "A record of marriage kept by a county.",
    "divorce": "The legal dissolution of a marriage by a court.",
}


@pytest.fixture
def graph(local_graph, monkeypatch):
    monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, "rapidfuzz")
    return local_graph(
        "".join(
            f'<owl:Class rdf:about="{BASE}{name}"><rdfs:label>{name}</rdfs:label>'
            f"<skos:definition>{text}</skos:definition></owl:Class>"
            for name, text in DEFINITIONS.items()
        )
    )


@pytest.mark.parametrize("limit", [1, 2, 10, 50])
def test_closest_definition_leads_its_score_group(graph, limit):
    results = graph.search_by_definition("dissolution of a marriage", limit=limit)

    # Every definition shares "of" with the query, so all of them score 100.
    assert {score for _, score in results} == {100.0}
    assert len(results) == min(limit, len(DEFINITIONS))
    assert [c.label for c, _ in results][:2] == ["divorce", "partial"][:limit]


def test_scores_still_rank_first(graph):
    results = graph.search_by_definition("dissolution of a marriage xyz", limit=50)

    scores = [score for _, score in results]
    assert scores == sorted(scores, reverse=True)


def test_label_search_scores_and_order_are_unchanged():
    labels = ("Road Work", "Road", "Roads", "Road Tax", "Rail")

    assert FOLIO._basic_search("road", labels, limit=5) == sorted(
        folio.graph.rapidfuzz.process.extract(
            "road",
            labels,
            scorer=folio.graph.rapidfuzz.fuzz.WRatio,
            processor=folio.graph.rapidfuzz.utils.default_process,
            limit=5,
        ),
        key=lambda hit: (-hit[1], len(hit[0])),
    )
