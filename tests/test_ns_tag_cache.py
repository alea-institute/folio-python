"""The namespace tag cache must not keep every distinct input."""

from folio import FOLIO, NSMAP


def test_distinct_tags_do_not_accumulate():
    get_ns_tag = FOLIO.get_ns_tag
    get_ns_tag.cache_clear()
    try:
        maxsize = get_ns_tag.cache_info().maxsize
        assert maxsize is not None
        for index in range(maxsize * 2):
            tag = f"tag{index}"
            assert get_ns_tag("rdfs", tag) == f"{{{NSMAP['rdfs']}}}{tag}"
            assert get_ns_tag("unknown", tag) == tag
        assert get_ns_tag.cache_info().currsize <= maxsize
    finally:
        get_ns_tag.cache_clear()


def test_parsing_fits_in_the_cache(local_graph):
    get_ns_tag = FOLIO.get_ns_tag
    get_ns_tag.cache_clear()
    declaration = (
        '<owl:Class rdf:about="https://folio.openlegalstandard.org/{0}">'
        "<rdfs:label>{0}</rdfs:label><unknown/></owl:Class>"
    )
    local_graph("".join(declaration.format(name) for name in ("first", "second")))
    misses = get_ns_tag.cache_info().misses

    local_graph("".join(declaration.format(name) for name in ("third", "fourth")))

    # Every tag that the parser asks for is still cached for the next ontology.
    assert get_ns_tag.cache_info().misses == misses
