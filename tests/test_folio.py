# imports
import json
import sys

# packages
from copy import deepcopy
from pathlib import Path

import lxml.etree
import pytest

# project imports
import folio.graph
from folio import FOLIO, FOLIOTypes, FOLIO_TYPE_IRIS, OWLClass


# set up a re-usable fixture for the FOLIO class
@pytest.fixture(scope="module")
def folio_graph():
    return FOLIO()


def test_published_parser_counts(folio_graph):
    """Raw declarations and accepted models differ for unlabeled legacy nodes."""
    root = folio_graph.tree
    assert len(root.findall("owl:Class", folio.graph.NSMAP)) == 18324
    assert len(root.findall("owl:ObjectProperty", folio.graph.NSMAP)) == 181
    assert len(folio_graph.classes) == 18323
    assert len(folio_graph.object_properties) == 175
    for tag, count in (
        ("owl:DatatypeProperty", 7),
        ("owl:AnnotationProperty", 25),
        ("owl:NamedIndividual", 30),
        ("rdf:Description", 11),
    ):
        assert len(root.findall(tag, folio.graph.NSMAP)) == count


def test_published_metadata_preserves_legacy_contents(
    folio_graph, local_graph, legacy_graph_snapshot
):
    metadata = (
        ("owl:DatatypeProperty", "datatype_properties", 7),
        ("owl:AnnotationProperty", "annotation_properties", 25),
        ("owl:NamedIndividual", "named_individuals", 30),
        ("rdf:Description", "rdf_descriptions", 11),
    )
    root = deepcopy(folio_graph.tree)
    original = lxml.etree.tostring(folio_graph.tree)
    full = local_graph("".join(lxml.etree.tostring(node).decode() for node in root))
    for tag, accessor, count in metadata:
        declarations = root.findall(tag, folio.graph.NSMAP)
        records = getattr(full, accessor)
        assert len(records) == count == len(declarations)
        assert [record.iri for record in records] == [
            node.get(FOLIO.get_ns_tag("rdf", "about")) for node in declarations
        ]
        for node in declarations:
            root.remove(node)
    filtered = local_graph("".join(lxml.etree.tostring(node).decode() for node in root))
    assert len(full.classes) == len(filtered.classes) == 18323
    assert len(full.object_properties) == len(filtered.object_properties) == 175
    assert legacy_graph_snapshot(full) == legacy_graph_snapshot(filtered)
    assert lxml.etree.tostring(folio_graph.tree) == original
    assert all(getattr(filtered, name) == () for _, name, _ in metadata)


@pytest.mark.parametrize("case_sensitive", [True, False])
def test_prefix_relevance_california_and_tax_law(folio_graph, case_sensitive):
    california = "https://folio.openlegalstandard.org/RCAE61b75805b43D0c65E1bb"
    caldas = "https://folio.openlegalstandard.org/R47266bC6C284D8565e69144"
    tax_law = "https://folio.openlegalstandard.org/RDGdgxwCGXpkY1zfT2WwGl9"
    for _ in range(2):
        for prefix in ["Cal"] if case_sensitive else ["Cal", "cal", "cAL"]:
            hits = folio_graph.search_by_prefix(prefix, case_sensitive=case_sensitive)
            iris = [item.iri for item in hits]
            assert iris.index(california) < iris.index(caldas)
            assert folio_graph[california].label == "California"
            assert folio_graph[caldas].label == "Caldas"
        for prefix in ["Tax"] if case_sensitive else ["Tax", "tax", "tAX"]:
            hits = folio_graph.search_by_prefix(prefix, case_sensitive=case_sensitive)
            assert hits[0].iri == tax_law
            assert hits[0].label == "Tax Law"


def test_list_branches():
    """
    Test the list_branches method of the FOLIO class.
    """
    # list branches
    branches = FOLIO.list_branches()
    assert isinstance(branches, list)
    assert len(branches) > 1
    assert "main" in branches
    assert "2.0.0" in branches


def test_list_branches_bad():
    """
    Test the list_branches method of the FOLIO class.
    """
    # list branches
    with pytest.raises(Exception):
        branches = FOLIO.list_branches(repo_owner="alea-institute-wrong-name")
        assert isinstance(branches, list)
        assert len(branches) == 0


def test_load_owl_nocache():
    """
    Test the load_owl method of the FOLIO class with the default GitHub repository.
    """
    # test with github
    ontology = FOLIO(use_cache=False)
    assert ontology is not None
    assert len(ontology) > 0

    # test via http
    ontology = FOLIO(
        source_type="http",
        http_url="https://github.com/alea-institute/FOLIO/raw/main/FOLIO.owl",
        use_cache=False,
    )
    assert ontology is not None
    assert len(ontology) > 0


def test_load_refresh():
    """
    Test the load_owl method of the FOLIO class with the default GitHub repository.
    """
    # load the ontology
    ontology = FOLIO(use_cache=True)
    assert ontology is not None
    assert len(ontology) > 0

    # refresh the ontology
    ontology.refresh()
    assert ontology is not None
    assert len(ontology) > 0


def test_load_owl_github():
    """
    Test the load_owl method of the FOLIO class with the default GitHub repository.
    """
    # load the ontology
    ontology = FOLIO.load_owl_github()
    assert ontology is not None
    assert len(ontology) > 0
    assert "owl:Ontology" in ontology


def test_bad_owl_github():
    """
    Test the load_owl method of the FOLIO class with the default GitHub repository.
    """
    # catch the exception
    with pytest.raises(Exception):
        ontology = FOLIO.load_owl_github(repo_owner="alea-institute-wrong-name")
        assert ontology is not None
        assert len(ontology) > 0
        assert "owl:Ontology" in ontology


def test_load_owl_github_branch():
    """
    Test the load_owl method of the FOLIO class with the default GitHub repository.
    """
    # load the ontology
    ontology = FOLIO.load_owl_github(repo_branch="2.0.0")
    assert ontology is not None
    assert len(ontology) > 0
    assert "owl:Ontology" in ontology


def test_load_owl_http():
    """
    Test the load_owl method of the FOLIO class with the default HTTP URL.
    """
    # load the ontology
    ontology = FOLIO.load_owl_http(
        http_url="https://github.com/alea-institute/FOLIO/raw/main/FOLIO.owl"
    )
    assert ontology is not None
    assert len(ontology) > 0
    assert "owl:Ontology" in ontology


def test_load_owl_bad_http():
    """
    Test the load_owl method of the FOLIO class with the default HTTP URL.
    """
    # catch the exception
    with pytest.raises(Exception):
        FOLIO.load_owl_http(
            http_url="https://github.com/alea-institute/FOLIO/raw/main/FOLIO.wol"
        )


def test_load_owl():
    """
    Test the load_owl method of the FOLIO class with the default HTTP URL.
    """
    # test with github
    ontology = FOLIO.load_owl(
        "github",
        github_repo_owner="alea-institute",
        github_repo_name="FOLIO",
        github_repo_branch="2.0.0",
    )
    assert ontology is not None
    assert len(ontology) > 0
    assert "owl:Ontology" in ontology

    # test with http
    ontology = FOLIO.load_owl(
        "http", http_url="https://github.com/alea-institute/FOLIO/raw/main/FOLIO.owl"
    )
    assert ontology is not None
    assert len(ontology) > 0
    assert "owl:Ontology" in ontology


def test_load_owl_bad_source():
    """
    Test the load_owl method of the FOLIO class with the default HTTP URL.
    """
    # catch the exception
    with pytest.raises(Exception):
        FOLIO.load_owl("bad")


def test_title_description(folio_graph):
    # check that we have a title and description
    assert folio_graph.title is not None
    assert "folio" in folio_graph.title.lower()
    assert folio_graph.description is not None


def test_class_count(folio_graph):
    # check that we have >18000 classes
    assert len(folio_graph.classes) > 18000


# use the fixture
def test_class_get(folio_graph):
    # test a good class by iri
    edmi = folio_graph["https://folio.openlegalstandard.org/R602916B1A80fDD28d392d3f"]
    assert edmi is not None
    assert isinstance(edmi, OWLClass)

    # get by just iri suffix
    edmi = folio_graph["R602916B1A80fDD28d392d3f"]
    assert edmi is not None
    assert isinstance(edmi, OWLClass)

    # get with prefixes
    edmi = folio_graph["folio:R602916B1A80fDD28d392d3f"]
    assert edmi is not None
    assert isinstance(edmi, OWLClass)

    edmi = folio_graph["lmss:R602916B1A80fDD28d392d3f"]
    assert edmi is not None
    assert isinstance(edmi, OWLClass)

    # test a good class by index
    class0 = folio_graph[0]
    assert class0 is not None
    assert isinstance(class0, OWLClass)

    # test a bad class
    bad_class = folio_graph["https://folio.openlegalstandard.org/abc123"]
    assert bad_class is None
    assert not isinstance(bad_class, OWLClass)

    # test bad int index
    bad_class = folio_graph[sys.maxsize - 1]
    assert bad_class is None
    assert not isinstance(bad_class, OWLClass)


def test_str(folio_graph):
    # test the string representation
    assert str(folio_graph) is not None
    assert "FOLIO" in str(folio_graph)


def test_class_markdown(folio_graph):
    # test the markdown representation
    edmi = folio_graph["R602916B1A80fDD28d392d3f"]
    edmi_md = edmi.to_markdown()
    assert "# U.S. District Court - W.D. Michigan\n" in edmi_md


def test_class_json(folio_graph):
    # test the json representation
    edmi = folio_graph["R602916B1A80fDD28d392d3f"]
    edmi_json = edmi.to_json()
    assert '"label":"U.S. District Court - W.D. Michigan"' in edmi_json


def test_class_jsonld(folio_graph):
    # test the json representation
    edmi = folio_graph["R602916B1A80fDD28d392d3f"]
    edmi_jsonld = edmi.to_jsonld()
    assert "rdfs:label" in edmi_jsonld
    assert edmi_jsonld["rdfs:label"] == "U.S. District Court - W.D. Michigan"


def test_class_xml(folio_graph):
    # test the xml representation
    edmi = folio_graph["R602916B1A80fDD28d392d3f"]
    edmi_xml = edmi.to_owl_xml()
    assert "<rdfs:label>U.S. District Court - W.D. Michigan</rdfs:label>" in edmi_xml


def test_all_formatters(folio_graph):
    for c in folio_graph.classes:
        assert c.to_markdown() is not None
        assert c.to_json() is not None
        assert c.to_owl_xml() is not None


def test_search_prefix(folio_graph):
    """Original test: case-sensitive prefix search preserves prior behavior."""
    for c in folio_graph.search_by_prefix("Mich", case_sensitive=True):
        assert c.label == "Michigan"
        assert "US+MI" in c.alternative_labels
        break


def test_search_prefix_case_insensitive(folio_graph):
    """Case-insensitive prefix search returns results for lowercase input."""
    results = folio_graph.search_by_prefix("securit")
    assert len(results) > 0
    labels = [c.label for c in results]
    assert any("Securit" in label for label in labels)


def test_search_prefix_case_insensitive_acronym(folio_graph):
    """Case-insensitive prefix search handles acronyms like DUI."""
    results = folio_graph.search_by_prefix("dui")
    assert len(results) > 0
    labels = [c.label for c in results]
    assert any("Driving Under the Influence" in label for label in labels)


def test_search_prefix_case_sensitive_preserves_behavior(folio_graph):
    """case_sensitive=True: lowercase input returns nothing, title-case works."""
    assert len(folio_graph.search_by_prefix("securit", case_sensitive=True)) == 0
    assert len(folio_graph.search_by_prefix("Securit", case_sensitive=True)) > 0


def test_search_prefix_no_duplicates(folio_graph):
    """Case-insensitive results contain no duplicate OWLClass objects."""
    results = folio_graph.search_by_prefix("mich")
    iris = [c.iri for c in results]
    assert len(iris) == len(set(iris)), f"Duplicate IRIs found: {iris}"


def test_search_prefix_case_sensitive_no_duplicates(folio_graph):
    """Case-sensitive search returns no duplicate OWLClass entries."""
    results = folio_graph.search_by_prefix("Mich", case_sensitive=True)
    iris = [c.iri for c in results]
    assert len(iris) == len(set(iris)), (
        f"Duplicate IRIs in case-sensitive results: {iris}"
    )


def test_search_prefix_primary_label_ranks_first(folio_graph):
    """Primary-label matches rank before alt-label matches for same prefix."""
    # Use "Mich" where Michigan (primary label, 8 chars) should beat any
    # alt-label-only match. Verify it appears before any alt-label-only result.
    results = folio_graph.search_by_prefix("Mich", case_sensitive=True)
    if not results:
        return
    # Michigan is a short primary label -- it should be first
    assert results[0].label == "Michigan", (
        f"Expected Michigan first, got {results[0].label!r}"
    )
    # All results should have no duplicate IRIs (dedup working)
    iris = [c.iri for c in results]
    assert len(iris) == len(set(iris))

    # Case-insensitive path: "mich" should also put Michigan near top
    results_ci = folio_graph.search_by_prefix("mich")
    labels_ci = [c.label for c in results_ci]
    if "Michigan" in labels_ci:
        mi_idx = labels_ci.index("Michigan")
        assert mi_idx < 5, (
            f"Michigan at index {mi_idx} in CI results, expected near top"
        )


def test_search_prefix_fallback_parity(folio_graph, monkeypatch):
    """Pure-Python fallback produces same IRI set as trie path."""
    # get trie results first (uses marisa_trie path)
    trie_results = folio_graph.search_by_prefix("securit")
    trie_iris = sorted(c.iri for c in trie_results)

    # clear cache so fallback path runs fresh
    folio_graph._ci_prefix_cache = {}

    # disable marisa_trie at module level to trigger pure-Python fallback
    monkeypatch.setattr(folio.graph, "marisa_trie", None)

    fallback_results = folio_graph.search_by_prefix("securit")
    fallback_iris = sorted(c.iri for c in fallback_results)

    assert trie_iris == fallback_iris, (
        f"Trie ({len(trie_iris)}) and fallback ({len(fallback_iris)}) results differ"
    )


def test_search_caches_are_bounded(folio_graph):
    """Unique search queries must not grow process-lifetime caches without bound."""
    FOLIO._basic_search.cache_clear()
    folio_graph._prefix_cache = {}
    folio_graph._ci_prefix_cache = {}

    try:
        for index in range(129):
            query = f"no-match-{index}"
            FOLIO._basic_search(query, ("alpha", "beta"), limit=1)
            folio_graph.search_by_prefix(query, case_sensitive=True)
            folio_graph.search_by_prefix(query)

        cache_info = FOLIO._basic_search.cache_info()
        assert cache_info.maxsize == 128
        assert cache_info.currsize == 128
        assert len(folio_graph._prefix_cache) == 128
        assert len(folio_graph._ci_prefix_cache) == 128
    finally:
        FOLIO._basic_search.cache_clear()
        folio_graph._prefix_cache = {}
        folio_graph._ci_prefix_cache = {}


def test_search_label(folio_graph):
    for c, score in folio_graph.search_by_label("Georgia"):
        assert "Georgia" in c.label
        assert "US+GA" in c.alternative_labels
        assert score > 0.9
        break

    for c, score in folio_graph.search_by_label("SDNY"):
        assert c.label == "U.S. District Court - S.D. New York"
        assert "S.D.N.Y." in c.alternative_labels
        assert score > 0.9
        break


def test_search_definitions(folio_graph):
    for c, score in folio_graph.search_by_definition("air"):
        assert "air" in c.definition.lower()


def test_rapidfuzz_definition_search_quality(folio_graph, monkeypatch):
    """The labelled queries used to score no hits in 28 without kaos-nlp-core."""
    monkeypatch.setenv("FOLIO_SEARCH_BACKEND", "rapidfuzz")
    path = Path(__file__).parents[1] / "benchmarks" / "search_eval" / "queries.json"
    queries = json.loads(path.read_text(encoding="utf-8"))["definition_queries"]

    hits = 0
    for item in queries:
        expected = {entry["iri"] for entry in item["expected"]}
        found = folio_graph.search_by_definition(item["query"], limit=5)
        hits += any(owl_class.iri in expected for owl_class, _ in found)

    assert hits / len(queries) >= 0.8


def test_rapidfuzz_definition_search_finds_the_defined_term(folio_graph, monkeypatch):
    """Searching for a one-word label used to favour the shortest mention of it."""
    monkeypatch.setenv("FOLIO_SEARCH_BACKEND", "rapidfuzz")
    terms = [c for c in folio_graph.classes if c.definition and c.label][::40]
    terms = [c for c in terms if len(c.label.split()) == 1]

    first = sum(
        folio_graph.search_by_definition(c.label, limit=1)[0][0].label == c.label
        for c in terms
    )

    assert folio_graph.search_by_definition("Book", limit=1)[0][0].label == "Book"
    assert first / len(terms) >= 0.7


def test_get_types(folio_graph):
    assert len(folio_graph.get_player_actors()) > 0
    assert len(folio_graph.get_areas_of_law()) > 0
    assert len(folio_graph.get_asset_types()) > 0
    assert len(folio_graph.get_communication_modalities()) > 0
    assert len(folio_graph.get_currencies()) > 0
    assert len(folio_graph.get_data_formats()) > 0
    assert len(folio_graph.get_document_artifacts()) > 0
    assert len(folio_graph.get_engagement_terms()) > 0
    assert len(folio_graph.get_events()) > 0
    assert len(folio_graph.get_forum_venues()) > 0
    assert len(folio_graph.get_governmental_bodies()) > 0
    assert len(folio_graph.get_industries()) > 0
    assert len(folio_graph.get_languages()) > 0
    assert len(folio_graph.get_folio_types()) > 0
    assert len(folio_graph.get_legal_authorities()) > 0
    assert len(folio_graph.get_legal_entities()) > 0
    assert len(folio_graph.get_locations()) > 0
    assert len(folio_graph.get_matter_narratives()) > 0
    assert len(folio_graph.get_matter_narrative_formats()) > 0
    assert len(folio_graph.get_objectives()) > 0
    assert len(folio_graph.get_services()) > 0
    assert len(folio_graph.get_standards_compatibilities()) > 0
    assert len(folio_graph.get_statuses()) > 0
    assert len(folio_graph.get_system_identifiers()) > 0


def test_triples(folio_graph):
    # test the triples
    assert len(folio_graph.triples) > 0
    assert len(folio_graph.get_triples_by_predicate("rdfs:isDefinedBy")) > 0
    assert (
        len(
            folio_graph.get_triples_by_subject(
                "https://folio.openlegalstandard.org/RBGPkZ1oRgcP05LWQBGLEne"
            )
        )
        > 0
    )
    assert (
        len(
            folio_graph.get_triples_by_object(
                "https://folio.openlegalstandard.org/R9sbuHkJC9aqDlHAgw58VSB"
            )
        )
        > 0
    )


def test_object_properties(folio_graph):
    """Test that object properties are properly parsed from the OWL file."""
    # Check that we have object properties
    assert len(folio_graph.object_properties) > 0

    # Test getting a property by IRI
    test_property = folio_graph.get_property(
        "https://folio.openlegalstandard.org/R0q5hTo2yTMlnIAbmFnwCH"
    )
    assert test_property is not None
    assert test_property.label == "hasFigure"

    # Test getting properties by label
    opposed_props = folio_graph.get_properties_by_label("folio:opposed")
    assert len(opposed_props) > 0
    for prop in opposed_props:
        assert "opposed" in prop.label or "opposed" in prop.alternative_labels

    # Test that object properties have domain and range
    for prop in folio_graph.get_all_properties()[:10]:  # Sample first 10 properties
        if prop.domain and prop.range:
            # Check if domains and ranges are valid IRIs that exist in the ontology
            for domain in prop.domain:
                domain_class = folio_graph[domain]
                if domain_class:
                    assert domain_class.label is not None

            for range_val in prop.range:
                range_class = folio_graph[range_val]
                if range_class:
                    assert range_class.label is not None

    # Test finding connections between classes using properties
    # Find a property with valid domain and range for testing
    test_prop = None
    for prop in folio_graph.get_all_properties():
        if prop.domain and prop.range and prop.label:
            domain_class = folio_graph[prop.domain[0]]
            range_class = folio_graph[prop.range[0]]
            if domain_class and range_class:
                test_prop = prop
                break

    if test_prop:
        # Test find_connections method with a valid property
        connections = folio_graph.find_connections(
            subject_class=test_prop.domain[0], property_name=test_prop.label
        )

        # We might not have actual connections, but the method should run without errors
        assert isinstance(connections, list)


def test_see_also_relations(folio_graph):
    """Test that seeAlso relations are properly parsed from the OWL file."""
    # Test seeAlso relations (both direct and via restrictions)
    seeAlso_triples = folio_graph.get_triples_by_predicate("rdfs:seeAlso")
    assert len(seeAlso_triples) > 0

    # Check specific examples with owl:Restriction seeAlso relations
    bank_holding_company = folio_graph[
        "https://folio.openlegalstandard.org/DGNYyo0YT7OIzI5PfpTInQ"
    ]
    assert bank_holding_company is not None
    assert len(bank_holding_company.see_also) > 0

    # Verify the specific restriction target is included
    # (This is the restriction found in the OWL file)
    assert (
        "https://folio.openlegalstandard.org/R9WYIrIeT3fTYMxfW0xZldF"
        in bank_holding_company.see_also
    )

    # Reinsurance Carriers example
    reinsurance_carriers = folio_graph[
        "https://folio.openlegalstandard.org/Fr7Djl5US9i-GPKMBW4K7g"
    ]
    assert reinsurance_carriers is not None
    assert len(reinsurance_carriers.see_also) > 0
    assert (
        "https://folio.openlegalstandard.org/R9bu7L3xOUfbWLaHRhimQa"
        in reinsurance_carriers.see_also
    )

    # Verify this appears in the triples
    subject_iri = "https://folio.openlegalstandard.org/Fr7Djl5US9i-GPKMBW4K7g"
    target_iri = "https://folio.openlegalstandard.org/R9bu7L3xOUfbWLaHRhimQa"
    found = False
    for triple in seeAlso_triples:
        if triple[0] == subject_iri and triple[2] == target_iri:
            found = True
            break
    assert found, f"Triple ({subject_iri}, rdfs:seeAlso, {target_iri}) not found"

    # Check Cross-Border Objective has exactly two seeAlso relationships
    cross_border = folio_graph[
        "https://folio.openlegalstandard.org/RBsiX2FSnOKhxvLGKoU9x1"
    ]
    assert cross_border is not None
    assert cross_border.label == "Cross-Border Objective"
    assert len(cross_border.see_also) == 2

    # Verify it has the expected relationships to Location and Forums and Venues
    location_iri = "https://folio.openlegalstandard.org/R9aSzp9cEiBCzObnP92jYFX"
    forums_iri = "https://folio.openlegalstandard.org/RBjHwNNG2ASVmasLFU42otk"
    assert location_iri in cross_border.see_also
    assert forums_iri in cross_border.see_also


def test_preferred_label_indexed_for_classes(folio_graph):
    """Preferred labels (skos:prefLabel) should be indexed and searchable.

    Regression test for fix/index-preferred-label (v0.2.1).
    U.S. Postal Service has preferred_label "United States Postal Service"
    which differs from its rdfs:label.
    """
    cls = folio_graph["R001c1c1AB6bb45501c7624c"]  # U.S. Postal Service
    assert cls is not None
    assert cls.preferred_label == "United States Postal Service"

    # preferred_label should be in alt_label_to_index
    assert cls.preferred_label in folio_graph.alt_label_to_index

    # search_by_label should find it via preferred_label
    results = folio_graph.search_by_label("United States Postal Service", limit=5)
    matched_iris = [r[0].iri for r in results]
    assert cls.iri in matched_iris

    # search_by_prefix should find it via preferred_label
    prefix_results = folio_graph.search_by_prefix("United States Post")
    matched_iris = [r.iri for r in prefix_results]
    assert cls.iri in matched_iris


def test_preferred_label_indexed_for_properties(folio_graph):
    """Preferred labels on properties should also be indexed.

    Regression test for fix/index-preferred-label (v0.2.1).
    """
    # Find a property with a preferred_label
    prop_with_pref = None
    for prop in folio_graph.object_properties:
        if prop.preferred_label and prop.preferred_label != prop.label:
            prop_with_pref = prop
            break

    assert prop_with_pref is not None, "No property with preferred_label found"
    assert prop_with_pref.preferred_label in folio_graph.property_label_to_index


def test_query_by_label(folio_graph):
    """query() should find classes by label substring."""
    results = folio_graph.query(label="bankruptcy", limit=10)
    assert len(results) > 0
    for cls in results:
        assert "bankruptcy" in cls.label.lower()


def test_query_by_branch(folio_graph):
    """query() with branch filter should limit results to that branch."""
    results = folio_graph.query(any_text="trust", branch="AREA_OF_LAW", limit=10)
    assert len(results) > 0
    # All results should be descendants of the Area of Law root
    area_of_law_iris = {c.iri for c in folio_graph.get_areas_of_law()}
    for cls in results:
        assert cls.iri in area_of_law_iris


def test_query_regex(folio_graph):
    """query() with regex match mode should support regex patterns."""
    results = folio_graph.query(label="^Contract", match_mode="regex", limit=10)
    assert len(results) > 0
    for cls in results:
        assert cls.label.startswith("Contract")


def test_query_has_children(folio_graph):
    """query() with has_children=True should return only non-leaf classes."""
    results = folio_graph.query(label="law", has_children=True, limit=10)
    assert len(results) > 0
    for cls in results:
        assert len(cls.parent_class_of) > 0


def test_query_no_results(folio_graph):
    """query() with nonsense exact match should return empty list."""
    results = folio_graph.query(label="xyzzy_nonexistent_zzzz", match_mode="exact")
    assert results == []


def test_query_invalid_branch(folio_graph):
    """query() with unknown branch should return empty list."""
    results = folio_graph.query(any_text="test", branch="NONEXISTENT_BRANCH")
    assert results == []


def test_query_by_definition(folio_graph):
    """query() should find classes by definition substring."""
    results = folio_graph.query(definition="financial obligation", limit=10)
    assert len(results) > 0
    for cls in results:
        assert (
            "financial" in cls.definition.lower()
            or "obligation" in cls.definition.lower()
        )


def test_query_by_alt_label(folio_graph):
    """query() should find classes by alternative label."""
    results = folio_graph.query(alt_label="CIVR", match_mode="exact", limit=5)
    assert len(results) > 0


def test_query_by_parent_iri(folio_graph):
    """query() with parent_iri should return only descendants."""
    aol_iri = "RSYBzf149Mi5KE0YtmpUmr"
    results = folio_graph.query(parent_iri=aol_iri, limit=5)
    assert len(results) > 0
    area_of_law_iris = {c.iri for c in folio_graph.get_areas_of_law()}
    for cls in results:
        assert cls.iri in area_of_law_iris


def test_query_deprecated_excluded_by_default(folio_graph):
    """query() should exclude deprecated classes by default."""
    all_results = folio_graph.query(limit=100)
    for cls in all_results:
        assert not cls.deprecated


def test_query_combined_filters(folio_graph):
    """query() with multiple filters should AND them together."""
    results = folio_graph.query(
        label="law",
        branch="AREA_OF_LAW",
        has_children=True,
        limit=10,
    )
    assert len(results) > 0
    area_of_law_iris = {c.iri for c in folio_graph.get_areas_of_law()}
    for cls in results:
        assert "law" in cls.label.lower()
        assert cls.iri in area_of_law_iris
        assert len(cls.parent_class_of) > 0


def test_query_fuzzy_mode(folio_graph):
    """query() with fuzzy match_mode should find approximate matches."""
    results = folio_graph.query(
        label="bankrupcy", match_mode="fuzzy", limit=5
    )  # intentional typo
    assert len(results) > 0


def test_query_properties_by_label(folio_graph):
    """query_properties() should find properties by label substring."""
    results = folio_graph.query_properties(label="has", limit=10)
    assert len(results) > 0
    for prop in results:
        assert "has" in prop.label.lower()


def test_query_properties_by_definition(folio_graph):
    """query_properties() should find properties by definition substring."""
    results = folio_graph.query_properties(definition="relationship", limit=10)
    assert len(results) > 0
    for prop in results:
        assert "relationship" in prop.definition.lower()


def test_query_properties_by_domain(folio_graph):
    """query_properties() with domain_iri should filter by domain."""
    test_prop = None
    for prop in folio_graph.object_properties:
        if prop.domain:
            test_prop = prop
            break
    assert test_prop is not None

    results = folio_graph.query_properties(domain_iri=test_prop.domain[0], limit=50)
    assert len(results) > 0
    for prop in results:
        assert test_prop.domain[0] in prop.domain


def test_query_properties_has_inverse(folio_graph):
    """query_properties() with has_inverse=True should only return properties with inverses."""
    results = folio_graph.query_properties(has_inverse=True, limit=10)
    for prop in results:
        assert prop.inverse_of is not None


def test_query_properties_no_inverse(folio_graph):
    """query_properties() with has_inverse=False should only return properties without inverses."""
    results = folio_graph.query_properties(has_inverse=False, limit=10)
    assert len(results) > 0
    for prop in results:
        assert prop.inverse_of is None


def test_benchmark_load(benchmark):
    @benchmark
    def load_folio():
        FOLIO()


def test_benchmark_get_areas_of_law(benchmark, folio_graph):
    @benchmark
    def get_areas_of_law():
        return folio_graph.get_areas_of_law()


def test_benchmark_get_children(benchmark, folio_graph):
    area_of_law_iri = FOLIO_TYPE_IRIS[FOLIOTypes.AREA_OF_LAW]

    @benchmark
    def get_children():
        return folio_graph.get_children(area_of_law_iri)


def test_benchmark_get_parents(benchmark, folio_graph):
    pb_iri = folio_graph.search_by_label("Personal Bankruptcy Law")[0][0].iri

    @benchmark
    def get_parents():
        return folio_graph.get_parents(pb_iri)


def test_benchmark_search_prefix(benchmark, folio_graph):
    @benchmark
    def search_prefix():
        return folio_graph.search_by_prefix("Mich")


def test_benchmark_search_labels(benchmark, folio_graph):
    @benchmark
    def search_labels():
        return folio_graph.search_by_label("Georgia")


def test_benchmark_search_definitions(benchmark, folio_graph):
    @benchmark
    def search_definitions():
        return folio_graph.search_by_definition("air")


def test_benchmark_get_triples_by_predicate(benchmark, folio_graph):
    @benchmark
    def get_triples_by_predicate():
        return folio_graph.get_triples_by_predicate("rdfs:isDefinedBy")


def test_benchmark_get_triples_by_subject(benchmark, folio_graph):
    @benchmark
    def get_triples_by_subject():
        return folio_graph.get_triples_by_subject(
            "https://folio.openlegalstandard.org/RBGPkZ1oRgcP05LWQBGLEne"
        )


def test_benchmark_get_triples_by_object(benchmark, folio_graph):
    @benchmark
    def get_triples_by_object():
        return folio_graph.get_triples_by_object(
            "https://folio.openlegalstandard.org/R9sbuHkJC9aqDlHAgw58VSB"
        )


def test_iri_generation(folio_graph):
    for i in range(10):
        iri = folio_graph.generate_iri()
        assert iri is not None
        assert iri.startswith("https://folio.openlegalstandard.org/")
        token = iri.split("/")[-1]
        assert token.isalnum()
        assert len(token) > 16
        # "R" + base62, matching the majority of published FOLIO concepts.
        assert token.startswith("R")
        assert iri not in folio_graph.iri_to_index
