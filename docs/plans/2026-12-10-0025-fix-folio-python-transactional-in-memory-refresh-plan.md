---
title: Preserve the live FOLIO graph when refresh fails
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

## Goal Capsule

Keep a FOLIO instance queryable after refresh raises and let that same instance pick up the replacement ontology on a later successful refresh. Build and verify the fix locally on the assigned branch. The orchestrator owns integration and delivery.

## Product Contract

### Problem Frame

On the assigned base `64060d5c0` and GitHub main `61da1be7c`, `FOLIO.refresh()` clears the live ontology before attempting to load or parse OWL. A failed refresh can leave metadata, queries and search indexes out of sync.

### Requirements

- R1. Propagate load and parse errors while keeping the last successful graph queryable.
- R2. Publish the replacement graph and its derived indexes after a successful parse. Class, prefix, property and triple queries must reflect the replacement, and graph-dependent optional search caches must start empty.
- R3. Keep the current uncached refresh load, source settings, and LLM configuration. Scope the change to in-memory refresh behavior.

## Planning Contract

Reuse the existing mutation-oriented parser on a candidate with freshly initialized ontology state. Share the state initialization with construction so it covers the XML parser and tree, metadata, graph collections, derived indexes, and caches. Publish only the candidate's ontology fields to the live object after parsing and index construction complete.

## Implementation Units

### U1. Verify and implement transactional refresh

**Requirements** R1–R3

**Files** `tests/test_refresh_transaction.py`, `folio/graph.py`

Add the regression before changing the implementation. Use stubbed downloads and two synthetic OWL graphs with different metadata, classes, property labels and relationships. Exercise load failure, invalid XML and an exception during index construction. Warm prefix and triple lookups and seed the optional caches with a sentinel. Verify old results and cache state after failure, then verify the replacement results and disappearance of old results after retrying on the same object.

## Verification Contract

Use the installed environment read-only, importing from the assigned worktree. Run the refresh regression against the original implementation, then run the acceptance files and the documented full suite. Compare any full-suite failures against the assigned base. Run repository lint, format and type checks before each commit.

## Definition of Done

The offline acceptance tests pass. The plan and implementation are committed by explicit path and the untracked worker report records test counts, baseline failures and the integration handoff.
