---
title: Refresh Object Property Indexes - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Refresh Object Property Indexes - Plan

## Goal Capsule

- **Objective** Give callers the current OWL object properties after every successful `FOLIO.refresh()`.
- **Means** Rebuild property state through the existing refresh path (KTD1).
- **Authority and finish** Follow the worker task and repository instructions. Stop if upstream already contains the fix. The worker commits locally and hands verification evidence to the orchestrator.

## Product Contract

### Problem Frame

`refresh()` clears class state and triples, then reparses the ontology. The property parser appends to the existing list, so removed properties and old labels remain accessible and subsequent refreshes add duplicate entries.

### Requirements

- R1. After each successful refresh, property enumeration and lookups by IRI and label reflect the replacement OWL.
- R2. Classes, named individuals, and other metadata continue through their existing parsing paths.

## Planning Contract

- KTD1. Clear the property list and both property indexes in the existing `refresh()` reset block. The parser already populates all three together. This confines the behavioral change to refresh and follows the class reset lifecycle.

## Implementation Units

### U1. Rebuild property state during refresh

- **Requirements** R1 and R2.
- **Files** `folio/graph.py` and `tests/test_parser_node_types.py`.
- **Execution note** Add and run the regression before changing the reset.
- **Approach** Follow KTD1 and reuse the `local_graph` fixture in `tests/conftest.py` to supply the replacement OWL.
- **Test scenarios** Start with two properties. Remove one, rename the other at its original IRI, and add a third IRI. After two refreshes with the replacement, assert the exact current property list, both current IRI and label lookups, and empty results for the removed IRI and obsolete labels.
- **Verification** Run the focused regression, the parser and prefix tests, and the repository gates below.

## Verification Contract

Run `pytest -q --no-cov -p no:cacheprovider tests/test_parser_node_types.py tests/test_prefix_ranking.py` and the documented `pytest tests/` suite with the installed environment. Compare any failures with the base under matching conditions. Run Ruff lint and format checks and the `ty check folio/` gate from `CLAUDE.md`.

## Definition of Done

The new regression fails before the fix and passes afterward, the existing offline parser tests pass, and any full-suite environmental limitations are documented. Commit the plan, test, and fix by explicit path and leave the worker report untracked.
