---
title: Bound FOLIO polyhierarchy traversal - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Bound FOLIO polyhierarchy traversal - Plan

## Goal Capsule

Return the reachable FOLIO classes once per call, respect the depth limit in either direction, and preserve the depth-first order of a simple tree.

## Product Contract

The recursive methods in `folio/graph.py` expand each path independently. Shared classes repeat in the output, and negative-depth calls eventually raise on cycles. GitHub `main` at `61da1be` still has this implementation.

### Requirements

- R1. `get_subgraph()` and `get_parents()` return the starting class first and include each reachable class once. `get_children()` excludes the starting class.
- R2. A nonnegative limit counts edges from the starting class. Include a class when any path to it fits the limit. Zero depth returns only the start where applicable.
- R3. A negative limit traverses all reachable classes and terminates on cycles. Skip dangling links and return an empty list for an unknown starting IRI.
- R4. Preserve depth-first sibling order on simple trees and continue to resolve supported IRI aliases.

## Planning Contract

- KTD1. Use a shared iterative depth-first walk in `folio/graph.py`. Use resolved class indices as identities and record the shallowest depth seen per class.
- KTD2. Emit a class on its first encounter. At finite depth, reopen its links only on a strictly shorter path with depth available. At negative depth, expand each class once.
- The structured query filters already take sets of IRIs. Branch getters and traversal examples consume classes directly, and the integration tests check membership or non-emptiness. No caller inspected depends on repeated classes.

### High-Level Technical Design

Directional sketch of a node visit. Resolve the IRI and skip missing classes. Check the best known depth, record an improvement, and append only on the first encounter. At the cutoff, keep the result without scheduling neighbors. Otherwise, schedule neighbors in reverse stored order for depth-first processing.

## Implementation Units

### U1. Cover the traversal contract and share the walker

- **Files** `tests/test_graph_traversal.py`, `folio/graph.py`.
- **Execution note** Add tests through the public methods using the inline OWL fixture in `tests/conftest.py`. Observe the regressions on the existing implementation before editing the walker.
- **Test scenarios** Cover R1 incrementally with a shared class and its descendant. Give the shared class a longer path that is visited first, then a shorter path that brings an otherwise excluded class within the limit. Exercise both directions and the public child method. Verify tree order, zero depth, IRI aliases, unknown starts, dangling links, and a cycle with positive and negative limits.

## Verification Contract

Run the traversal, parser node type, and prefix ranking acceptance tests with the installed interpreter and this worktree on its import path. Run the documented full pytest suite before each commit, and compare failures with the untouched branch base. Run the Ruff lint, Ruff format, and ty gates from `CLAUDE.md` with the installed tools.

## Definition of Done

The new tests reproduce the defect on the base and pass with the fix. The offline suite passes, and any remaining full-suite failure is attributed with baseline evidence.
