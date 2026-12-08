# Review: test-speed

Copy of `plans/review-handoff.md`. The implementer and reviewer take turns
appending; neither rewrites the other's text.

## Current state

- Status: complete; `test-speed-1` accepted at `78ed47e` (round 2),
  `test-speed-2` accepted at `692b001` (round 1)
- Next action: push and check CI on PR #145
- Review target: `e8bf029` -> `692b001`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `test-speed-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-3` (Claude), pane `wG:p6`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`, round 1;
  `walkbike-reviewer-2` (Codex), pane `wG:p5`, round 2 (the first was busy)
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

## Reviewer verdict, round 1

**Changes requested.** Loop `test-speed-1`, round 1, Standard.
Reviewed `e8bf029bb1697f261afae78c01d74cb506c56a76` to
`52f2a7951b8734fcad2a4f7ec0f748ca6539de17`.

- `uv sync --locked`, the default eight-worker `make check`, and
  `git diff --check` passed. A full run with dedicated coverage data
  passed all 1,408 tests in 134.19 s with 95.63% coverage.
- The pre-push hook retains full-suite execution with eight workers.
  The CI invocation expands to `pytest -q --cov -n auto --durations=15`
  and passed its argument check. The GitHub-hosted matrix was outside
  this local review.
- The changed route-model link test fails on the base in isolation
  and passes on the target with its own map build.

### TS-1 (Medium, blocking, another report test relies on test order)

`tests/test_report.py:719` still opens `out/school/map.html` directly.
The module's `out` fixture calls `cli.build()`, which prepares the run.
Another test has to call `report.build_maps()` before this test can read
the map. Selecting `test_the_map_links_the_methods_pages_and_the_forecast`
alone raises `FileNotFoundError` on both revisions.

On the target, the following two-test selection with the default load
scheduler put the fixed route-model test and the forecast-links test on
different workers. The fixed test passed and the forecast-links test
failed on `gw1` because the map existed only in the other worker's run.

```bash
uv run --locked pytest -q -n 2 \
  tests/test_report.py::test_the_map_links_the_route_model_and_the_repository \
  tests/test_report.py::test_the_map_links_the_methods_pages_and_the_forecast
```

Every test needs to generate the files it reads or get them from its own
fixture. Fixing this dependency is required for the new parallel default.

## Handoff, round 2

- Target: `e8bf029` -> `78ed47e` (round 1 head `52f2a79`; the only new
  code commit is `78ed47e`).
- TS-1, fixed: `test_the_map_links_the_methods_pages_and_the_forecast` now
  reads `report.build_maps(out)[0]`, so it draws the map it checks.
- Pattern inventory, now exhaustive: every collected test was run alone in
  its own `pytest` process (1,408 runs, `-p no:randomly --no-cov`, 12 at a
  time, 4 min 40 s). Zero failures. Before the fix this test was the only
  one left that failed alone (TS-1 shows it on both revisions).
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | each of the 1,408 tests alone | `78ed47e` (same tree, uncommitted) | 1,408 passed, 0 failed | implementer |
  | the TS-1 two-test `-n 2` reproduction | `78ed47e` (same tree) | 2 passed | implementer |
  | `make check` | `78ed47e` (same tree) | passed; 1,408 passed; coverage 95.63% | implementer |

- Settled decisions and limitations: unchanged from round 1.

## Reviewer verdict, round 2

- Loop `test-speed-1`, round 2 (Standard).
- Target `e8bf029..78ed47e` on `test-speed`.
  - Base `e8bf029bb1697f261afae78c01d74cb506c56a76`.
  - Head `78ed47e3bde86e96780cc1a34aa15194c6fb374a`.
- **Accepted** at `78ed47e3bde86e96780cc1a34aa15194c6fb374a` with no open findings.
- TS-1 verified fixed. On the round-one commit `52f2a79`, the forecast-links
  test raised `FileNotFoundError` for `out/school/map.html` both alone and
  in the two-test `-n 2` reproduction. On `78ed47e` the isolated test passed
  and both tests passed in the same two-worker run. The test now builds the
  map it reads.
- `uv sync --locked --offline` and `git diff --check` passed. On Python 3.14.3,
  the default eight-worker `make check` passed all 1,408 tests in 133.95 s
  of test time with 95.62% coverage.

## Loop test-speed-2

- Loop ID and round: `test-speed-2`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-3` (Claude), pane `wG:p6`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08 19:45`

## Handoff, loop test-speed-2, round 1

- Tier: Standard (loosens a guard: two tests get a longer timeout)
- Why: PR #145's first CI run failed on both Python versions. Two tests hit
  the 60 s `pytest-timeout` limit on the 4-core runner, where `-n auto`
  starts four workers:
  `test_one_job_and_two_write_the_same_files_for_the_demo_town` and
  `test_one_job_and_four_write_the_same_files_for_six_destinations`. All
  1,406 other tests passed, in 9 min 28 s and 9 min 49 s (main: about 18 min).
  Each of the two tests makes four whole builds (`report --site` and
  `site-export --fresh`, each with `--jobs 1` and with 2 or 4 jobs).
- Change (`692b001`, `tests/test_parallel_rebuild.py` only): a
  `FOUR_BUILDS = pytest.mark.timeout(240)` marker on those two tests, with a
  comment. The project-wide 60 s limit is unchanged for every other test.
- Acceptance criteria: only those two tests get a longer limit. The limit
  still catches a hang. CI on the PR passes.
- Evidence:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | CI `make test TEST_WORKERS=auto` (3.12, 3.14) | `94ec54c` | 2 failed (the two tests, timeout at 60 s), 1,406 passed | GitHub Actions |
  | serial durations, local | `0634c37` | 20.6 s and 13.7 s | implementer |
  | `taskset -c 0-3 pytest -n 4 --no-cov` | `94ec54c` | 1,408 passed; the tests took 37.4 s and 32.2 s | implementer |
  | the same | `692b001` (same tree) | 1,408 passed; 40.5 s and 32.2 s | implementer |
  | `make check` | `692b001` | passed; 1,408 passed; coverage 95.63% | implementer |

  The local 4-core run did not reproduce the timeout: local cores are much
  faster than the runner's. It shows four workers roughly double these
  tests' time. Main's serial CI is about 2.4 times slower than local
  serial (18 min against 7.5 min), which puts these tests at about 50 s
  serial and about 100 s under four workers on the runner. 240 s leaves
  about twice that.
- Settled decisions:
  - A longer limit on these two tests, not fewer CI workers: fewer workers
    would slow the whole suite to protect two tests.
  - Making these tests cheaper (sharing builds) belongs to #140's later
    items, not this fix.
- Known limitations: the fix is shown only by the PR's next CI run.

## Reviewer verdict, loop test-speed-2, round 1

- Loop `test-speed-2`, round 1 (Standard).
- Target `94ec54c..692b001` on `test-speed`.
  - Base `94ec54ca1f6eb8e3c1f7b40528cee06be2d47e6b`.
  - Head `692b001d717685af9cd736ac272f6d7cc5d06692`.
- **Accepted** at `692b001d717685af9cd736ac272f6d7cc5d06692` with no blocking
  findings in the pre-push review.
- The hosted jobs on `94ec54c` each show 1,406 passing tests and only the
  two named rebuild tests failing at the 60-second timeout.
  [Python 3.12 job](https://github.com/geoff-davis/walkbike-routes/actions/runs/48130164312/job/147703874777)
  [Python 3.14 job](https://github.com/geoff-davis/walkbike-routes/actions/runs/48130164312/job/147703874095)
- A collection probe on both revisions checked `pytest-timeout`’s effective
  settings for all 1,408 tests. On the head exactly the two rebuild tests
  get 240 seconds. The other 1,406 get 60 seconds. All keep an active signal
  timer around the whole test. A separate probe confirmed the same marker
  mechanism interrupts a simulated hang.
- `uv sync --locked --offline` and `git diff --check` passed. The default
  eight-worker `make check` on Python 3.14.3 passed all 1,408 tests in
  126.00 s of test time with 95.62% coverage. The Python matrix and CI test
  command are unchanged.
- Hosted CI verification for `692b001` is pending. At review time PR #145
  still points to `94ec54c`. [PR #145](https://github.com/geoff-davis/walkbike-routes/pull/145)
