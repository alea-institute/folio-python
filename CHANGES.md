Unreleased
---------------------------
Every comparison is with version 0.4.2.

### Behavior changes

These can change what existing code receives. Start here when upgrading.

* `to_jsonld()` writes a valid context. The default vocabulary moves from the `None` key to `@vocab`, so code that reads `["@context"][None]` must read `["@context"]["@vocab"]`. `rdfs:isDefinedBy` links are references (#65)
* `to_jsonld()` lists each label once, in its own role. Translations appear only with `@language`, and hidden labels only under `skos:hiddenLabel`. `skos:altLabel` is now absent also when a class's only alternative label is hidden, as on 4,065 classes, so read it with `.get()`. A label declared both with and without a language keeps only the tagged form (#73)
* `to_jsonld()` and `to_owl_xml()` write `source` and `is_defined_by` as a link when the value is an absolute IRI and as text otherwise. In JSON-LD, a linked `dc:source` is `{"@id": ...}`, and a textual `rdfs:isDefinedBy` is `{"@value": ...}` (#72)
* `to_jsonld()` and `to_owl_xml()` write a `see_also` value as a link when it is an absolute IRI and as text otherwise, by the same rule. Text that began with "http" became an invalid link, which JSON-LD readers drop, and links such as `urn:isbn:...` or `mailto:...` became text. No class on the published ontology is affected (#109)
* `get_children()`, `get_parents()`, `get_subgraph()`, and the branch getters return each class once. A class with several parents used to appear several times, so counts fall: `get_areas_of_law()` returns 161 classes instead of 174. The order of first appearance is unchanged (#43)
* `search_by_prefix()` ranks results by relevance in both case modes: primary labels before aliases, then exact matches, shorter labels, shallower classes, and well-referenced locations. California now precedes Caldas for `Cal`, and Tax Law comes first for `Tax`. The same classes match (#33)
* `search_by_prefix()` finds labels of one or two characters, such as "UK" or "NY". With `marisa-trie` installed it skipped all 675 on the published ontology, so a class known by such a label was missing or ranked by a longer one. No class leaves a result, but the order for one- and two-letter prefixes can change: an exact primary label now comes first, and an exact alias comes first among aliases. Longer prefixes are unaffected
* Without `kaos-nlp-core`, `search_by_definition()` orders equal scores by similarity to the whole definition instead of by position in the graph. On the 28 labelled queries, the right class reaches the first five results in 89%, up from 0%. Scores are unchanged (#74)
* Without `kaos-nlp-core`, among equally similar definitions, one that defines the query itself comes first, then those that use the whole query earliest, then the shortest: "Book" returns "Book" first (#100)
* Without `kaos-nlp-core`, `search_by_label()` and `search_by_definition()` omit classes that score zero. An empty or unmatched query returns `[]` or a short page instead of arbitrary classes (#76)
* With `kaos-nlp-core`, equal scores keep graph order. The same search used to return a different page from one call to the next, and so did `search_expanded()` (#90)
* `query()` and `query_properties()` return `[]` for a zero or negative limit instead of one match (#44)
* `search_by_label()`, `search_by_definition()`, and the LLM searches return `[]` for a zero or negative limit on every backend, and the LLM searches make no provider call. A negative limit used to raise `RuntimeError` with RapidFuzz and return matches with `kaos-nlp-core` (#57)
* `search_expanded()` returns no hits for a zero or negative limit and makes no provider call; it used to make one and return one hit (#78)
* Triple queries return new lists, so a caller that changes a result no longer changes later results (#41)
* Triples include every class's preferred label as `skos:prefLabel`: 6,510 on the published ontology instead of 46 (#51)
* A document that is XML but not RDF/XML, such as a sign-in page served with status 200, raises `NotAnOntologyError` (a `ValueError`, in `folio.graph`) instead of loading as an empty graph. A cached page is downloaded again, and `refresh()` keeps the live graph (#92)
* `refresh()` replaces the cached ontology on disk once the download has parsed, so later processes load the refreshed version. Graphs created with `use_cache=False` leave the disk alone (#71)
* `load_config()` honours `use_cache`. A file with `"use_cache": false` used to load as `true` (#62)
* A class marked `owl:deprecated` with the value `false` or `0` is no longer deprecated (#45)
* `search_by_llm()` and `parallel_search_by_llm()` drop classes that the model names from outside the search set. The set may be any iterable, including a generator (#85)

### New

* `FOLIO.datatype_properties`, `annotation_properties`, `named_individuals`, and `rdf_descriptions` return read-only `OWLNode` snapshots of declarations outside the class and object-property interfaces (#36)
* `query(branch=...)` accepts a `FOLIOTypes` member as well as its value or name (#79)

### Fixed: loading, caching, and refreshing

* Downloads survive transient failures. Timeouts and dropped connections are retried (#37)
* Downloads also retry HTTP 502, 503, and 504, up to three times, after 1, 2, and 4 seconds; other status errors are never retried. Each attempt allows 10 seconds to connect and 30 seconds for each wait for data (#68)
* An ontology that starts with an XML encoding declaration parses (#59)
* A download is read in the encoding that its byte order mark names, or else the server, or else the XML declaration. One that cannot decode the file is passed over, because GitHub calls every text file UTF-8. An `ISO-8859-1` file used to load with its accents replaced by "�", and a UTF-16 file did not load (#118)
* Cache files are replaced in one step, so a crash or another process never leaves or reads half a file (#39)
* A damaged cache file no longer breaks every later `FOLIO()` call. It is downloaded again, parsed, and only then replaced. `load_cache()` returns `None` for a file that is not UTF-8 (#69)
* `FOLIO()` loads when the cache folder cannot be created, read, or written, as in a container with a read-only home folder. Direct `load_cache()` and `save_cache()` calls still raise (#70)
* A `refresh()` that fails leaves the live graph intact instead of empty (#42)
* `refresh()` rebuilds the object properties. It used to add a second copy of each (#38)
* Other threads can read a graph while `refresh()` runs. Each lookup, traversal, search, or query reads either the old ontology or the new one, even if an LLM answers in between; it could raise `IndexError`, miss matches, or mix both (#106)
* `parse_owl()` on a loaded graph adds the new ontology without repeating existing links, and kaos searches include the new classes (#94)
* `dc:source` links and textual `rdfs:isDefinedBy` values are no longer dropped. On the published ontology, `OWLClass.source` is newly filled on 232 classes and `is_defined_by` on 250 (#72)
* `skos:inScheme` links, the form that SKOS defines, are no longer dropped: `OWLClass.in_scheme` and the triples have them, and exports write them as links; in JSON-LD, a linked scheme is `{"@id": ...}`. The seven schemes on the published ontology are text and stay text (#110)
* Object properties without a preferred label keep their links between classes (#48)
* `FOLIO.list_branches()` returns every page of branches (#49)
* `FOLIO.list_branches()` uses `GITHUB_TOKEN` or `GH_TOKEN` when one is set, which avoids the anonymous rate limit (#35)
* An optional search package that is missing or fails to import no longer disables the others or raises `NameError` (#64)

### Fixed: lookups, searches, and queries

* `for owl_class in folio` visits each class once and stops. It used to yield `None` forever after the last class (#91)
* `get_by_label()`, `get_by_alt_label()`, and `get_properties_by_label()` return each match once; 8,924 of 70,391 labels returned duplicates. `include_hidden_labels=False` leaves hidden labels out (#55)
* Classes and properties are found by the IRI that the ontology gives them, even if it has no slash (`urn:example:lease`) or keeps the old `soli.openlegalstandard.org` address. Lookups, traversals, and structural filters returned nothing for these. `query_properties()` also finds properties whose domain or range the ontology does not declare. The published ontology has no such IRIs (#114)
* Composed and decomposed accents ("é" as one character or two) match each other in `search_by_prefix()` and in RapidFuzz searches. Results keep the ontology's own spelling (#84)
* The same accents match in `get_by_label()`, `get_by_alt_label()`, `get_properties_by_label()`, `query()`, and `query_properties()`. Regular expressions still match the text as stored (#99)
* The limit of `search_by_label()` counts distinct classes, so one class with several matching labels no longer crowds out others (#40)
* `search_by_prefix()` returns a new list each time, so a caller that changes a result no longer changes later results. Concurrent searches no longer collide when the cache is full (#54)
* `find_connections()` keeps apart properties that share a label, and returns each matching property once per link. It used to return only the first, so some results grow (#53)
* With `kaos-nlp-core`, combining marks stay inside their word, so Hindi and Hebrew labels that differ only by vowel marks no longer count as exact matches for each other (#77)
* With `kaos-nlp-core`, `search_by_label(None)` and `search_by_definition(None)` return `[]`, as they do with RapidFuzz, instead of raising `AttributeError` (#95)
* `parallel_search_by_llm()` returns a class found in several search sets once, with its best score (#58)
* `search_by_llm()` skips malformed items in a model's reply instead of failing. Numeric strings count as numbers, and any other unusable relevance scores 0 (#66)
* After the expansion cache is cleared, calls that started earlier no longer affect new ones (#47)

### Fixed: RDF/XML export

* Comments and notes are written (#50)
* Deprecation is written as a typed boolean (#52)
* History notes, editorial notes, schemes, identifiers, descriptions, sources, and countries are written, and each label is written once. All 18,323 classes now survive a round trip (#56)
* An alternative label that equals the hidden label is written even if the hidden label comes first in the file. It was lost in that order, in JSON-LD as well. A class with several hidden labels no longer writes the same alternative label twice. On the published ontology, all nine such pairs come in the other order, and no class has two hidden labels (#116)

### Speed and memory

* Triple queries and `find_connections()` use indexes built on first use: 496 subject queries take 21 ms instead of 2.0 s. The indexes take 16.8 MB (#61)
* RapidFuzz `search_by_definition()` compares only definitions that can still reach the page. With the default limit of ten, the median uncached search takes 17 ms instead of 98 ms; with a limit of one, it takes about 7 ms, as before. The first search builds an index of about 10 MB; up to four stay in memory (#98)
* RapidFuzz searches prepare the searched text once per graph. A repeated `search_by_label()` takes 1.8 ms instead of 2.6 ms (#87)
* Cached fuzzy searches share one copy of the text, which cuts their memory from 81.3 MB to 1.5 MB (#63)
* A load from the cache no longer rewrites the cache file (#60)
* The prefix ranking table takes 75 ms of each load instead of the 280 ms that #33 added. Loading from the cache still takes about 0.1 to 0.3 s longer than in 0.4.2, which did less work (#103)
* `normalize_iri()` no longer keeps every distinct argument for the life of the process (#46)
* `get_ns_tag()` no longer does either (#96)

### Documentation and development

* README: a guide to `search_expanded()`, with a runnable offline example (#34)
* README: corrected `[search]` requirements and default LLM model; `FOLIO()` docstring: `llm_kwargs` takes precedence over `effort` and `tier` (#67)
* README and docstrings: `branch` accepts a `FOLIOTypes` member; corrected what `parse_owl()`, `parse_owl_class()`, and `get_folio_branches()` return (#107)
* `examples/llm_search.py` runs with one OpenAI API key and skips the Anthropic search when that key is absent (#81)
* CI runs the cache-pressure tests on Linux (#32)
* The test that times the event loop starts from a collected heap (#105)
* `uv.lock` refreshed within the declared ranges, including `lxml` 6.2.1, `pydantic` 2.14.4, and `httpx` 0.29.0. The ranges that installers use are unchanged (#82)
* Changelog and review handoffs (#83, #86, #97, #101)

Version 0.4.2 (2026-11-09)
---------------------------
* Added: `FOLIO.search_expanded(query, limit=10, include_definitions=True, max_expansions=8, timeout=10.0)` (async) and `folio/expansion.py` — LLM query expansion for natural-language queries. One `self.llm.json_async` call (with `self.llm_kwargs`) returns 5-10 synonyms / legal terms of art; they are validated (dedupe, strip, length caps, original dropped), cached in a bounded LRU keyed on the normalised query, and identical concurrent requests share one call. The original query and each expansion are searched with the public `search_by_label` / `search_by_definition` in worker threads and merged by IRI with score-weighted reciprocal rank fusion (k=60, original query 2x, later expansions decayed, definitions 0.5x); label hits for the original query scoring >= 92 stay first. Returns `ExpandedSearchResult` (hits with `score` and `matched_via`, `expansions`, `expansion_source` "llm"/"cache"/"none", token `usage`). LLM missing, erroring, timing out or returning garbage degrades to plain search and never raises; three consecutive failures skip the LLM for 30 s (#29)
* Added: `benchmarks/expansion_eval/` — 34 lawyer-style queries with expected IRIs, recorded LLM and kaos-lexicon expansions, and `run_eval.py` (offline replay, `--live` for latency/tokens) (#29)
* Added: optional `[kaos]` extra (`kaos-nlp-core`, Python >= 3.13 via environment marker). When installed, `search_by_label` uses a character-trigram BM25 index over labels (plus alt/preferred labels when `include_alt_labels=True`) with exact normalized matches ranked first, and `search_by_definition` uses a word BM25 index over definitions. Indices are built lazily once per `FOLIO` instance under a lock and dropped by `refresh()`; queries release the GIL. Without the extra, behaviour is unchanged. `FOLIO_SEARCH_BACKEND=rapidfuzz` forces the RapidFuzz path (#28)
* Fixed (kaos path): `search_by_definition` no longer returns arbitrary ties — `partial_token_set_ratio` scored 100 for any shared token such as "of"; on the labelled eval set definition hit@5 goes from 0.00 to 0.89 (#28)
* Changed (kaos path): scores remain 0-100, higher is better, best first, but are BM25-derived (relative to the best hit, scaled by its trigram Dice / query-word coverage; exact label match = 100) rather than RapidFuzz ratios. Empty or punctuation-only queries return `[]` (#28)
* Added: `benchmarks/search_eval/` — 56 label + 28 definition queries with expected FOLIO IRIs and `run_eval.py` (hit@1, hit@5, MRR, latency, event-loop stall) (#28)
* Fixed (kaos path): among classes that share an exact alternative label, `search_by_label()` puts those whose primary label matches the query first. On the 56 labelled queries, the right class comes first in 100%, up from 98% (#30)

Version 0.4.1 (2026-09-30)
---------------------------
* Fixed: query-result caches are now bounded, so a long-running process no longer retains every unique search forever (#20). `search_by_prefix()` (both case-sensitive and case-insensitive paths) evicts its oldest entry once `DEFAULT_SEARCH_CACHE_SIZE` (128) results are cached, and the memoized `_basic_search` helper behind the fuzzy label and definition searches uses `lru_cache(maxsize=128)` in place of an unbounded `cache`
* No public API changes; full test suite (80 tests) passes
* Added: `.github/workflows/publish.yml` — publishing a GitHub release builds with `uv build` and uploads to PyPI via Trusted Publishing (OIDC, `pypi` environment); no API token is stored. Replaces the manual `twine upload` step once the Trusted Publisher is registered on PyPI

Version 0.4.0 (2026-08-17)
---------------------------
* Changed: `FOLIO.generate_iri()` now mints `R` + base62 of 127 random bits (e.g. `R1cNH7TLMiSlSbIbdFsynUk`), matching the scheme used by 11,427 of the 18,325 published FOLIO concepts, instead of a base64url-derived token with no `R` prefix. Newly minted IRIs are now indistinguishable from their published siblings. No existing IRI changes; `generate_iri()` only mints new ones
* Fixed: the uniqueness check in `generate_iri()` never fired. It tested a bare local name for membership in `FOLIO.iri_to_index`, whose keys are full IRIs taken from `rdf:about`, so no candidate was ever rejected and the `MAX_IRI_ATTEMPTS` retry loop could not run. The check now accepts either spelling
* Fixed: `generate_iri()` could emit a degenerately short local name. It stripped non-alphanumeric characters *after* base64 encoding, so an unlucky uuid4 lost characters — about 1 mint in 29,000 fell to 16 characters or fewer, violating the library's own `assert len(b64_token) > 16`. Base62 has no stripping step, so the failure mode is gone
* Fixed: minted local names could begin with a digit roughly 16% of the time, which is not a valid XML NCName. An RDF/XML serializer cannot form a QName from such an IRI without splitting the namespace mid-token (see protegeproject/webprotege#18). The `R` prefix removes this by construction, and is why every one of the 16,330 `R`-prefixed published concepts avoids it
* Added: `folio.iri`, a standard-library-only module holding the generator (`generate_iri`, `generate_local_name`, `encode_base62`) plus the pinned constants. Minting no longer requires constructing a `FOLIO` graph, which downloads and parses the full ontology
* Added: `tests/test_iri.py` — 15 tests covering base62 round-tripping, output shape, entropy width, both collision-index spellings, and retry bounds

Version 0.3.7 (2026-07-24)
---------------------------
* Security: Bumped `lxml` floor to `>=6.1.0` (locked 6.1.1) — CVE-2026-41066 / GHSA-vfmq-68hx-4jfw, XXE to local files via the default configuration of `iterparse()` and `ETCompatXMLParser()`
* Security: Lockfile bumps for transitive dependencies — `idna` 3.11 -> 3.18 (CVE-2026-45409), `urllib3` 2.6.3 -> 2.7.0 (CVE-2026-44431, CVE-2026-44432), `soupsieve` 2.8.3 -> 2.9.1 (CVE-2026-49476, CVE-2026-49477)
* Security: Dev toolchain bumps for CVE-2025-71176 (pytest tmpdir handling) — `pytest` `>=9.0.3,<10`, plus compatible `pytest-asyncio` `>=1.0.0,<2`, `pytest-benchmark` `>=5.1.0,<6`, `pytest-cov` `>=7.0.0,<8`
* No public API changes; full test suite (64 tests) passes unchanged

Version 0.3.6 (2026-04-08)
---------------------------
* Docs: Migrated user-facing documentation to https://openlegalstandard.org/resources/folio-python-library — comprehensive 9-page reference covering install, search, query, taxonomy, properties, serialization, LLM integration, and a complete API surface (alea-institute/folio-python#14)
* Removed: `docs/` directory (Sphinx site that targeted the broken folio-python.readthedocs.io)
* Removed: `.readthedocs.yaml` (RTD config no longer needed)
* Removed: `.github/workflows/publish.yml` (Trusted Publisher workflow that was never configured on PyPI; releases are published locally via `uv build && uvx twine upload`)
* Updated: README documentation link now points at openlegalstandard.org; logo path moved from `docs/_static/folio-logo.png` to `assets/folio-logo.png`
* Updated: CONTRIBUTING.md notes that user-facing docs live in the openlegalstandard.org repo and should be updated alongside any public-API changes

Version 0.3.5 (2026-04-08)
---------------------------
* Added: `case_sensitive` parameter (default `False`) on `search_by_prefix()` — lowercase and mixed-case queries now match labels via a parallel lowercase MARISA trie using `str.casefold()` for Unicode-safe folding
* Changed: `search_by_prefix()` now ranks primary-label matches before alt-label matches and deduplicates results by IRI; affects default ordering for queries like `Mich`, `Tax`, and `Cal`
* Fixed: Case-sensitive `search_by_prefix()` no longer returns duplicate entries when a class matches a prefix via both its label and an alt-label
* Fixed: Prefix caches are now cleared on `refresh()` to avoid stale results
* Fixed: `folio.__version__` was stuck at `0.3.0` since v0.3.0; now tracks `pyproject.toml`

Version 0.3.4 (2026-03-16)
---------------------------
* Fixed: Include lang-tagged altLabels in search index with deduplication — 90% of altLabels were previously invisible to `search_by_label()`

Version 0.3.3 (2026-03-15)
---------------------------
* Fixed: Drop max_tokens from search_by_llm, bump alea-llm-client>=0.3.3

Version 0.3.2 (2026-03-15)
---------------------------
* Fixed: Bump alea-llm-client>=0.3.2 for model-aware get_llm_kwargs

Version 0.3.1 (2026-03-15)
---------------------------
* Added effort/tier params to FOLIO constructor for LLM search configuration
* Updated LLM defaults

Version 0.3.0 (2026-03-15)
---------------------------
* Added `FOLIO.query()` method for structured concept queries with composable text and structural filters
* Added `FOLIO.query_properties()` method for structured property queries with domain/range/inverse filters
* Both methods support four match modes: substring (default), exact, regex, and fuzzy
* Query filters include: label, definition, alt_label, example, any_text, branch, parent_iri, has_children, deprecated, country
* Property query filters include: label, definition, domain_iri, range_iri, has_inverse

Version 0.2.1 (2026-03-15)
---------------------------
* Fixed: Index preferred_label (skos:prefLabel) for search — prefLabels are now included in search indices
* Added PyPI publish workflow for automated releases via GitHub

Version 0.2.0 (2024-04-17)
---------------------------
* Added support for OWL Object Properties, enabling semantic relationship exploration
* Added methods to search and filter by property types, domains, and ranges
* Added functionality to find connections between entities using labeled relationships
* Improved handling of rdfs:seeAlso relationships, including those defined via owl:Restriction
* Added new examples demonstrating property usage and semantic connections

Version 0.1.5 (2024-11-08)
---------------------------
* Adding support for LLM-backed (decoder) search, e.g., via OpenAI, Anthropic, VLLM, Together

Version 0.1.4 (2024-09-04)
---------------------------
* Add prefix search for typeahead/search bars (with optional trie-based search)
* Enhanced sort order for _basic_search (search_by_label, search_by_definition)


Version 0.1.3 (2024-09-03)
---------------------------
* Separate rapidfuzz dependency into optional [search] extra


Version 0.1.2 (2024-09-02)
---------------------------
* Added JSON-LD serialization support
* Adding shorthand namespace support (e.g., folio:R09...)
* Fixed dc:description type conversion (Element -> str)


Version 0.1.1 (2024-09-01)
---------------------------
* Fix nested f-string formatting issue with older Python versions

Version 0.1.0 (2024-09-01)
---------------------------
* First release of the FOLIO Python library.
