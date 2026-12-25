"""Equal scores must come back in the same order, and the same page, every time."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from folio import FOLIO, kaos_search

BASE = "https://folio.openlegalstandard.org/"

pytestmark = pytest.mark.skipif(
    not kaos_search.KAOS_AVAILABLE, reason="kaos-nlp-core is not installed"
)


@pytest.fixture
def tied_graph(local_graph, monkeypatch):
    """Two hundred classes whose labels and definitions fit a query equally well."""
    monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, "auto")
    return local_graph(
        "".join(
            f'<owl:Class rdf:about="{BASE}{number}">'
            f"<rdfs:label>lease {number}</rdfs:label>"
            f"<skos:definition>rent {number}</skos:definition></owl:Class>"
            for number in range(100, 300)
        )
    )


@pytest.mark.parametrize("limit", [1, 7, 10, 60, 200])
@pytest.mark.parametrize(
    "method, query", [("search_by_label", "lease"), ("search_by_definition", "rent")]
)
def test_ties_keep_graph_order(tied_graph, method, query, limit):
    results = getattr(tied_graph, method)(query, limit=limit)

    assert len({score for _, score in results}) == 1
    assert [c.iri for c, _ in results] == [
        f"{BASE}{number}" for number in range(100, 100 + limit)
    ]


def test_better_scores_still_lead_ties(local_graph, monkeypatch):
    monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, "auto")
    texts = ["rent paid each month"] * 80 + ["rent"] + ["rent paid each month"] * 80
    graph = local_graph(
        "".join(
            f'<owl:Class rdf:about="{BASE}{number}"><rdfs:label>c{number}</rdfs:label>'
            f"<skos:definition>{text}</skos:definition></owl:Class>"
            for number, text in enumerate(texts)
        )
    )

    results = graph.search_by_definition("rent", limit=4)

    assert [c.iri for c, _ in results] == [f"{BASE}{n}" for n in (80, 0, 1, 2)]


def test_expanded_search_repeats_its_order(tied_graph):
    class Provider:
        async def json_async(self, prompt, **kwargs):
            return SimpleNamespace(data=["rent", "leases"], metadata={})

    tied_graph.llm = Provider()
    runs = [
        [
            (hit.owl_class.iri, hit.score)
            for hit in asyncio.run(tied_graph.search_expanded("lease")).hits
        ]
        for _ in range(4)
    ]

    assert len(runs[0]) == 10
    assert all(run == runs[0] for run in runs)


def test_published_searches_repeat_their_order(monkeypatch):
    monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, "auto")
    graph = FOLIO(llm=None)
    path = Path(__file__).parents[1] / "benchmarks" / "search_eval" / "queries.json"
    spec = json.loads(path.read_text(encoding="utf-8"))

    def run():
        return [
            [(c.iri, score) for c, score in search(item["query"])]
            for search, queries in (
                (graph.search_by_label, spec["label_queries"]),
                (graph.search_by_definition, spec["definition_queries"]),
            )
            for item in queries
        ]

    assert run() == run()
