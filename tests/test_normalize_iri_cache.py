from folio import FOLIO


def test_normalize_iri_cache_evicts_old_entries():
    normalize_iri = FOLIO.normalize_iri
    normalize_iri.cache_clear()
    try:
        maxsize = normalize_iri.cache_info().maxsize
        assert maxsize is not None and maxsize > 0

        namespace = "https://folio.openlegalstandard.org/"
        oldest = "RSyntheticOldest"
        assert normalize_iri(oldest) == f"{namespace}{oldest}"
        for index in range(maxsize):
            normalize_iri(f"RSynthetic{index}")

        after_turnover = normalize_iri.cache_info()
        assert after_turnover.currsize == maxsize
        assert normalize_iri(oldest) == f"{namespace}{oldest}"
        after_miss = normalize_iri.cache_info()
        assert after_miss.misses == after_turnover.misses + 1
        assert after_miss.currsize == maxsize

        assert normalize_iri(oldest) == f"{namespace}{oldest}"
        assert normalize_iri.cache_info().hits == after_miss.hits + 1

        expected = f"{namespace}RSynthetic"
        for iri in (
            "RSynthetic",
            "folio:RSynthetic",
            expected,
            "soli:RSynthetic",
            "https://soli.openlegalstandard.org/RSynthetic",
            "lmss:RSynthetic",
            "http://lmss.sali.org/RSynthetic",
        ):
            assert normalize_iri(iri) == expected

        foreign = "https://example.org/RSynthetic"
        assert normalize_iri(foreign) == foreign
    finally:
        normalize_iri.cache_clear()
