---
title: Keep object property edges without a preferred label - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Keep object property edges without a preferred label - Plan

## Goal Capsule

FOLIO callers can traverse the declared domain and range of an accepted OWL object property that has an RDFS label. The worker commits the focused change locally under the task instructions and `CLAUDE.md`. The orchestrator owns the full suite and delivery.

## Product Contract

`folio/graph.py` currently emits inferred edges inside the SKOS preferred-label index update. As a result, `find_connections()` misses properties that supply only an RDFS label.

### Requirements

- R1. Emit a single inferred triple per domain, RDFS label, and range combination, with either form of label metadata.
- R2. Preserve preferred-label indexing when a SKOS preferred label is present.
- R3. Include the restored edge in the legacy triple assertion and continue comparing the graph snapshots with and without extra metadata nodes.

## Planning Contract

KTD1. Place the existing domain/range loop after the optional index update and keep its triple membership check. The parser has already accepted the property by this point, and the triple snapshot used by `find_connections()` already consumes the emitted edges.

## Implementation Units

### U1. Restore inferred edges for accepted properties

**Files** — `folio/graph.py`, `tests/test_parser_node_types.py`, and `tests/test_structured_query_examples.py`.

**Approach** — Cover R1–R3 with the existing `local_graph` fixture before editing the parser. Verify that the case with a preferred label passes on the base while the restored edge assertions fail there.

**Test scenarios**

- Load a property with distinct RDFS and SKOS labels, then with only its RDFS label. Repeat the domain and range declarations in both cases. Query by the RDFS label and expect exactly one connection.
- Compare the legacy graph against its explicit triples and against a control without the added metadata nodes.
- Include the restored edges in the existing ordered subject, object, and refresh snapshot assertions.

## Verification Contract

Run `python -m pytest -o addopts='' tests/test_parser_node_types.py tests/test_structured_query_examples.py tests/test_parser_hygiene.py tests/test_graph_traversal.py tests/test_refresh_transaction.py` serially with the main checkout interpreter and this worktree on `PYTHONPATH`. Run the documented Ruff lint, Ruff format, and ty gates before committing. CI runs the full `pytest tests/` suite.

## Definition of Done

The intended assertions fail before the parser change and pass afterward. The local commit contains the plan, parser fix, and regression tests. The worker report records the checks and any gates the orchestrator needs to run.
