---
title: Keep the expansion cache clear after a reset
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Keep the expansion cache clear after a reset

## Goal Capsule

Make `QueryExpander.clear()` the boundary for which lookups can update shared expansion state. Deliver the fix and regression tests as local commits on the assigned branch.

## Product Contract

### Summary

A lookup started after a clear can start a fresh LLM call for the same query. Existing callers can still receive the outcome from their original call.

### Problem Frame

In `folio/expansion.py` on `origin/main` at `feba4a0`, `clear()` resets the LRU and breaker while leaving pending calls registered. Those calls can subsequently update both.

### Requirements

- R1. Detach pending calls when clearing the LRU and breaker. Allow existing callers to receive their own outcome.
- R2. Prevent any detached call from publishing to the LRU or breaker or removing a newer pending call.
- R3. Preserve coalescing for active calls within an event loop.

## Planning Contract

### Key Technical Decisions

- KTD1. Use the registered future's identity to decide whether a completion still owns its pending entry. Serialize registration, clear, publication, and removal under the existing state lock so an obsolete completion cannot modify shared state. Existing callers retain their references to the detached future.

## Implementation Units

### U1. Reproduce the clear race with event barriers

- **Goal** Cover R1 and R2 using the focused expander tests in `tests/test_expansion.py`.
- **Approach** Start an old call and wait for its fake provider to enter. Clear, finish a fresh call for the same normalized query, then release the old provider and check both caller outcomes and the retained cache entry.
- **Test scenarios** A late success must preserve the fresh cached result and any breaker opened by fresh failures. A late failure must leave the reset breaker closed.
- **Verification** Run the focused selection against the unchanged implementation and observe failures caused by the old behavior.

### U2. Detach pending calls and guard their publication

- **Goal** Satisfy R1 through R3 in `folio/expansion.py`.
- **Dependencies** U1.
- **Approach** Apply KTD1. Keep asynchronous waits outside the lock and preserve outcome delivery to the original future, including when its owner is cancelled.
- **Verification** The new cases and the existing coalescing, timeout, LRU, and breaker cases pass together.

## Verification Contract

Run the focused `expander` pytest selection from `tests/test_expansion.py` using the installed main-checkout interpreter and this worktree on `PYTHONPATH`. Run the repository's Ruff and ty gates without installing packages. CI owns the full pytest suite.

## Definition of Done

Commit the plan and tested fix by explicit path with the requested trailer. Record the base failures, local results, and orchestrator actions in the untracked worker report.
