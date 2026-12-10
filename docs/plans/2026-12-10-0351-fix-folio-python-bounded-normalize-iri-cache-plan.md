---
title: Bound the FOLIO IRI Normalization Cache
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Bound the FOLIO IRI Normalization Cache

## Goal Capsule

Bound the number of IRI normalization entries retained by a long-running FOLIO process while keeping repeat lookups cached. Deliver a focused fix and test as local commits on the assigned branch.

## Product Contract

### Problem Frame

`FOLIO.normalize_iri` uses unbounded `@cache` on `origin/main` at `17b9886`. Item and property lookups use this static method, so each distinct input can add a process-wide entry.

### Requirements

- R1. Apply a finite bound to the process-wide normalization cache and retain cache hits for repeated inputs.
- R2. Preserve normalization of bare FOLIO identifiers, FOLIO URLs and prefixes, legacy SOLI and LMSS forms, and foreign IRIs.
- R3. Prove eviction and normalization after turnover using synthetic identifiers and a test that clears the cache before and after execution without loading an ontology.

## Planning Contract

- KTD1. Use the same `lru_cache` and 128-entry limit as the existing query caches in `folio/graph.py`. The static method keeps its existing normalization logic.

## Implementation Units

### U1. Bound normalization entries and verify turnover

Write `tests/test_normalize_iri_cache.py` first. Read the configured capacity from `cache_info`, assert it is positive and finite, and exceed it with unique inputs. Verify that the size stays at capacity, that the oldest input misses when called again, and that a repeat hits. Check representative forms after turnover and clear the shared cache in a `finally` block. Confirm the test fails against the unbounded base, then update the decorator in `folio/graph.py` and rerun it.

## Verification Contract

Run the focused test with `--noconftest`, using the existing main-checkout interpreter with this worktree on `PYTHONPATH`. Run the full documented suite, the deterministic coverage selection, and the Ruff and ty checks before each commit. Match any failures against the base under the same offline conditions and record the exact commands and results in the worker report.

## Definition of Done

The focused test fails against the unbounded decorator and passes with the bound. The plan and fix are committed by explicit path with the requested trailer, and the untracked worker report records any verification the orchestrator still needs to run.
