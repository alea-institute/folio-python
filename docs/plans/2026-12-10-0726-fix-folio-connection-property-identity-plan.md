---
title: "fix: Preserve property identity in find_connections"
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Preserve property identity in find_connections

## Goal Capsule

Return the object properties that actually connect the requested classes. Resolve explicit filters against the property IRI index and check each candidate against the parsed domain and range. Deliver the local plan, regression tests, fix, and worker report under the focused offline test limit.

## Product Contract

### Summary

A connection lookup can return the wrong property when two properties share an RDFS label. An explicit filter can even return an edge contributed by a different property.

### Problem Frame

On main at `ed79ebe`, `FOLIO.find_connections` reduces property objects and known IRIs to a label, then takes the first entry from that label's index. The parser emits label-based domain-to-range triples, as covered by the RDFS-only regression from `c090e32`.

### Requirements

- R1. An explicit property IRI or object selects the graph property with that IRI.
- R2. A label or omitted filter returns each qualifying property IRI once per subject and object pair.
- R3. Published triples retain their existing label-based shape.

## Planning Contract

### Key Technical Decisions

- KTD1. Match properties to cached edges using the primary label and exact domain and range membership. The label index can contain preferred-label aliases and repeated entries, so deduplicate matching results by property IRI and target while preserving graph order.
- KTD2. Resolve property objects by IRI to the graph's own model and retain the existing normalized string lookup fallback.

## Implementation Units

### U1. Add local OWL regression coverage

**Goal** · Exercise R1–R3 through the real parser and query method.

**Files** · `tests/test_parser_node_types.py`

**Approach** · Use the existing `local_graph` fixture to parse A, B, C and two same-labeled properties linking A to B and A to C.

**Test scenarios**

- Query A to C with the second IRI and property object, then use both filters on A to B and expect no connection.
- Query by the shared label and with no filter. Assert the returned property for each target and the original label-based triples.
- Give both properties an edge to the same target and assert each IRI is returned once, including when a property has identical RDFS and preferred labels.

**Verification** · Observe the collision failures on the unchanged implementation before editing production code.

### U2. Match the properties that contribute each edge

**Goal** · Implement R1 and R2 while preserving R3.

**Dependencies** · U1.

**Files** · `folio/graph.py`, `tests/test_parser_node_types.py`

**Approach** · Keep the resolved property bound through candidate selection. Check the edge endpoints for every candidate and retain the existing subject and target lookups.

**Verification** · The new regressions pass alongside the existing parser and graph-query tests.

## Verification Contract

Run the focused parser and related graph-query tests serially in the existing read-only environment, with the worktree on the import path. Run the repository's Ruff lint, format, and type checks with available tools. Record base comparisons for failures. The orchestrator owns the full suite under the worker memory limit.

## Definition of Done

The plan, fixture coverage, and fix are committed locally. The untracked worker report records the commit, exact checks, and remaining host gates.
