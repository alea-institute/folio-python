---
title: Preserve FOLIO Class Deprecation in RDF/XML
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Preserve FOLIO Class Deprecation in RDF/XML

## Goal Capsule

A deprecated FOLIO class should still be deprecated after export and reimport. The worker task governs implementation in the assigned branch. Stop if upstream already provides this behavior or the wrapper issues a stop request. The orchestrator owns publication.

## Product Contract

### Summary

Write class deprecation as a typed boolean in RDF/XML when the field is true.

### Problem Frame

The reader in `folio/graph.py` recognizes `owl:deprecated`, and the JSON-LD writer emits it. The RDF/XML writer in `folio/models.py` drops it, so exporting and reimporting a deprecated class loses its status.

### Requirements

- R1. A deprecated class exports one OWL `deprecated` element with RDF `datatype` set to `http://www.w3.org/2001/XMLSchema#boolean` and lexical value `true`. Parsing the export recovers `deprecated=True`.
- R2. Exporting a class with the default `deprecated=False` omits the annotation, matching JSON-LD.

## Planning Contract

- KTD1. Add the conditional element in `OWLClass.to_owl_element()` using the existing `NSMAP` entries. `to_owl_xml()` delegates to this method, so both entry points use the same representation.

## Implementation Units

### U1. Serialize and round-trip the deprecation flag

- Covers R1 and R2. Update `folio/models.py`, `tests/test_models.py`, and `tests/test_parser_hygiene.py`.
- Start with tests. Inspect the parsed XML from the populated-class fixture for the qualified tag, datatype, and text, and check that the minimal class omits the tag. Pass the XML from a labeled deprecated class to `local_graph` and assert its restored flag.
- Reproduce the failures with the unchanged writer, then implement KTD1 and rerun the focused tests.

## Verification Contract

Run `scout_py "$REPOS/folio-python/.venv/bin/python" tests/test_models.py tests/test_parser_hygiene.py` and relevant model consumers serially. Run the documented Ruff and ty gates with offline tools and compare unexpected failures to the starting commit. The worker memory cap reserves the full suite for the orchestrator.

## Definition of Done

The plan and verified fix are committed locally. The untracked worker report records the tests, gate results, commit SHAs, and pending orchestrator checks.
