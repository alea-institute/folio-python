"""Equal definition scores are ordered by similarity, not by graph position."""

import gc
import random

import pytest

import folio.graph
from folio import FOLIO, kaos_search
from folio.fuzzy_search import FuzzyCorpus, _WordIndex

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


@pytest.mark.parametrize("limit", [1, 2, 10])
def test_shared_word_search_compares_few_whole_texts(graph, monkeypatch, limit):
    rapidfuzz = folio.graph.rapidfuzz
    compared = []

    def scan(query, choices, **kwargs):
        compared.extend(choices)
        return []

    def compare(query, text, **kwargs):
        compared.append(text)
        return token_set_ratio(query, text, **kwargs)

    token_set_ratio = rapidfuzz.fuzz.token_set_ratio
    monkeypatch.setattr(rapidfuzz.process, "extract", scan)
    monkeypatch.setattr(rapidfuzz.fuzz, "token_set_ratio", compare)

    # The words of "divorce" make every filler too different to reach the page.
    query = "The legal dissolution of a marriage by a county court"
    assert len(graph.search_by_definition(query, limit=limit)) == limit
    assert len(compared) < len(DEFINITIONS)


def test_word_index_returns_what_a_full_scan_returns():
    search = FOLIO._basic_search.__wrapped__
    source = random.Random(20261225)
    # "Kan" and "tax" are fragments of longer words, which also score 100.
    words = "a of the law court tax taxes Kan Kansas trustee Québec U.S. 401(k)".split()

    def text(longest):
        return " ".join(source.choices(words, k=source.randint(0, longest)))

    for _ in range(300):
        texts = tuple(text(12) for _ in range(source.randint(1, 40)))
        query, limit = text(5), source.randint(1, 12)
        assert search(query, FuzzyCorpus(texts), limit, "token") == search(
            query, texts, limit, "token"
        ), (query, limit, texts)


@pytest.mark.parametrize(
    "query, fragment",
    [("d Kansas", "Kan."), ("a contract", "California contractor")],
)
def test_fragments_of_the_query_compete_with_shared_words(query, fragment):
    shared = "A division of the government that keeps every public land record"
    texts = (f"{shared} in district d", fragment, f"{shared} and each lease")

    found = FOLIO._basic_search.__wrapped__(query, FuzzyCorpus(texts), 1, "token")

    assert found == [(fragment, 100.0, 1)]


def test_edited_definitions_do_not_leave_indexes_behind(graph):
    def indexes():
        gc.collect()
        return sum(isinstance(item, _WordIndex) for item in gc.get_objects())

    before = indexes()
    for number in range(20):
        graph.classes[0].definition = f"The legal end of marriage number {number}."
        assert graph.search_by_definition(f"number {number}", limit=1)

    assert indexes() - before <= 4


PHRASES = {
    "clause": "A clause that licenses a book.",
    "scattered": "A list of accounts for each open book.",
    "late": "One kind of claim that arises from an open book account.",
    "other": "Book of Accounts refers to a ledger.",
    "book": "A Book is a written or printed work that pages and a cover hold together.",
    "account": "An Open Book Account is a detailed record of every debt between parties.",
}


@pytest.mark.parametrize("limit", [1, 2, 4])
@pytest.mark.parametrize(
    "query, expected",
    [
        ("Book", ["book", "other", "account", "clause", "scattered"]),
        ("open book account", ["account", "late"]),
    ],
)
def test_definition_of_the_query_leads_equal_similarities(
    local_graph, monkeypatch, query, expected, limit
):
    monkeypatch.setenv(kaos_search.SEARCH_BACKEND_ENV, "rapidfuzz")
    phrases = local_graph(
        "".join(
            f'<owl:Class rdf:about="{BASE}{name}"><rdfs:label>{name}</rdfs:label>'
            f"<skos:definition>{text}</skos:definition></owl:Class>"
            for name, text in PHRASES.items()
        )
    )

    # Every query word occurs in several texts, so their similarities are equal.
    found = [c.label for c, _ in phrases.search_by_definition(query, limit=limit)]
    assert found[: len(expected)] == expected[:limit]
