"""Both Unicode spellings of an accent find a class in lookups and queries."""

import unicodedata

import pytest

BASE = "https://folio.openlegalstandard.org/"
FORMS = ["NFC", "NFD"]


@pytest.fixture(params=FORMS)
def graph(request, local_graph):
    """An ontology that spells its accents one way or the other."""
    return local_graph(
        unicodedata.normalize(
            request.param,
            f'<owl:Class rdf:about="{BASE}island"><rdfs:label>Réunion</rdfs:label>'
            "<skos:altLabel>Île Bourbon</skos:altLabel>"
            "<skos:hiddenLabel>Île cachée</skos:hiddenLabel>"
            "<skos:definition>A département of France.</skos:definition></owl:Class>"
            f'<owl:Class rdf:about="{BASE}plain"><rdfs:label>Reunion</rdfs:label>'
            "</owl:Class>"
            f'<owl:ObjectProperty rdf:about="{BASE}property">'
            "<rdfs:label>rédigé</rdfs:label>"
            "<skos:definition>Drafted à Paris.</skos:definition></owl:ObjectProperty>",
        )
    )


def names(items):
    return [item.iri.removeprefix(BASE) for item in items]


@pytest.mark.parametrize("form", FORMS)
def test_label_lookups_match_either_spelling(graph, form):
    def typed(text):
        return unicodedata.normalize(form, text)

    assert names(graph.get_by_label(typed("Réunion"))) == ["island"]
    assert names(graph.get_by_label(typed("Île Bourbon"), True)) == ["island"]
    assert names(graph.get_by_alt_label(typed("Île Bourbon"))) == ["island"]
    assert names(graph.get_by_alt_label(typed("Île cachée"))) == ["island"]
    assert graph.get_by_alt_label(typed("Île cachée"), False) == []
    assert names(graph.get_properties_by_label(typed("rédigé"))) == ["property"]


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("match_mode", ["substring", "exact"])
def test_queries_match_either_spelling(graph, form, match_mode):
    def typed(text):
        return unicodedata.normalize(form, text)

    found = graph.query(label=typed("Réunion"), match_mode=match_mode)
    assert names(found) == ["island"]
    found = graph.query(alt_label=typed("Île Bourbon"), match_mode=match_mode)
    assert names(found) == ["island"]
    found = graph.query_properties(label=typed("rédigé"), match_mode=match_mode)
    assert names(found) == ["property"]


def test_unaccented_text_stays_distinct(graph):
    assert names(graph.get_by_label("Reunion")) == ["plain"]
    assert names(graph.query(label="Reunion", match_mode="exact")) == ["plain"]
    assert graph.get_by_label(None) == []
