---
title: Respect Nonpositive Structured Query Limits - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
---

# Respect Nonpositive Structured Query Limits - Plan

## Goal Capsule

Callers can pass zero or a negative limit to a structured query or recipe to request no results. Follow the assigned worktree and repository instructions. Commit locally for the orchestrator to review and publish.

## Product Contract

### Summary

Apply the same limit behavior to class queries, property queries, and the recipes that compose them.

### Problem Frame

At `bc01c81`, both structured query methods append a match before checking the limit. A request for zero results can therefore return a match.

### Requirements

- R1. `query()` and `query_properties()` return an empty list for zero or negative limits before processing filters or scanning the graph.
- R2. A positive limit returns up to that many matches in stored iteration order.
- R3. Any of the composition recipe's three limits can independently produce an empty result. Document the boundary in the query parameter docs, recipe docstrings, and README.

## Planning Contract

- KTD1. Put the guard at the start of each query. The recipes already forward their limits to those methods, so they inherit the behavior without a second check.

## Implementation Units

### U1. Cover and fix query limits

Requirements R1 and R2. Files `tests/test_structured_query_examples.py` and `folio/graph.py`.

Add fixture tests first for zero, negative, and positive limits. Verify the positive result is the first of multiple matches and that nonpositive limits bypass traversal, normalization, and iteration. Observe the new failures before adding the guards and documenting the parameters. Verify with the structured-query example suite.

### U2. Verify independent recipe limits and update the examples

Requirements R2 and R3. Files `tests/test_structured_query_examples.py`, `examples/structured_queries.py`, and `README.md`. Ship with U1.

Add zero and negative cases for each composition limit before the fix, leaving the other limits positive. Retain the positive limits suite to verify truncation across the three inputs. Update the recipe and README wording, then rerun the structured-query example suite.

## Verification Contract

Use the main checkout's installed interpreter with the assigned worktree on `PYTHONPATH`. Run `python -m pytest tests/test_structured_query_examples.py` for acceptance and `python -m pytest tests/` before each commit. Compare any full-suite failures against the assigned base. Run the repository Ruff lint, Ruff format, and ty gates with the installed tools.

## Definition of Done

The focused suite passes, full-suite results and baseline differences are recorded, and the committed diff contains the plan, regression coverage, guards, and documentation.
