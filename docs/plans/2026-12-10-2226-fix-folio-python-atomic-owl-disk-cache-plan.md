---
title: Publish the OWL Disk Cache Atomically - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Publish the OWL Disk Cache Atomically - Plan

## Goal Capsule

Publish complete UTF-8 ontology files from `FOLIO.save_cache`. Deliver one local implementation unit with offline verification from the installed development environment.

## Product Contract

At `4c37c47`, `FOLIO.save_cache` opens the public cache file in text write mode. This truncates a working cache entry before the new contents are available.

### Requirements

- R1. Existing HTTP and GitHub cache files remain readable using the current key, source directory, and UTF-8 text format.
- R2. Write and close failures or replacement failures preserve the previous bytes or leave a cache miss when no previous entry existed. The writer removes its staging file and surfaces the error.
- R3. Readers see the complete previous contents up to publication and the complete new contents afterward.

## Planning Contract

### Key Technical Decisions

- KTD1. Create a unique temporary file in the destination directory. Write and close it before an atomic filesystem replacement. Use the temporary path for cleanup so one writer cannot remove another writer's staging file. This serves R2 and R3.

### High-Level Technical Design

Create staging file → write and close → replace destination. If writing, closing, or replacing fails, remove the staging file and propagate the error.

## Implementation Units

### U1. Stage and replace the disk cache entry

Edit `folio/graph.py` and add `tests/test_ontology_disk_cache.py`. Cover R1–R3 with real cache reads and writes against a temporary directory. Add the regression tests first and confirm they expose the direct-write behavior.

- Seed legacy hash paths for HTTP and GitHub, then verify the same paths work for reading and writing Unicode OWL.
- Inject a partial write, a close error, and a failed replacement against both an existing cache entry and an empty cache. Check the raised error, bytes or miss, and staging cleanup.
- Observe reads immediately before and after the real replacement, with two writers staging for the same key. Verify complete contents and distinct staging paths in the destination directory.

## Verification Contract

Run the requested disk-cache, download, and parser-hygiene tests, then the full `pytest tests/` suite and the Ruff and ty gates documented in `CLAUDE.md`. Set `PYTHONPATH` to the source root when using the main checkout's installed interpreter and confirm `folio.graph.__file__` resolves there before testing. Use the same setup for the baseline comparison.

## Definition of Done

The focused suite passes. The worker report records local gate outcomes, baseline comparisons, and any host verification still needed.
