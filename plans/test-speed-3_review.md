# Review: test-speed-3

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 2
- Review target: `f260b260431ca2a4398d9d82838726a2f3adcaac` -> the commit that adds
  the round 2 handoff (its parent, `cbe9a72`, holds the TS3-1 fix)
- Open findings: TS3-1 fixed, for verification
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
| TS3-1 | Low | yes | `scripts/prepush_tests.sh:16` | fixed | `cbe9a72`; `test_the_hook_runs_pytest_as_make_test_does` |

## Reviewer verdict, round 1

Loop `test-speed-3-1`, round 1, Small. Reviewed
`f260b260431ca2a4398d9d82838726a2f3adcaac` →
`c65374b1cc4c34be4bb07b9510adf01643a924a4`.
**Changes requested.** One blocking finding.

### TS3-1 — Low, blocking

The pre-push hook still selects the default scheduler when it runs
the suite. The entry in `.pre-commit-config.yaml:62` calls
`scripts/prepush_tests.sh`, whose fallback at line 16 directly
invokes `uv run --locked pytest -q -n 8`. It does not use the
Makefile's test target. This defeats the handoff's requirement for
the pre-push run to switch to `worksteal`.

I ran the real hook script against each detached head with a fresh
checkout and an argv-capturing `uv` shim. With no verified check
record, the fallback command was identical at both revisions and
had no scheduler flag. The target's `make test` command included
`--dist worksteal`. The hook needs the same scheduler when it runs
the suite.

### Verification

- `uv sync --locked`, `git diff --check`, and `make check` passed
  at the target. Both revisions passed all 1,484 tests. The
  coverage reports listed the same missing lines and branches
  for every source file, with 95.64% overall.
- With four workers, coverage and `--durations=15`, the observed
  pytest wall time was 180.66 s on the base and 128.47 s on the
  target. These are single local runs.
- The two helper tests passed with zero workers. An explicit
  `--dist=load` after the default option selected
  `LoadScheduling` in pytest.

## Handoff, round 2

- Fix for TS3-1 (`cbe9a72`): the hook's fallback in
  `scripts/prepush_tests.sh` now runs
  `uv run --locked pytest -q -n 8 --dist worksteal`.
- Regression test: `tests/test_checked_tree.py::test_the_hook_runs_pytest_as_make_test_does`
  pushes through the real hook with the `uv` shim and checks that its
  pytest command equals `make -n test TEST_WORKERS=8 PYTEST_ARGS=`'s, less
  `--cov`. So the two cannot drift apart again in either direction.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `scripts/fails_on_base.sh 9537e71 tests/test_checked_tree.py::test_the_hook_runs_pytest_as_make_test_does` | working tree vs `9537e71` | passes on the working tree, fails on `9537e71` (the hook-command assertion) | implementer |
  | `make check` | `cbe9a72` | 1,485 passed in 78 s; 347 lines missed | implementer |

- Pattern inventory: `grep` for direct pytest calls over `*.sh`, `*.yml`,
  `*.yaml`, `*.toml`, `*.py` and the `Makefile` (outside `.venv` and
  `plans/`) finds only `scripts/prepush_tests.sh:16` and the `test`
  target. CI calls `make test`.

## Reviewer verdict, round 2

Loop `test-speed-3-1`, round 2, Small verification. Reviewed
`f260b260431ca2a4398d9d82838726a2f3adcaac` →
`45db9c3d03828f7af712ab9bead1f9e7de06c5f4`, with
`c65374b1cc4c34be4bb07b9510adf01643a924a4` as the TS3-1 comparison base.
**Accepted at `45db9c3d03828f7af712ab9bead1f9e7de06c5f4`.**

- TS3-1 verified. The real fallback script selected
  `--dist worksteal` at the target. The same argv-capture probe on
  `c65374b1` showed the missing flag. The new command-parity test
  failed on that revision and passed at the target. All ten
  focused hook tests passed, including the verified-tree skip case.
- The first target suite passed 1,485 tests with 95.63% coverage.
  It missed two lines in the worker-submission error path that the
  second target run covered. I excluded an initial comparison run
  that still used the copied regression test on the previous revision.
  The clean eight-worker reruns passed 1,484 and 1,485 tests at
  95.64% each, with identical missing lines and branches across all
  99 measured source files.
- `uv sync --locked`, `git diff --check`, Bash syntax checking, and
  `make check` passed.
