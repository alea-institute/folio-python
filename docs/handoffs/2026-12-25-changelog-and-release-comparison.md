# Handoff: changelog and comparison with 0.4.2

There is no private companion to this file. It follows `2026-12-25-review-87-97.md`.

## State on 2026-12-25

Four pull requests are open against `main`:

| PR | Change |
| --- | --- |
| #105 | The test that times the event loop starts from a collected heap, which repairs CI on `main` |
| #102 | Threads that read a graph during `refresh()` see one ontology |
| #103 | Loading builds the prefix ranking table from location links alone |
| #104 | Changelog since 0.4.2, corrected docstrings, and this file |

**Merge #105 first.** CI on `main` has failed in one test since #94: a garbage collection of about 100 ms moved into the time that the test measures. #102 and #104 fail for the same reason until they run against a `main` with #105.

Then #102 and #103 merge in either order. Merge #104 last: its changelog describes the others. If one of them does not merge, delete its line.

## How the comparison ran

- A wheel built from `main` and the published 0.4.2 wheel each went into clean environments: Python 3.10 without extras, 3.12 with `[search]`, and 3.13 with `[search,kaos]`.
- One script used only the public API on the published ontology: load, look up, search, traverse, query, serialize every class, and refresh. Every difference in its results traces to a merged change.
- Processes shared one cache folder while others refreshed it, and with truncated, empty, zero-filled, non-UTF-8, and web-page cache files. Every process loaded all 18,323 classes. Caches from 0.4.2 and `main` interchange.

## What the changelog corrects

- 0.4.2 shipped on 2026-11-09 without its own heading, so its entries stood under "Unreleased". They now have one.
- Entries now compare with 0.4.2, not with intermediate commits that no one could install.

## Limits that remain

1. Loading from the cache takes about 0.1 to 0.2 s longer than in 0.4.2, even with #103.
2. `parse_owl()` on a loaded graph changes it in place, so other threads can see part of the new ontology. `refresh()` does not have this limit.
3. With a graph in memory, a full garbage collection stops every thread for about 100 ms, as in 0.4.2. A server can call `gc.collect()` and `gc.freeze()` after loading.
4. `FOLIO()` without an API key logs a full traceback and continues, as 0.4.2 does.

## Questions for the owner

1. **"Book" with `kaos-nlp-core`:** a definition search returns "Open Book Account" first there, and "Book" first with RapidFuzz. Should both backends put the defined term first?
2. The questions about short labels, `preferred_label`, and unknown match modes in `2026-12-25-search-speed-order-and-lookups.md` still stand.

## Constraints

- No merges, releases, version changes, or force-pushes from the cloud lane.

## Next step

Merge #105, rerun CI on the others, then merge #102, #103, and #104. The version stays 0.4.2 until the owner decides on a release.
