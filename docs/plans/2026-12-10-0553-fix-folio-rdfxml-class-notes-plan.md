---
title: Preserve FOLIO Class Comments and Notes in RDF/XML - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Preserve FOLIO Class Comments and Notes in RDF/XML - Plan

## Goal Capsule

Preserve class comments and SKOS notes when callers export an `OWLClass` as RDF/XML. Deliver one focused, test-first fix on the assigned branch. The orchestrator owns full-suite verification and any publication.

## Product Contract

### Problem Frame

The RDF/XML reader in `folio/graph.py` loads class comments and notes. The writer in `folio/models.py` drops both, so callers lose annotations when they export a parsed class.

### Requirements

- R1. Emit a populated comment as one `rdfs:comment` element and emit one `skos:note` element per note in model order. Parsing the output recovers the original text, including XML metacharacters.
- R2. Omit comment and note elements when those fields are absent.
- R3. Preserve the JSON and JSON-LD export shapes.

## Planning Contract

- KTD1. Set element text through lxml using the existing definition and example serialization patterns in `folio/models.py`. lxml handles XML escaping, and the existing reader recognizes the same qualified tags.

## Implementation Units

### U1. Serialize class comments and notes

- Update `folio/models.py` and `tests/test_models.py` to cover R1–R3 using KTD1.
- Execution note. Add the assertions first and reproduce the missing output against the unchanged writer.
- In the populated-class fixture, use XML metacharacters in the comment and in multiple notes. Parse `to_owl_xml()` and assert exactly one comment and the full note list in order.
- Extend the minimal-class test to assert both tags are absent. Keep the JSON round-trip and JSON-LD annotation checks passing with the updated fixture.

## Verification Contract

Run `tests/test_models.py` serially with the installed interpreter and the worktree on `PYTHONPATH`. Check lint, formatting, and types with the available repository tools. Record commands and exit statuses in the worker report. Full-suite verification belongs to the orchestrator.

## Definition of Done

The focused tests pass with the fix, the baseline failure is recorded, and the plan and fix have separate local commits.
