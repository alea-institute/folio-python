---
title: Return All GitHub Branches - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Return All GitHub Branches - Plan

## Goal Capsule

- **Objective** — Callers can retrieve every branch in the selected GitHub repository in API order.
- **Means** — Use GitHub's pagination links with the configured repository endpoint (KTD1).
- **Delivery** — Follow the worker task and repository instructions. The worker commits locally and the orchestrator runs the full test suite.

## Product Contract

### Summary

Extend `FOLIO.list_branches()` to collect the branch names from every page.

### Problem Frame

At base commit `c090e32`, the method returns names from one GitHub response. Repositories with more than one page produce incomplete branch lists.

### Requirements

- R1. Return a list of branch names in API order, continuing until the response has no next page.
- R2. Use the configured repository endpoint and existing headers on every request.
- R3. Raise the existing repository-specific `RuntimeError` with its HTTP status error as the cause when any page returns an HTTP error.

## Planning Contract

### Key Technical Decisions

- KTD1. Read `rel="next"` from HTTPX's parsed links and copy its query onto the configured endpoint. GitHub's link can use a repository ID path. [GitHub REST API pagination](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api)

## Implementation Units

### U1. Follow branch page links

**Goal** — Collect the complete list through the existing branch-list method.

**Requirements** — R1–R3.

**Files** — `folio/graph.py`, `tests/test_list_branches_auth.py`.

**Approach** — Use the existing client context and status handling for the loop in KTD1. Accumulate names after each successful status check.

**Execution note** — Add the offline regression cases first. The existing HTTPX send stub tests requests and response handling without hitting GitHub.

**Test scenarios**

- A next link with a repository ID path leads to a second request with the configured endpoint and original headers. A final response with only a previous link ends the loop, and names retain their API order.
- An empty initial response without a next link returns an empty list after one request.
- A later HTTP error raises the existing `RuntimeError` with the later response's `HTTPStatusError` as its cause.

## Verification Contract

Run the branch-list tests serially without conftest, using the existing interpreter and worktree imports. Run the lint, format, and type checks documented in `CLAUDE.md`. The orchestrator runs the full pytest suite.

## Definition of Done

The pagination regressions and existing authentication cases pass offline. The local commits and worker report record the checks and any remaining gates.
