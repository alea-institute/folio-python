"""query() accepts a branch as a FOLIOTypes member, its value, or its name."""

import pytest

from folio import FOLIO_TYPE_IRIS, FOLIOTypes

BASE = "https://folio.openlegalstandard.org/"


@pytest.fixture
def graph(local_graph):
    root = BASE + FOLIO_TYPE_IRIS[FOLIOTypes.AREA_OF_LAW]
    return local_graph(
        f'<owl:Class rdf:about="{root}"><rdfs:label>Area of Law</rdfs:label>'
        f'</owl:Class><owl:Class rdf:about="{BASE}contracts">'
        "<rdfs:label>Contract Law</rdfs:label>"
        f'<rdfs:subClassOf rdf:resource="{root}"/></owl:Class>'
        f'<owl:Class rdf:about="{BASE}other"><rdfs:label>Other</rdfs:label></owl:Class>'
    )


@pytest.mark.parametrize(
    "branch", [FOLIOTypes.AREA_OF_LAW, "Area of Law", "area_of_law"]
)
def test_branch_forms_select_the_same_classes(graph, branch):
    assert [c.label for c in graph.query(branch=branch)] == ["Contract Law"]


def test_other_and_unknown_branches_select_nothing(graph):
    assert graph.query(branch=FOLIOTypes.EVENT) == []
    assert graph.query(branch="no such branch") == []
