---
title: Apply fuzzy label limits to distinct FOLIO classes
type: fix
date: 2026-12-10
product_contract_source: ce-plan-bootstrap
---

## Goal Capsule

Return up to the requested number of distinct classes from RapidFuzz label search. Use bounded label hits and only refill when duplicate class hits leave a result slot open. Deliver the plan and fix as local commits in the assigned worktree.

## Problem Frame

GitHub `main` at `f222100` still passes the class limit to RapidFuzz as a label limit. A label can resolve to multiple classes and one class can match multiple labels. The existing inner-loop break can overrun the limit, and repeated aliases can leave the result list short.

## Product Contract

- R1. Cap the final list by distinct class IRI. A zero limit returns an empty list.
- R2. Let aliases contribute their best matching scores and fill remaining slots from the next scored classes. Preserve RapidFuzz scoring, label tie ordering, and class order within a shared label. Honor primary-only lookups.
- R3. Keep scored label batches bounded by the requested limit and force RapidFuzz in the provider-free regression tests.

## Implementation Units

### U1. Limit distinct RapidFuzz results

**Requirements** R1–R3
**Files** `folio/graph.py`, `tests/test_search_reconciliation.py`
**Dependencies** Existing RapidFuzz, MARISA, and synthetic OWL fixture.

Use `_basic_search` for bounded hits and `get_by_label` for existing primary and alternative label precedence. Start with the original label window. If it leaves open slots, filter choices to labels that can still contribute a distinct class and search for the remaining slots. Preserve score and text-length ordering across batches. Stop once the class limit is reached or the choices are exhausted.

Write the synthetic OWL tests first and verify the defects on the original implementation.

- A shared highest-ranked label fills two slots in class order, even when a lower-ranked label belongs to a third class.
- Multiple top aliases of one class leave room for the next scored class. Verify the exact-match score, class uniqueness, and primary-only order.
- The RapidFuzz path returns an empty list at a zero limit.

## Verification Contract

Run the reconciliation and optional-search files and the full test suite with the installed interpreter. Compare full-suite failures with the unchanged base. Run the documented lint, format, and type checks with the available offline tools. Keep the worker report untracked with test counts, exit statuses, and any remaining host gates.

## Definition of Done

The regression tests reproduce both limit defects on the base and pass after the fix. The scored batches stay bounded. Both commits are local, explicitly scoped by path, and carry the requested trailer.
