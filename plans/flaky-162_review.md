# Review: flaky-162

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `bbde026` -> `d40b075`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `flaky-162-1`, round 1 of at most 3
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
