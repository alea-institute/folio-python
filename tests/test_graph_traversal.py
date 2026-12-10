"""Exercise public hierarchy traversal with synthetic OWL graphs."""

import pytest


BASE = "https://folio.openlegalstandard.org/"


def concept(name, *parents):
    edges = "".join(
        f'<rdfs:subClassOf rdf:resource="{BASE}{parent}"/>' for parent in parents
    )
    return (
        f'<owl:Class rdf:about="{BASE}{name}">'
        f"<rdfs:label>{name}</rdfs:label>{edges}</owl:Class>"
    )


def iris(classes):
    return [owl_class.iri for owl_class in classes]


@pytest.fixture
def polyhierarchy(local_graph):
    return local_graph(
        concept("upper")
        + concept("root", "upper")
        + concept("long-down", "root")
        + concept("shared", "long-down", "root")
        + concept("long-up", "shared")
        + concept("tip", "missing", "long-up", "shared")
        + concept("farther", "tip")
    )


@pytest.mark.parametrize(
    "method,start,depth,expected",
    [
        ("get_subgraph", "root", 2, ["root", "long-down", "shared", "long-up", "tip"]),
        (
            "get_subgraph",
            "root",
            3,
            ["root", "long-down", "shared", "long-up", "tip", "farther"],
        ),
        ("get_children", "root", 2, ["long-down", "shared", "long-up", "tip"]),
        ("get_parents", "tip", 2, ["tip", "long-up", "shared", "long-down", "root"]),
        (
            "get_parents",
            "tip",
            3,
            ["tip", "long-up", "shared", "long-down", "root", "upper"],
        ),
    ],
)
def test_shorter_path_expands_shared_class(
    polyhierarchy, method, start, depth, expected
):
    # The first route to "shared" uses two edges. The direct route leaves more
    # room to reach the remaining classes within the same limit.
    assert iris(getattr(polyhierarchy, method)(start, max_depth=depth)) == [
        BASE + name for name in expected
    ]


@pytest.mark.parametrize("max_depth", [4, -1, -5])
def test_cycles_do_not_repeat_the_start(local_graph, max_depth):
    graph = local_graph(
        concept("first", "second")
        + concept("second", "first")
        + concept("leaf", "second")
    )

    assert iris(graph.get_subgraph("first", max_depth)) == [
        BASE + "first",
        BASE + "second",
        BASE + "leaf",
    ]
    assert iris(graph.get_children("first", max_depth)) == [
        BASE + "second",
        BASE + "leaf",
    ]
    assert iris(graph.get_parents("first", max_depth)) == [
        BASE + "first",
        BASE + "second",
    ]


def test_tree_order_and_iri_aliases(local_graph):
    graph = local_graph(
        concept("root")
        + concept("left", "root")
        + concept("right", "root")
        + concept("leaf", "left")
    )

    assert iris(graph.get_subgraph("folio:root")) == [
        BASE + "root",
        BASE + "left",
        BASE + "leaf",
        BASE + "right",
    ]
    assert iris(graph.get_children("soli:root")) == [
        BASE + "left",
        BASE + "leaf",
        BASE + "right",
    ]
    assert iris(graph.get_parents("http://lmss.sali.org/leaf")) == [
        BASE + "leaf",
        BASE + "left",
        BASE + "root",
    ]


def test_zero_depth_and_unknown_start(polyhierarchy):
    assert iris(polyhierarchy.get_subgraph("root", max_depth=0)) == [BASE + "root"]
    assert polyhierarchy.get_children("root", max_depth=0) == []
    assert iris(polyhierarchy.get_parents("tip", max_depth=0)) == [BASE + "tip"]
    assert polyhierarchy.get_subgraph("missing") == []
    assert polyhierarchy.get_children("missing") == []
    assert polyhierarchy.get_parents("missing") == []
