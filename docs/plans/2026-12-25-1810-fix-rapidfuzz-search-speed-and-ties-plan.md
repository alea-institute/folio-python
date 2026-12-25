---
title: Restore RapidFuzz search speed and rank tied definitions by phrase
type: fix
date: 2026-12-25
---

## Goal Capsule

Keep the results of #74 and #84, and win back the time they cost. Then improve the order of definitions that still tie. Three pull requests, one per cause, each branched from the one before.

## Problem Frame

- #84 composes the accents of every label and definition on each call, so a repeated search pays for the whole ontology again.
- #74 orders tied definitions by similarity. Any shared word scores 100, so most queries compare thousands of whole texts, even for one result.
- When every query word occurs in several definitions, they tie on similarity too, and the shortest text wins. "Book" returns "Copyright Clause" first.

## Product Contract

- R1. A search returns the same classes, scores, and order as before, except where R4 applies.
- R2. A change to a label or definition reaches the next search, as it does today.
- R3. Memory grows with the ontology, never with the number of distinct queries.
- R4. A new order for tied definitions ships only if real labels rank better overall and the labelled queries do not rank worse.

## Implementation Units

### U1. Compose the searched text once

**Files** `folio/fuzzy_search.py` (new), `folio/graph.py`, `tests/test_fuzzy_cache_memory.py`

`FuzzyCorpus` is a tuple of composed texts that remembers its source texts. A graph keeps one per kind of text and rebuilds it when the source texts differ.

### U2. Skip definitions that cannot reach the page

**Files** `folio/fuzzy_search.py`, `folio/graph.py`, `tests/test_definition_ties.py`

The corpus indexes its words on first use. A shared word fixes the score at 100, so the index replaces the first scan. The lengths of the shared words give each definition an upper bound for its similarity, and the search compares definitions from the highest bound down until none can still enter the page. Queries that share a word with fewer definitions than the limit keep the full scan.

### U3. Rank tied definitions by how they use the query phrase

**Files** `folio/fuzzy_search.py`, `tests/test_definition_ties.py`, `tests/test_folio.py`

Definitions usually open with the term they define. Among equal similarities, a definition of the query itself ("A book is ...") wins, then the earliest use of the whole query phrase, then the shortest text.

## Verification Contract

Compare U1 and U2 with `main` on the published ontology: same results for labelled queries, sampled labels, and definition excerpts, at limits 1 and 10. Measure U3 on sampled labels, one-word labels, excerpts, and the labelled queries. Run ruff, ty, the full suite, and the benchmarks on each head.

## Definition of Done

Each regression test fails on the branch below it. Each pull request states its measurements and the pull request it depends on.
