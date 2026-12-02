# Review: jobs-default

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `3c84713` -> `9696dba`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `jobs-default-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-03 00:30 UTC`

## Handoff, round 1

- Tier: Small (a command-line default; no guard changed)
- Request (user): default to three workers.
- Acceptance criteria:
  - `walkbike-routes run` without `--jobs` routes
    `DEFAULT_JOBS = min(3, os.cpu_count() or 1)` destinations at once;
    `--jobs N` still overrides and `--jobs 0` is still refused.
  - Library defaults (`study.analyze`, `build`) stay at 1.
  - README says the default and to use `--jobs 1` if memory runs short.
- Verification: `make check` | `9696dba` | 1131 passed |
  walkbike-implementer. Parallel and single-worker outputs are already
  compared by `test_parallel_workers_write_the_same_outputs`.
- Tests: `tests/test_parallel_runs.py::test_runs_route_three_destinations_at_once_by_default`.
- Known limitations: tests that call `main(["run", ...])` now fork
  workers (3 more fork warnings in the suite); outputs are unchanged.
