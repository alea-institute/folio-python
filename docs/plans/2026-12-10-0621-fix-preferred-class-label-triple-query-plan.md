---
title: Include Preferred Class Labels in Triple Queries
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Include Preferred Class Labels in Triple Queries

## Goal Capsule

Callers can retrieve a class’s preferred label through the public triple predicate lookup after loading RDF/XML. Follow the existing object-property pattern and deliver the verified change in a local commit.

## Product Contract

### Problem Frame

At `170ad95`, the class parser stores the text of `skos:prefLabel` on the class model but omits the annotation from the triple snapshot. The object-property parser records both.

### Requirements

- R1. `get_triples_by_predicate("skos:prefLabel")` returns the class IRI, predicate, and preferred label text from RDF/XML.
- R2. The class model retains its preferred label and callers can still retrieve the class by its alternate label.

## Planning Contract

### Key Technical Decisions

- KTD1. Append the class triple in the existing `skos:prefLabel` branch in `folio/graph.py`, alongside the model assignment. The normal parse lifecycle builds the snapshot consumed by predicate queries from those triples.

## Implementation Units

### U1. Record the class preferred-label triple

**Requirements** R1 and R2.

**Files** `tests/test_parser_node_types.py` and `folio/graph.py`.

**Approach** Add a test first using `local_graph` and an RDF/XML class with distinct `rdfs:label`, `skos:prefLabel`, and `skos:altLabel` values. Confirm the model and alternate-label lookup succeed and the preferred predicate lookup fails. Apply KTD1 and rerun the test.

## Verification Contract

Run the parser and search reconciliation tests and related tests that cover the graph module serially. Use the main checkout’s installed interpreter with `python -m pytest`, put the checkout under test on `PYTHONPATH`, and confirm `folio.graph.__file__` resolves there. Compare any failures with the unchanged base. Run the repository’s Ruff lint and format checks and `ty check folio/`. The host orchestrator runs the documented full suite under the worker’s focused-test constraint.

## Definition of Done

The new regression fails before the fix and passes afterward. The plan, test, and fix are committed locally, and the untracked worker report records the checks and remaining host gates.
