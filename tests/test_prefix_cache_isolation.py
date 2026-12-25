"""Prefix-search results must be independent of the instance's result cache."""

import sys
import threading

import pytest

import folio.graph
from folio import FOLIO

BASE = "https://folio.openlegalstandard.org/"


def owl_class(name, label):
    return (
        f'<owl:Class rdf:about="{BASE}{name}"><rdfs:label>{label}</rdfs:label>'
        "</owl:Class>"
    )


@pytest.mark.parametrize("case_sensitive", [True, False])
def test_callers_cannot_change_later_prefix_results(local_graph, case_sensitive):
    graph = local_graph(owl_class("one", "Match one") + owl_class("two", "Match two"))
    expected = {BASE + "one", BASE + "two"}

    for _ in range(3):
        results = graph.search_by_prefix("Match", case_sensitive=case_sensitive)
        assert {item.iri for item in results} == expected
        results.clear()


@pytest.mark.parametrize("case_sensitive", [True, False])
def test_search_overtaken_by_refresh_does_not_cache_old_classes(
    local_graph, monkeypatch, case_sensitive
):
    graph = local_graph(owl_class("old", "Match old"))
    # local_graph replaces the loader, so this also sets up the refresh below.
    replacement = local_graph(owl_class("new", "Match new"))
    rank = FOLIO._rank_prefix_matches

    def rank_then_refresh(self, *args, **kwargs):
        classes = rank(self, *args, **kwargs)
        monkeypatch.setattr(FOLIO, "_rank_prefix_matches", rank)
        graph.refresh()
        return classes

    monkeypatch.setattr(FOLIO, "_rank_prefix_matches", rank_then_refresh)
    overtaken = graph.search_by_prefix("Match", case_sensitive=case_sensitive)
    assert [item.iri for item in overtaken] == [BASE + "old"]

    after = graph.search_by_prefix("Match", case_sensitive=case_sensitive)
    assert [item.iri for item in after] == [BASE + "new"]
    assert after == replacement.search_by_prefix("Match", case_sensitive=case_sensitive)


@pytest.mark.parametrize("case_sensitive", [True, False])
def test_concurrent_prefix_searches_survive_eviction(
    local_graph, monkeypatch, case_sensitive
):
    monkeypatch.setattr(folio.graph, "DEFAULT_SEARCH_CACHE_SIZE", 2)
    graph = local_graph(owl_class("one", "Match one"))
    errors = []
    start = threading.Barrier(8)

    def search(worker):
        start.wait()
        try:
            for index in range(1500):
                query = f"no-match-{(worker + index) % 5}"
                assert graph.search_by_prefix(query, case_sensitive) == []
        except Exception as error:  # pylint: disable=broad-except
            errors.append(repr(error))

    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        threads = [threading.Thread(target=search, args=(n,)) for n in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        sys.setswitchinterval(interval)

    assert errors == []
    cache = graph._prefix_cache if case_sensitive else graph._ci_prefix_cache
    assert len(cache) <= 2
