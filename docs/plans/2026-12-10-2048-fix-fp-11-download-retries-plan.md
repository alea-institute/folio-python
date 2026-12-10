---
title: Fix fp-11 ontology download and CI flakes
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Fix fp-11 ontology download and CI flakes

## Goal Capsule

- A brief network interruption during an ontology download can recover automatically. A failed CI platform still leaves sibling platform results available for diagnosis.
- Implement bounded download retries and set the CI matrix cancellation policy (KTD1 and KTD2).
- The owner-approved fp-11 assignment governs scope and worker handoff. `CLAUDE.md` and `CONTRIBUTING.md` govern repository checks. The orchestrator owns publication as one PR to `main` after verification.

---

## Product Contract

### Summary

Make both FOLIO download paths tolerate transient transport failures and allow all entries in the public repository’s CI platform matrix to complete independently.

### Problem Frame

At `origin/main` commit `c2e07b2`, both ontology loaders call HTTPX once per download. The branch-list authentication fix in `45d2010` addresses a different endpoint. `.github/workflows/hygiene.yml` already disables fail-fast for its Python matrix, while `.github/workflows/CI.yml` uses the default fail-fast policy for its platform matrix.

### Requirements

- R1. Retry transient transport failures for ontology downloads from GitHub and a custom HTTP URL, with a fixed limit and the final transport error visible to the caller.
- R2. Preserve response text, redirect policy, HTTP status error wrapping, and cache lookup and save semantics.
- R3. Let sibling jobs in the existing CI platform matrix complete after a failure while retaining the failed job’s failure result.
- R4. Run the documented full suite and required code checks before each commit. Record offline evidence and any live-verification gaps in the worker report.

### Scope Boundaries

The code change covers ontology GETs and the existing CI platform matrix. Branch listing, dependencies, workflow triggers, and matrix entries are outside fp-11. Cache hits continue through the existing load path.

---

## Planning Contract

### Key Technical Decisions

- KTD1. Reuse the existing HTTPX client per download and share one private GET helper. Allow three total attempts on `TimeoutException`, `NetworkError`, or `RemoteProtocolError`, pausing 0.25 and 0.5 seconds between attempts. These cover common temporary connection and read failures, including dropped connections. Keep HTTP status handling in the loaders so a server response follows the current error path. Preserve the final HTTPX exception on exhaustion.
- KTD2. Set `strategy.fail-fast` to `false` on the `linux` job in `CI.yml`, matching the existing hygiene matrix. Individual jobs still report their real status.

### Assumptions

The checked-out `origin/main` is the worker’s baseline. The public repository designation permits modifying the existing workflow. The worker can verify the workflow definition locally and the orchestrator can observe a hosted run after publication.

---

## Implementation Units

### U1. Retry transient ontology download failures

**Goal and requirements** Recover on transient failures and preserve the caller contract (R1, R2).

**Files** `folio/graph.py`, `tests/test_ontology_download.py`.

**Approach** Use the helper from `load_owl_github` and `load_owl_http` (KTD1). Use HTTPX mock transport and patch the delay for deterministic tests.

**Test scenarios**

- Both loaders recover from a connection timeout followed by a read error, then return the successful response text.
- Both loaders propagate the final transport exception after three failed attempts and exactly two delays.
- Both loaders wrap a 404 in the existing contextual `RuntimeError` after one request.
- The custom HTTP loader still follows a redirect to the ontology.

### U2. Keep CI platform jobs independent

**Goal and requirements** Keep the sibling matrix jobs running if one fails (R3). This unit can land independently of U1.

**File** `.github/workflows/CI.yml`.

**Approach and verification** Apply KTD2, then check the parsed setting and confirm the rest of the matrix and job definition matches the baseline. Hosted matrix behavior is verified by the orchestrator after publication.

---

## Verification Contract

Follow the full `tests/` command in `CLAUDE.md` and the isolated core setup and deterministic coverage gate in `CONTRIBUTING.md`. Run the Ruff lint and format gates and the ty check before each commit. Report live public ontology or branch API failures separately from regressions, with exact commands, test counts, and exit statuses.

## Definition of Done

Both loaders pass the focused retry scenarios, and the workflow definition has the matrix cancellation policy in KTD2. The local commits contain the approved changes and this plan. The untracked worker report identifies the commits and any gates the orchestrator must rerun.
