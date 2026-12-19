---
title: Respect Explicit OWL Deprecation Booleans - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
---

# Respect Explicit OWL Deprecation Booleans - Plan

## Goal Capsule

Classes explicitly marked active in OWL appear in default FOLIO queries. Honor the parsed deprecation flag in both the class record and the emitted triple (KTD1). Work in the assigned checkout, commit locally, and hand verification and publication back to the orchestrator. If the fix already exists on main, stop with evidence.

## Product Contract

### Summary

Honor the boolean value of an explicit class deprecation annotation and preserve the historical fallback for legacy annotations.

### Problem Frame

At `17cdc58`, the class parser sets `deprecated=True` and emits a `true` triple whenever the annotation is present. As a result, the default class query drops classes explicitly marked `false` or `0`.

### Requirements

- R1. Parse `true` and `1` as true and `false` and `0` as false. Empty and unrecognized annotations still mean true.
- R2. Emit the corresponding lowercase `true` or `false` triple value.
- R3. Default `query()` includes explicitly false classes and excludes true classes. `query(deprecated=True)` includes both.

## Planning Contract

- KTD1. Strip whitespace from the annotation text and treat only the XML false literals as false. Use the resulting flag to emit the existing string-valued triple. The existing query predicate already consumes that flag.

## Implementation Units

### U1. Reproduce and fix class deprecation parsing

Covers R1 through R3. Edit `tests/test_parser_node_types.py` and `folio/graph.py`.

Use the `local_graph` fixture to load typed annotations with all four XML boolean forms, a whitespace-padded false value, an empty annotation, and an unrecognized value. Check class flags, triples, and both public query modes. Run the regression against the existing parser before implementing KTD1, then rerun the parser test module.

## Verification Contract

Run `python -m pytest -q -p no:cacheprovider tests/test_parser_node_types.py` and the documented full suite `python -m pytest -p no:cacheprovider tests/` with the main checkout's installed interpreter and this worktree on `PYTHONPATH`. Compare offline failures with the unchanged base. Run the documented deterministic coverage, Ruff, and ty gates with the available tools. Record exact commands and outcomes in the worker report.

## Definition of Done

The focused tests pass, the full-suite failures have a base comparison, and the plan and fix are committed locally. The untracked worker report records the evidence and any remaining host gates.
