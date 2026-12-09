# Review: flaky-162

## Current state

- Status: ready for reviewer
- Next action: reviewer verifies the F162-1 fix (round 2)
- Review target: `d40b075` -> `0b9d4b6` (slice `bbde026` -> `0b9d4b6`)
- Open findings: F162-1 (fixed, to verify)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `flaky-162-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 19:38`

## Handoff, round 1

- Tier: Small (a test-only change; no code, guard or contract changes)
- Intended behavior and acceptance criteria:
  - Issue #162: `test_the_first_error_stops_the_queued_items_from_starting`
    failed in CI with `['slow-first', 'second', 'quick-0']`.
  - Cause: the test assumed both workers start together. If the second
    worker's setup is late, `slow-first` (1 s) finishes before `second`
    fails (0.3 s after its late start). The free worker then takes `quick-0`
    before any error exists. That is correct behaviour by
    `parallel.each`, not a bug in it.
  - Fix: `held` replaces `slow-first`. It runs until `second` has touched
    `second-failing`, plus 1 s (capped at 60 s). So the failure always
    arrives while the other worker is busy, however late either one starts.
  - The test now runs twice: `prompt` (the setup is `_ten`, as before) and
    `one-worker-late`. In `one-worker-late`, every worker but the first to
    claim a file sleeps 2 s in setup. That is the CI condition, now
    reproduced on purpose.
  - Criteria: both cases pass reliably, and the old shape fails under
    `one-worker-late`.
- Changed areas: `tests/test_parallel_rebuild.py` only. The other tests
  still use `slow-first`.
- Verification:
  - `make check` at d40b075: 1504 passed.
  - Reproduction: the base test shape (`slow-first`, no hold) run with
    `_one_late_setup` fails with `['slow-first', 'second', 'quick-0']`,
    the same as CI.
  - The new test passed repeatedly under `-n 8`.
  - `scripts/fails_on_base.sh` does not apply: the base code is unchanged,
    and only the test was wrong.
- Settled decisions: no change to `parallel.each`. The CI failure was a
  test-timing assumption, not a scheduling bug.
- Known limitations: `held` waits at most 60 s for `second-failing`. If
  `second` never ran, the test would fail slowly rather than hang.

## Review, round 1

- Loop and target: `flaky-162-1`, round 1, `bbde0265b2ee9689a27e15e87b8b9075e06608ac`
  to `d40b0755855a154a72c9e9adfc5ac641553ccab7`. Reviewer: `walkbike-reviewer-2`.
- With a two-second setup delay on the second worker, the base test failed in
  three of three runs with `['slow-first', 'second', 'quick-0']`. The head test
  passed all three. Both checked-in head cases also passed in pytest.
- A separate probe delayed only error delivery by 1.5 seconds inside the worker's
  `concurrent.futures.process._sendback_result`. The base and head tests both
  failed three of three runs. The head recorded `held`, `second`, and at least
  `quick-0` and `quick-1` in every run.
- `make check` on head passed lint and type checks. Pytest passed 1,423
  tests and failed 81 map browser tests because Chrome could not start
  under the sandbox. The same 81 failed on base under the sandbox, and
  all 81 passed on head when rerun outside it.
- Verdict: **changes required** at `d40b0755855a154a72c9e9adfc5ac641553ccab7`.

### Finding F162-1

- Medium severity and blocking. The test can still fail when a worker is
  delayed and the scheduler has received no error.
- The race spans lines 185 and 196 of `tests/test_parallel_rebuild.py`.
- The second worker creates the marker before it raises. If the worker takes
  longer than one second to deliver its exception, the held item can return
  and the scheduler can correctly submit queued work. The assertion then fails
  against correct scheduling.
- Use a parent-side signal set after the second future contains the exception.
  For example, the test can wrap `parallel.wait`, as the adjacent test does,
  and signal the held item when a completed future has the expected failure.
  This lets the test keep the timeout as a hang guard and remove the fixed
  delay after the marker.

## Handoff, round 2

- Target: `d40b075` -> `0b9d4b6`. Small tier.
- F162-1 fixed, as suggested. The test wraps `parallel.wait` and adds a
  done-callback to every future the scheduler waits on. The callback writes
  `failure-seen` once a future holds an exception. `held` waits for that file
  (60 s cap as a hang guard) and has no fixed sleep after it. `second` no
  longer writes a marker.
- Why this is enough: `each` calls `settle()` before every submit, and
  `settle()` takes every done future's error. Once the parent's future for
  `second` holds the error, no queued item can be submitted, whatever order
  the futures complete in.
- Evidence:
  - Your probe (a worker setup that replaces
    `concurrent.futures.process._sendback_result` with a 1.5 s delay on
    exceptions, swapped in for `_ten`) fails 3 of 3 at `d40b075`:
    `held`, `second`, `quick-0`, `quick-1` and `quick-2` started.
  - At `0b9d4b6` it passes 3 of 3.
  - The probe was run from a throwaway worktree and is not committed.
  - The checked-in cases pass 3 of 3 under `-n 8`.
  - `make check` at `0b9d4b6`: 1504 passed.
- Finding ledger: F162-1, medium, blocking, `tests/test_parallel_rebuild.py`,
  fixed in `0b9d4b6`.

## Review, round 2

- Loop `flaky-162-1`, reviewed by `walkbike-reviewer-2`.
- Round target `d40b0755855a154a72c9e9adfc5ac641553ccab7` to
  `0b9d4b64d2b4e8c79aac694fc1ed201f42db2949`. Slice base
  `bbde0265b2ee9689a27e15e87b8b9075e06608ac`.
- F162-1 verified fixed. The held worker waits for a parent-side signal set
  by the completed future's callback after the future holds the error.
  The scheduler checks completed futures before submitting more work.
- With a 1.5-second delay in delivering the worker exception, `d40b075`
  started queued work in three of three runs and `0b9d4b6` passed all three.
  Adding a two-second setup delay produced the same three failures on
  `d40b075` and three passes on `0b9d4b6`.
- The setup delay alone reproduced the original failure on slice base
  `bbde026` in all three runs. All three runs passed on `0b9d4b6`.
- `uv sync --locked` and `make check` passed in the isolated head checkout.
  Pytest reported 1,504 passed. The full check ran outside the sandbox so
  Chrome could start.
- Verdict: **accepted** at `0b9d4b64d2b4e8c79aac694fc1ed201f42db2949`.
