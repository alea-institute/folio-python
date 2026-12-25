# Drain handoff: search, export, and cache fixes

## State on 2026-12-25

- **Thirteen fix PRs are open against `main`, #54 to #66.** The PR that adds this file is the fourteenth.
- **They merge together.** A trial merge of #54 to #66 in the order below, then this PR, had no conflicts. Lint, format, and types passed, and the full suite failed only the four sandbox tests listed under Constraints. An earlier run beside other suites also failed one timing test, `test_kaos_search_does_not_block_event_loop`; its stall times match `main`.
- **The 2026-12-10 plans all shipped.** `main` contains every `session/1210-*` branch, including `session/1210-fp-11` (merged as #37).

## Suggested merge order

| Order | PR | Change |
| --- | --- | --- |
| 1 | #54 | Isolate prefix-search results from the shared cache |
| 2 | #55 | Return each label match once; honour `include_hidden_labels` |
| 3 | #56 | Export every class field, and each label once, in RDF/XML |
| 4 | #57 | Return no search results for nonpositive limits |
| 5 | #58 | Return multi-branch classes once from parallel LLM search |
| 6 | #64 | Keep other optional features when one package fails to import |
| 7 | #59 | Parse ontologies that declare an XML encoding |
| 8 | #60 | Stop rewriting the ontology cache on every hit |
| 9 | #62 | Honour `use_cache` when loading a configuration file |
| 10 | #65 | Emit a valid JSON-LD context |
| 11 | #63 | Share the searched text across cached fuzzy searches |
| 12 | #61 | Index triple queries |
| 13 | #66 | Skip malformed items in LLM search results |

Overlaps: most touch `folio/graph.py`; #56 and #65 share `folio/models.py`; #58 and #66 share `tests/test_llm_search.py`.

## Not built, most valuable first

1. `refresh()` never updates the disk cache, so the next process loads the older ontology.
2. Fields that hold one value keep only the last of several source values: definition (87 classes), source (42), preferred label (26), `isDefinedBy` (18), and identifier (15). A fix changes the model.
3. `query(branch=FOLIOTypes.X)` raises `AttributeError`, and an unknown `match_mode` returns nothing instead of an error.
4. `search_by_llm()` accepts IRIs outside its `search_set`.
5. Triple queries do not accept short IRIs, although class lookups do.
6. JSON-LD `skos:altLabel` lists translations both tagged and untagged. Existing tests pin that list.

## Question for the owner

Since #39, cache files are readable only by the user who wrote them (mode 0600). Should other users who share a cache directory be able to read them again? Recommendation: keep 0600 unless someone relies on a shared cache.

## Constraints

- The cloud sandbox blocks GitHub's API and `github.com` file downloads. Four live tests fail there on `main` too: `test_list_branches`, `test_load_owl`, `test_load_owl_http`, and `test_load_owl_nocache`.
- CI downloads the ontology in every Linux job. The raw file host sometimes answered `503 Backend.max_conn reached`, and one job failed on each of #55, #58, and #66.
- No paid model provider was called. `examples/llm_search.py` and `examples/initialize_client.py` were not run.
- `CHANGES.md` is unchanged in all fourteen PRs.

## Next step

Rerun the failed job on each of #55, #58, and #66, then review and merge in the order above. Add the `CHANGES.md` entries at release time.

To resume, read `docs/handoffs/2026-12-24-drain-search-export-fixes.md`. There is no private companion.
