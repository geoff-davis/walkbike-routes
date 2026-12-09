# Review: test-speed-3

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `f260b260431ca2a4398d9d82838726a2f3adcaac` -> the commit that adds
  this file (its parent, `9537e71`, holds the change)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `test-speed-3-1`, round 1 of at most 3 (the cap is per
  loop; a further loop, `test-speed-3-2`, starts only when the user says so)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 03:05`

## Handoff, round 1

- Tier: Small (one Makefile option; no guard added, removed or loosened)
- Intended behavior and acceptance criteria (issue #159):
  - `make test` (so `make check`, the pre-push hook and CI) runs pytest-xdist
    with `--dist worksteal` instead of the default `load`.
  - The same tests run and pass; coverage does not drop.
  - Wall time falls. CI's `--durations=15` before and after go in the PR.
- Changed areas: `Makefile`, the `test` target and its comment. Every caller
  of `make test` gets the option: `make check`, `scripts/checked_tree.sh`
  through `make check`, and CI (`make test TEST_WORKERS=auto
  PYTEST_ARGS=--durations=15`). `PYTEST_ARGS` still comes last, so a caller
  can still override `--dist`.
- Why it helps: under `load` each worker is handed a fixed share of the
  tests up front. The slow ones (render-cache `report` runs, map-page
  setups, the parallel-rebuild comparison) clumped on some workers, which
  then ran long after the rest had finished. Under `worksteal` an idle worker
  takes tests still queued for a busy one.
- Verification (32-core machine, all at `origin/main` code; only the
  scheduling differs):

  | Command | Result | Run by |
  | --- | --- | --- |
  | `pytest -q -n 4 --dist load`, run 3 times | 1,484 passed in 142 s, 145 s, 157 s | implementer |
  | `pytest -q -n 4 --dist worksteal`, run 3 times | 1,484 passed in 119 s, 120 s, 126 s | implementer |
  | `pytest -q --cov -n 8 --dist load` | 1,484 passed in 114 s; 347 lines missed | implementer |
  | `pytest -q --cov -n 8 --dist worksteal` | 1,484 passed in 80 s; 347 lines missed | implementer |
  | `pytest -q -n 0 --dist worksteal tests/test_runs_helper.py` | 2 passed (the option is harmless without workers) | implementer |
  | `make check` at `9537e71` | 1,484 passed in 94 s; coverage 95.64%, 347 missed | implementer |

- What else was measured, for the record (no change made):
  - Summed test time is 444 worker-seconds at 4 workers. `test_render_cache.py`
    is 137 s of it, spread over about 35 tests of 2-4 s, each calling
    `report` once or twice (about 1.9 s a call, 0.8 s of it the
    scoring-apart child). Each checks a different property.
  - Demo builds (`cli.build`) are 107 s over 139 calls; no single file
    dominates.
  - Collection takes under 1 s.
- Settled decisions (do not re-report): no test is changed or merged in this
  slice.
- Known limitations and out of scope: the per-test ideas in #159 (sharing
  the whole-network run in `test_local_routes.py`, sharing builds across
  xdist workers) save a few worker-seconds each and are left on the issue.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
