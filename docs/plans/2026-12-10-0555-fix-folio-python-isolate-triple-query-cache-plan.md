---
title: Isolate FOLIO Triple Query Results - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Isolate FOLIO Triple Query Results - Plan

## Goal Capsule

Callers can edit the list from any triple accessor without affecting subsequent reads. Deliver the plan and fix as local commits on the assigned branch for orchestrator review.

## Product Contract

### Problem Frame

At `origin/main` commit `64060d5`, the process-wide cache in `folio/graph.py` returns its mutable list directly and keeps the input triple snapshot in the cache key.

### Requirements

- R1. Return a fresh `List[Tuple[str, str, str]]` from each subject, predicate, and object accessor, preserving exact matching and triple order.
- R2. Keep query results isolated across graphs and keep historical query keys and snapshots out of unbounded process-wide storage.
- R3. Document the list ownership contract in all three accessor docstrings and exercise it with the existing offline ontology fixture.

## Planning Contract

- KTD1. Give each immutable triple snapshot a bounded cache keyed by field and value. The cache stores matching tuples and each accessor copies them into its own list. Replacing the snapshot replaces its cache. Repeat lookups avoid rescanning the graph or hashing the entire snapshot.

## Implementation Units

### U1. Isolate triple accessor results

Use `tests/test_structured_query_examples.py` and `folio/graph.py` to cover R1–R3 through KTD1. Write the fixture tests first and reproduce the corruption before changing the helper.

- For each accessor, use a query with multiple matches, clear its returned list, and check repeated reads against the original order.
- Append to each accessor's empty result and verify that a repeat lookup returns a fresh empty list.
- Construct another graph from the same synthetic ontology and verify its results stay intact after modifying a result from the first graph.
- Refresh the graph from a modified synthetic ontology and repeat an earlier lookup to verify it uses the new snapshot.

## Verification Contract

Run `python -m pytest tests/test_structured_query_examples.py` with the existing environment and the assigned worktree on the import path. Before each commit, run the full `python -m pytest tests/` suite and the documented Ruff and ty checks with the installed tools. Run the deterministic coverage selection from `CONTRIBUTING.md` and compare full-suite failures against the untouched base.

## Definition of Done

The focused cases reproduce the defect and pass after the fix. The plan and the fix are committed by explicit file path with the requested trailer. The worker report records exact commands, counts, exit statuses, and remaining host verification.
