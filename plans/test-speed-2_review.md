# Review: test-speed-2

Copy of `plans/review-handoff.md`. The implementer and reviewer take turns
appending; neither rewrites the other's text.

## Current state

- Status: complete; `test-speed-2-1` accepted at `d8476e4` (round 2)
- Next action: push and check CI
- Review target: `5674fa5` -> `d8476e4` (round 2: `ee523af` -> `d8476e4`)
- Open findings: none (TS2-1 fixed in `d8476e4`, verified)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `test-speed-2-1`, round 2 of at most 3 (the cap is per
  loop; a further loop, `test-speed-2-2`, starts only when the user says so)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 01:55`

## Handoff, round 1

- Tier: Standard (tests only: a new shared test helper and two merged tests;
  nothing under `src/` changes)
- Intended behavior and acceptance criteria (issue #140, the two items
  #145 left):
  - The demo-town run is built once per test process where a test does not
    need a fresh one, and each test gets its own copy.
  - The "one job and N jobs write the same files" comparisons that check the
    same property are merged.
  - The same tests pass, coverage does not drop, and `--durations` before and
    after go in the PR.
- Changed areas:
  - `tests/runs.py` (new): `built(folder, raw)` builds the study `raw` once
    per process under a folder in pytest's own temporary folder, keyed on the
    study's YAML, and copies `study.yaml` and `out/` into `folder`.
  - `tests/conftest.py`: a session fixture sets that folder.
  - `tests/test_render_from_run.py` `_build`, `tests/test_render_cache.py`
    `_build_both` and `tests/test_parallel_rebuild.py` `_demo_run` use it.
    Every caller builds before patching anything (checked call by call), so
    no patch could reach a shared build.
  - `tests/test_parallel_rebuild.py`: the two comparisons (demo town, 1 job
    against 2; six made-up schools with the `shortest` presets, 1 job against
    4) become one: the demo town's own two destinations (the school with its
    gates and ages, downtown's area, the demo presets) plus a third, made-up
    school, 1 job against 2. Three destinations over two workers still queue.
    Each of the four rebuilds is still compared byte for byte, the saved
    lists included.
  - `tests/test_render_cache.py`: the cold-rebuild progress test (CK-8) and
    the relative run path test (CK-11) each started a cold `report`
    subprocess on the same run; one relative-path run now checks both sets of
    assertions.
  - `tests/test_runs_helper.py` (new): one build per study, copies not shared
    with each other or with the kept build, another study is another build.
- Pattern inventory: every `cli.build` of an unpatched demo study in the
  three files above goes through `runs.built`. Not converted: builds made
  under a patch (`_three_run` patches `demo.build`), builds that are the
  thing tested (`test_keep_routes.py`, `test_crash_forecast.py`,
  `test_local_routes.py`, `test_shorter_limits.py`), and module-scoped
  fixtures that already build once per module.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make test TEST_WORKERS=4 PYTEST_ARGS="--durations=0"` | `5674fa5` | 1,432 passed in 161 s; summed test time 551 s; 347 lines missed | implementer |
  | the same | `ee523af` (same tree) | 1,431 passed in 150 s; summed test time 560 s; 347 lines missed | implementer |
  | `pytest tests/test_parallel_rebuild.py -k write_the_same` (alone) | `5674fa5` | old pair 24.5 s + 15.9 s | implementer |
  | `pytest tests/test_parallel_rebuild.py` (alone) | `ee523af` (same tree) | merged test 20.4 s; 17 passed | implementer |
  | `make check` | `ee523af` | passed; 1,431 passed; coverage 95.63% | implementer |

  Slowest at 4 workers, before: the six-school comparison 25.3 s, the
  demo-town one 17.7 s, then render-cache subprocess tests at 7-11 s. After:
  the merged comparison 35.9 s, then render-cache tests at 7-13 s. One local
  run each is noisy: the wall time fell by 11 s and the summed time did not
  fall. CI's `--durations=15` on the PR is the comparison that counts
  (main: 521 s, the two comparisons at 102 s and 81 s). Test count: -2 +1
  (parallel rebuild), -2 +1 (render cache), +1 (helper) = 1,431.

- Settled decisions (do not re-report):
  - Two jobs, not four, in the merged comparison: the property is that the
    files do not depend on which process works out a destination; three
    destinations over two workers queue one. A four-worker pool on CI's
    4-core runner, beside four xdist workers, was much of the old test's
    102 s.
  - The cache is per test process (xdist worker), not shared across
    workers: no locking, and each worker builds a study at most once.
- Known limitations and out of scope:
  - The slowest tests left are browser checks in `tests/test_map_page.py`
    (5-13 s each) and the render-cache tests that start a scoring subprocess;
    neither is in #140's plan.
  - `make validation-test` is unchanged.

## Reviewer verdict, round 1

Loop `test-speed-2-1`, round 1, Standard. Reviewed
`5674fa5be84c43c1dbdd6cf23c79f9938eb67a6e` →
`ee523af02321e70d20dcb6e02505f6a1ebee172e`.
**Changes requested.** One blocking finding.

### TS2-1 — Medium, blocking

At `tests/runs.py:36`, a build exception leaves the per-study
directory on disk before the key is recorded in `_built`. After
one incomplete build, the next test asking for the same study
tries to create that directory again and fails with
`FileExistsError` before it can build. The shared fixture must keep
subsequent tests isolated from an incomplete build.

I used the same `_build` entry point on both revisions with two
different test folders and the same demo configuration. A fault
injected after creating a partial output made the first build raise
`OSError`. On the base the second invocation called the builder
and finished. On the target it raised `FileExistsError` with the
builder called only once across both invocations.

### Verification

- With four workers and `--durations=0`, the base passed 1,432
  tests in 165.00 s and the target passed 1,431 tests in 163.05 s.
  This is a single local comparison. The two parallel rebuild
  comparisons took 46.82 s together on the base and the merged
  test took 27.89 s on the target. The two render-cache checks
  took 16.26 s together on the base and 9.13 s when merged.
- Coverage was 95.64% on both revisions. The coverage JSON
  reported identical lines and branches missed for every source
  file.
- `git diff --check`, `uv sync --locked`, and `make check` passed
  at the target. The consolidated tests retain the return-file
  comparisons and the cold relative-path rebuild assertions.

## Handoff, round 2

- Target: `ee523af` -> `d8476e4` (`a471946` in between changes only this file).
- TS2-1, fixed: `tests/runs.py` builds each try in a fresh folder
  (`tempfile.mkdtemp` under `ROOT`), records it in `_built` only once the build
  has returned, and removes the folder if the build raises. The next test asking
  for the same study builds it again.
- Regression test: `tests/test_runs_helper.py::test_a_build_that_fails_part_way_is_built_again_next_time`
  (first build writes a partial file and raises `OSError`; the second must
  build again and give the whole run).
  - `scripts/fails_on_base.sh` cannot show it: the fix is in `tests/`, which
    the script copies over the base. Instead, a temporary worktree at
    `ee523af` with only the new test file copied in:
    `1 failed, 1 passed`, the failure
    `FileExistsError: [Errno 17] File exists: '.../root/935ba88b418573bd'`.
  - At `d8476e4`: both helper tests pass.
- `make check` at `d8476e4`: passed; 1,432 passed; coverage 95.64%.
- Process note: while preparing the fix I ran `git stash` on `tests/runs.py`
  in my own worktree by mistake and popped it straight back; nothing was lost.

## Reviewer verdict, round 2

Loop `test-speed-2-1`, round 2, Standard. Reviewed
`ee523af02321e70d20dcb6e02505f6a1ebee172e` →
`d8476e4c85e919cf90939542505e63ce6ff2e57c` in the whole slice
`5674fa5be84c43c1dbdd6cf23c79f9938eb67a6e` →
`d8476e4c85e919cf90939542505e63ce6ff2e57c`.
**Accepted at `d8476e4c85e919cf90939542505e63ce6ff2e57c`.**

- TS2-1 verified. With the new test copied into a disposable base
  checkout, `ee523af` failed with `FileExistsError` at the second
  build. Both helper tests passed at `d8476e4`.
- An independent fault probe through the regular `_build` entry
  point showed the first exception reaching the caller and the
  complete run being built and cached on the second attempt. A
  third attempt reused that complete run. This also worked when
  the probe left the partial directory behind.
- `uv sync --locked`, `git diff --check`, and `make check` passed.
  The full suite passed 1,432 tests with 95.64% coverage.
