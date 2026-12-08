# Review: test-speed

Copy of `plans/review-handoff.md`. The implementer and reviewer take turns
appending; neither rewrites the other's text.

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `e8bf029` -> `52f2a79`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `test-speed-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-3` (Claude), pane `wG:p6`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08 19:07`

## Handoff, round 1

- Tier: Standard (test, hook and CI configuration; no guard removed: the
  pre-push hook still runs the whole suite, now in parallel)
- Intended behavior and acceptance criteria (issue #140, first and last
  items):
  - `make test` runs the suite with `pytest-xdist`, `-n $(TEST_WORKERS)`,
    default 8; `make check` passes with coverage unchanged.
  - The pre-push hook runs `pytest -q -n 8`.
  - CI runs `make test TEST_WORKERS=auto PYTEST_ARGS=--durations=15`.
  - No test depends on another test having run first in its worker.
  - AGENTS.md says so.
- Changed areas and affected producers and consumers:
  - `pyproject.toml`, `uv.lock`: `pytest-xdist` 3.8.0 in the dev group
    (also pulls `execnet`).
  - `Makefile`: `TEST_WORKERS ?= 8`, `PYTEST_ARGS ?=`, used by `test` and so
    by `check`.
  - `.pre-commit-config.yaml`: pre-push pytest entry gains `-n 8`.
  - `.github/workflows/ci.yml`: the Test step passes the two variables.
  - `tests/test_report.py`: `test_the_map_links_the_route_model_and_the_repository`
    draws the maps itself with `report.build_maps(out)`.
  - `AGENTS.md`: one Gotchas item.
- Pattern inventory: the order dependency was found by running the suite
  under xdist (one failure), then hunted with two random-order parallel runs
  (`pytest-randomly`, seeds 1 and 2, not added to the project): no other
  failure. Other module-scoped fixtures were not audited one by one.
- Verification: command | revision | result | skips | run by

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `pytest -q --durations=40` (serial, no coverage) | `0634c37` | 1,403 passed in 452 s, 742 s CPU | implementer |
  | `pytest -q -n 8` (trial, before the test fix) | `e8bf029` + xdist | 1 failed, 1,407 passed in 123 s | implementer |
  | the failing test alone, serial | `e8bf029` | FileNotFoundError on `out/school/map.html` | implementer |
  | the same test alone, serial | `52f2a79` | passed | implementer |
  | `pytest -q -n 8 -p randomly --randomly-seed=1` and `=2` | `52f2a79` (uncommitted tree, same content) | 1,408 passed in 107 s and 138 s | implementer |
  | `make check` | `52f2a79` (same tree) | passed; 1,408 passed in 133 s; coverage 95.63% (main CI at `e8bf029`: 95.62%); 2 min 34 s wall | implementer |

  `validation/` is untouched and imports nothing changed here.
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | A test reads output only an earlier test wrote | xdist run, then the test alone | caught (the one fix) | |
  | Hidden order dependencies elsewhere | two random-order parallel runs | none found | not exhaustive |
  | Coverage combines across workers | `make check` | survived: total matches main | |
  | Tests that start their own worker pools (`--jobs`) under xdist | full parallel runs | pass | they oversubscribe CPU briefly |
  | CI runner with `-n auto` | not run locally | not exercised | the PR's CI run shows it |

- Settled decisions (do not re-report):
  - A fixed 8 workers locally, not `auto`: several agents share one 32-core
    machine.
  - The shared demo-build fixture from issue #140 is left out: measured at
    about 35 s of serial time (about 1 s per plain demo build), roughly 5 s
    with 8 workers. Not worth the machinery now.
  - The pre-push skip for an already-checked tree is issue #141, not here.
- Known limitations and out of scope:
  - The 30 slow render-cache and parallel-rebuild tests are unchanged; they
    now overlap with the rest of the suite.
  - `make validation-test` stays serial.
