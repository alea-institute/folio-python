# Defect sweep handoff: folio-python (cloud lane)

There is no private companion to this file.

## State on 2026-12-25

- Fourteen pull requests are open, one per cause. None is merged.
- Each head passed `ruff`, `ruff format`, and `ty`. In each full test run, only four tests failed: `test_list_branches`, `test_load_owl`, `test_load_owl_http`, and `test_load_owl_nocache`. The sandbox blocks their downloads.
- All fourteen, with #67 and #68, merge without conflicts in the order below. The combined tree passed the same checks: 632 passed, the same 4 failed, 3 skipped, and all 12 benchmarks passed.
- #68 was reviewed at `68bf0d1`: ready to merge. Ten of its 21 tests fail on `main`; all 21 pass on its head.

## Merge order

1. #68
2. #67
3. #69 `6bbac10`: fix: replace a damaged ontology cache entry instead of failing
4. #70 `7ce7b7c`: fix: load the ontology when the cache folder is unusable
5. #71 `7d7111f`: fix: cache the refreshed ontology
6. #72 `7367fde`: fix: keep linked sources and textual isDefinedBy values
7. #73 `8c126fc`: fix: export each label once, in its own role, in JSON-LD
8. #74 `bb41d81`: fix: order tied definition matches by similarity
9. #75 `25915a8`: fix: match composed and decomposed accents in fuzzy and prefix search
10. #76 `afd2a84`: fix: return no classes for queries that match nothing
11. #77 `de4b8fb`: fix: keep combining marks inside words in kaos search
12. #78 `cab7d31`: fix: return no hits from expanded search for nonpositive limits
13. #79 `1575c17`: fix: accept a FOLIOTypes member as a query branch
14. #80 `df89869`: fix: keep LLM search results inside the search set
15. #81 `8e35669`: docs: make the LLM search example run with one provider key
16. #82 `3936374`: chore: refresh locked dependencies

The order avoids conflicts; no pull request needs another one to work.

## Open questions for the owner

1. **Cache file permissions.** #67's handoff asks whether to keep mode `0600`. This sweep changed nothing there.
2. **Annotations with several values.** The model keeps one value per class. The published ontology therefore loses extra definitions (87 classes), sources (31 links), preferred labels (26 classes), and identifiers (15 classes) on load. Keeping them means changing public fields.
3. **Language tags.** 105 alternative labels lose their tag because `translations` holds one label per language. Tags on definitions, preferred labels, and examples are not stored at all.
4. **Restrictions.** Nested `subClassOf` restrictions other than `seeAlso` are not modelled or exported.
5. **Ruff 0.17.** Its larger default rule set reports 342 findings. Choose the rules before upgrading.

## Known and unfixed

- `list_branches()` does not retry failed requests.
- Threads that read during `refresh()` can see old and new state together.
- `query()` returns nothing for an unknown `match_mode` instead of raising.
- Without the kaos backend, `Québec` does not match `Quebec` exactly.
- Search time grows with query length. An 8,000-character label query took 15.6 seconds with RapidFuzz and 4.2 seconds with kaos.
- `benchmarks/search_eval` ran to completion. The query-expansion evaluation did not finish within 100 seconds.

## Constraints

- No merges, releases, version changes, or force-pushes from the cloud lane.
- `CHANGES.md` has no entries for these pull requests, which keeps them free of conflicts.

## Next step

Review and merge in the order above, then add the `CHANGES.md` entries in one commit.
