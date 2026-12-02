# Review: jobs-default

## Current state

- Status: complete, accepted at `9696dba`
- Next action: none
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

## Reviewer verdict, round 1

- Loop: `jobs-default-1`, round 1.
- Target: `3c847133f2ac23c45a7f31ac8c46ad84039f243d` ->
  `9696dba4d7d4d3c1bd30dac95f6f449a60b117c4`.
- Tier: Small, unchanged.
- Verdict: **accepted at `9696dba4d7d4d3c1bd30dac95f6f449a60b117c4`**.
- Findings: none. No blocking defects or confirmed regressions found.
- Reviewed committed changes in isolated local clones with their own `.git`;
  no private layers or existing run outputs were read.
- Checks: `uv sync --locked`, `make check` (1,131 tests passed; coverage
  95.86%), `make validation-check` (58 passed), and `git diff --check` passed.
  Browser tests ran outside the sandbox so Chromium could launch.
- Identical independent CLI probes on base and target simulated CPU counts
  of None, 1, 2 and 8 before importing the CLI. The target passed worker
  defaults of 1, 1, 2 and 3 respectively; the base always passed 1.
  On both commits, explicit `--jobs 1` and `--jobs 5` were honored,
  `--jobs 0` exited with status 2 before invoking build, and the library
  defaults for both `build` and `study.analyze` remained 1.
- The existing single-worker/parallel output-equivalence test passed.
- Acceptance does not authorize commit, push, merge, tag or publication.
