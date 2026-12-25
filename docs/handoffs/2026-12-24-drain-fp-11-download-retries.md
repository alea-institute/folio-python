# Handoff: fp-11 ontology download retries

There is no private companion to this file.

## State

- 2026-12-10: PR #37 merged three-attempt retries for transport errors and `fail-fast: false` in `CI.yml`.
- 2026-12-25 (UTC): four CI runs on other pull requests still failed at ontology download with `503 Backend.max_conn reached`, a response PR #37 does not retry.
- Branch `claude/drain-1224-fp-11-download-retries` retries HTTP 502, 503, and 504, lengthens the backoff to 1, 2, and 4 seconds, sets an explicit timeout, and adds the `CHANGES.md` entry.

## Constraints

- Never retry a 4xx response.
- Tests replace `time.sleep` and use `httpx.MockTransport`; keep them offline.
- The workflow line already sits on `main`, so this branch changes no workflow.

## Next step

Review and merge the pull request. Then decide whether `FOLIO.list_branches()` needs the same retry: a `ReadTimeout` there failed one platform on `main` on 2026-12-10, and fp-11 covers ontology downloads only.
