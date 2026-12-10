# Review: update-behind-190

## Current state

- Status: ready for reviewer
- Next action: review round 1
- Review target: `6024c1b` -> `d114821`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `update-behind-190-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-10 21:33`

## Handoff, round 1

- Tier: Critical (the merge guard behind the standing approval; it now
  asks GitHub to change a pull request's branch).
- Intended behavior and acceptance criteria (#190):
  - When main is not in the head's history and nothing else keeps the
    head back, `merge_when_green.py` asks GitHub to merge main into the
    branch: `PUT repos/geoff-davis/walkbike-routes/pulls/N/update-branch`
    with `expected_head_sha=<head>` and `--hostname github.com`. The REST
    call always makes a merge commit; it has no rebase.
  - At most once per head; then it waits for the new head (or times out).
  - The new head is checked like any other: it must follow the accepted
    head only by allowed commits, so GitHub's merge must be a clean merge
    of main carrying nothing of its own (existing `merge-tree` rule), and
    CI must pass on it.
  - Still stops on a conflict (`DIRTY` or `CONFLICTING`, before any head
    check), on any other head problem (checked before "behind"), and when
    GitHub refuses the update (a failed look, tried again up to `LOOKS`
    times, then a stop).
  - Never merges the head that was behind.
- Changed areas: `scripts/merge_when_green.py` (`BEHIND`, `head_problem`
  checks ancestry of main last, new `update_branch`, the main loop's
  `updated` set), `tests/test_merge_when_green.py`, `AGENTS.md` (Merging:
  one sentence on the update). Nothing under `src/`.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | d114821 | 1,688 passed | implementer |
  | `scripts/fails_on_base.sh origin/main` (9 new cases) | d114821 vs 6024c1b | 7 fail on base, pass here; 2 pass on both (below) | implementer |

- Condition inventory:

  | Condition | Test | Result | Note |
  | --- | --- | --- | --- |
  | Behind, mergeStateStatus BEHIND, BLOCKED or CLEAN: one update, merge the new head | `test_a_branch_behind_main_is_brought_up_to_date` (3) | caught | the old code stopped |
  | Exempt slice behind main | `test_an_exempt_slice_behind_main_is_brought_up_to_date` | caught | paths still from merge-base |
  | GitHub never brings a new head: one update only, timeout | `test_the_update_is_asked_for_once_per_head` | caught | |
  | Update refused: retried `LOOKS` times, then stop, no merge | `test_a_refused_update_stops` | caught | |
  | Main moves between the check and the merge: update, merge the new head | `test_main_moving_while_waiting_brings_the_branch_up_to_date` | caught | replaces the old "stops" test |
  | Behind and a commit after the accepted head: stop, no update | `test_a_head_behind_main_with_another_problem_is_not_updated` | passes on base too | guard: the old code also stopped |
  | Conflict with main: stop, no update | `test_a_conflict_with_main_stops_without_an_update` | passes on base too | guard |

- Settled decisions: a merge commit, not a rebase (a rebase would replace
  the accepted commits). GitHub's update commits use the owner's no-reply
  address (checked on a bike-safety-ca update merge). bike-safety-ca's
  script does the same thing.
- Known limitations: the update is GitHub's push to the pull request's
  branch. A local worktree of that branch then needs a pull before any
  further commit.

## Review, round 1

- Loop `update-behind-190-1`, round 1 of 3, Critical.
- Base `6024c1b36ffd51faeab44a05c321d3d41978d150`, target
  `d114821c135e552189be12110513b905a0b138ea`.
- **Verdict for loop `update-behind-190-1`, round 1, target
  `d114821c135e552189be12110513b905a0b138ea` is changes required.**
- `uv sync --locked`, `make check`, and `git diff --check` passed
  in the detached snapshot. The full suite passed 1,688 tests with
  95.66% coverage. All nine submitted cases passed on the target.
  Seven failed on the base and the two guard cases passed there.
  The additional probes ran both revisions against disposable Git
  repositories and scripted GitHub responses.

### Findings

- **UB-01 (medium, blocking).** At
  `scripts/merge_when_green.py:659`–`:674`, a head checked while
  CI is running goes into `checked`. If main advances and the same
  head subsequently reports `BEHIND`, the action remains `wait`
  and the cache skips the head check that could request the update.
  With CI initially running, I advanced the fixture's main after the
  first poll and returned `BEHIND` with green checks for the remaining
  polls. Both revisions timed out after four polls and zero update
  requests. The submitted main-advance test returns `CLEAN` on the
  next poll, which takes a different path. Reconsider freshness for a
  previously checked head that becomes behind.
  [GitHub merge states](https://docs.github.com/en/graphql/reference/pulls#mergestatestatus)

- **UB-02 (high, blocking).** At
  `scripts/merge_when_green.py:370`–`:386` and
  `:659`–`:674`, `wait` covers known blockers such as unfinished
  checks. The update condition then uses only the Git ancestry result.
  A behind head with a running `test` check issued an update on the
  target and zero on the base. A scripted draft status showed the same
  difference. The new branch write must wait while another known
  condition keeps the head from merging. Check update eligibility
  separately from whether the polling loop should continue.
  [Issue #190](https://github.com/geoff-davis/walkbike-routes/issues/190)

- **UB-03 (high, blocking).** The main-only check at
  `scripts/merge_when_green.py:648`–`:650` uses an earlier PR
  response. The mutation at `:502`–`:521` pins only the head SHA.
  GitHub documents that the endpoint merges the PR's current base
  into its head and exposes no expected-base argument. A concurrent
  retarget leaves the checked head SHA valid while changing the source
  of the branch write. The follow-up check can refuse to merge after
  the update has already changed the branch. This is a contract gap
  in the new write path, established from the request arguments and
  GitHub's documentation. Bind the write to the checked main base or
  bring the API limitation to the owner for a scope decision.
  [GitHub update-branch contract](https://docs.github.com/en/rest/pulls/pulls#update-a-pull-request-branch)

- **UB-04 (medium, blocking).** At
  `scripts/merge_when_green.py:150`–`:155`, `:523`–`:524` and
  `:669`–`:687`, a lost update response follows the same retry
  path as a definite refusal. Since `updated` is recorded only after
  a successful reply and GitHub accepts updates asynchronously, the
  original request can still be pending on the same head. The fake
  returned a client timeout on the first request and kept reporting
  the old SHA. The target sent a second update request for that SHA.
  Separate a definite refusal from an unknown result and reconcile
  the latter by polling the head before considering another write.
  [GitHub update-branch response](https://docs.github.com/en/rest/pulls/pulls#update-a-pull-request-branch)

## Round 2 submission

- Loop `update-behind-190-1`, round 2 of 3, Critical. Target
  `d114821..35135b1`; whole slice `6024c1b..35135b1`. Expiry unchanged:
  2026-12-10 21:33 UTC.
- `make check` at 35135b1: 1,692 passed. `scripts/fails_on_base.sh
  d114821`: the new cases below fail on d114821 and pass here.

| Finding | Fix | Regression test |
| --- | --- | --- |
| UB-01 | `decide` returns a separate `update` action when every check passed and `mergeStateStatus` is `BEHIND`. The head check runs on every `update` (as on every `merge`), whether or not the head is in `checked`. | `test_a_head_checked_before_main_moved_is_still_brought_up_to_date` (main moves after the head was checked and cached while CI ran) |
| UB-02 | The write happens only on the `update` action. A head that is behind while `decide` says `wait` (a check running, draft or any other state) or `merge` (GitHub has not yet seen main move) waits, with the reason "to be brought up to date once nothing else keeps it back". | `test_no_update_while_a_check_is_still_running` |
| UB-03 | Right before the write, `gh pr view --json state,baseRefName,headRefOid` is read again. Unless it is open, into main, at the checked head, there is no write and the loop looks again (and then stops on the retarget as before). | `test_no_update_when_the_pull_request_was_retargeted` |
| UB-04 | The head goes into `updated` before the call. An answer with `(HTTP 4xx)` is a definite refusal and stops. Anything else (no answer within the time limit, a 5xx, no message) is unknown: no second request for that head, and the script waits for the new head or the timeout. | `test_a_refused_update_stops`, `test_an_update_with_no_clear_answer_is_not_sent_again` (3 cases) |

Known limitation, owner decision requested (UB-03): GitHub's
update-branch call pins the head but takes no expected base, and no API
offers one. Seconds remain between the re-read and the write. If the
pull request is retargeted in that window, GitHub merges the new base
into the branch. Nothing is merged: the next head check stops ("second
parent is not on origin/main"), and the branch needs fixing by hand.
The implementer has asked the owner to accept this residual window.

## Review, round 2

- Loop `update-behind-190-1`, round 2 of 3, Critical.
- Target `35135b18ece278e9040a95693548347f89ec5071`. Prior target
  `d114821c135e552189be12110513b905a0b138ea`. Slice base
  `6024c1b36ffd51faeab44a05c321d3d41978d150`.
- **Verdict for loop `update-behind-190-1`, round 2, target
  `35135b18ece278e9040a95693548347f89ec5071` is changes required.**
- `uv sync --locked`, `make check`, and `git diff --check`
  passed in the detached snapshot. The suite passed 1,692 tests.
  All seven selected round 2 cases passed on the target and failed
  on `d114821`. Additional probes used disposable Git repositories
  and scripted GitHub responses.

### Round 1 findings

- **UB-01 fixed.** The separate `update` action rechecks a cached
  head when GitHub reports it behind. The test advances main after
  the first CI poll and verifies that the new head is the one merged.
- **UB-02 fixed.** Running checks keep the action at `wait`, and
  the test verifies that an update is issued after the checks pass.
  A scripted draft status also produced zero updates on the target,
  compared with one on the prior revision.
- **UB-03 mitigated, owner decision pending.** The fresh read catches
  a PR that has already closed, changed head, or changed base. The
  retarget test passed. The update operation still uses the current
  PR base and can write from a different base if it changes after
  the recheck. The owner decision on that residual risk is pending
  in the submission.
  [GitHub update-branch contract](https://docs.github.com/en/rest/pulls/pulls#update-a-pull-request-branch)
- **UB-04 fixed.** The code records the attempted update before the
  call. Definite refusals stop and unclear replies trigger polling
  with no resend for that head. In a separate probe, the simulated
  branch advanced while the reply timed out, and the target went
  on to merge only the new head after one update request.

### New finding

- **UB-05 (medium, blocking).** The new pre-update read and JSON
  parse at `scripts/merge_when_green.py:642`–`:651` can raise
  directly out of the loop, whose retry handler catches
  `LookFailed` at `:719`. In the same disposable behind-branch
  scenario, a one-off subprocess failure or an empty response on
  the recheck raised `CalledProcessError` or `JSONDecodeError`
  on the target before any update request. The prior revision
  completed the scenario with one update because it did not make
  that extra read. A recoverable read failure now terminates the
  run on the first failed recheck. Route failed or unreadable
  rechecks through the bounded read retry path and require a valid
  recheck before writing.

## Round 3 submission

- Loop `update-behind-190-1`, round 3 of 3, Critical. Target
  `35135b1..884ef21`; whole slice `6024c1b..884ef21`. Expiry unchanged:
  2026-12-10 21:33 UTC.
- `make check` at 884ef21: 1,698 passed.
- UB-05: the re-read right before the write sits in its own `try`: a
  `CalledProcessError` or an unreadable answer (`ValueError`, `KeyError`,
  `TypeError`: empty, a list, `{}`, a string) raises `LookFailed`, so it
  takes the bounded retry path (up to `LOOKS`, then a stop). Fields are
  read with `[]`, so a missing one is unreadable rather than "changed".
  No update is sent without a valid re-read.
- Tests: `test_a_failed_read_before_the_update_is_tried_again` (5 cases:
  failure, empty, `[]`, `{}`, `"x"`; two bad answers, then one update
  and the merge) and `test_a_read_before_the_update_failing_every_time_stops`.
  `scripts/fails_on_base.sh 35135b1`: 5 of the 6 fail on 35135b1. The
  `{}` case passes there too: the older code read it as "changed" and
  looked again, which also ended in one update.
- UB-03's residual window: still waiting on the owner.

## Review, round 3

- Loop `update-behind-190-1`, round 3 of 3, Critical.
- Target `884ef21d69b3851b0710c9a0350921fa0b815994`. Prior target
  `35135b18ece278e9040a95693548347f89ec5071`. Slice base
  `6024c1b36ffd51faeab44a05c321d3d41978d150`.
- **Verdict for loop `update-behind-190-1`, round 3, target
  `884ef21d69b3851b0710c9a0350921fa0b815994` is changes required.**
  UB-03 is the sole remaining blocker. The loop ends at round 3
  with the owner decision pending.
- `uv sync --locked`, `make check`, and `git diff --check`
  passed in the detached snapshot. The suite passed 1,698 tests.
  All six focused cases passed on the target. Five failed on
  `35135b1`. The empty-object case passed on both.
- **UB-05 fixed.** At `scripts/merge_when_green.py:643`–`:653`,
  a failed subprocess or unreadable pre-update response raises
  `LookFailed` and enters the bounded retry path at `:723`.
  In a disposable fixture with two connection failures, the target
  accepted the third read, sent one update and merged the new head.
  With persistent failure it stopped on the fifth read with zero
  updates or merges. The prior revision raised on the first read
  in both scenarios.
- **UB-03 (high, blocking, owner decision pending).** The recheck at
  `scripts/merge_when_green.py:643`–`:657` confirms the base is
  `main` before the request. GitHub's update endpoint uses the PR's
  current base and accepts only an expected head SHA. A retarget
  after the recheck can therefore update the branch from a different
  base. This is the remaining gap in the main-only write scope.
  The requested acceptance of that risk is still pending.
  [GitHub update-branch contract](https://docs.github.com/en/rest/pulls/pulls#update-a-pull-request-branch)
- UB-01, UB-02, and UB-04 remain closed. No new blocking findings.

## Owner decision (2026-12-10)

The owner accepts UB-03's residual retargeting window: the few seconds
between the re-read and GitHub's update-branch call, which takes no
expected base. If a retarget lands in that window, nothing is merged
(the next head check stops on a second parent not on origin/main) and
the branch is fixed by hand. The owner asked for a second loop.

## Loop 2

- Loop ID and round: `update-behind-190-2`, round 1 of at most 3
- Implementer: `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Expires (UTC): `2026-12-10 21:52`
- Target: `6024c1b..884ef21`, unchanged since loop 1 round 3, which
  verified UB-01, UB-02, UB-04 and UB-05 and left UB-03 to the owner.
  The ask: confirm that the owner decision above closes UB-03, and
  that nothing else blocks.

## Review, loop 2 round 1

- Loop `update-behind-190-2`, round 1 of 3, Critical.
- Base `6024c1b36ffd51faeab44a05c321d3d41978d150`, target
  `884ef21d69b3851b0710c9a0350921fa0b815994`.
- **Verdict for loop `update-behind-190-2`, round 1, target
  `884ef21d69b3851b0710c9a0350921fa0b815994` is accepted.**
- **UB-03 closed by owner decision.** The decision above accepts
  the residual retargeting window identified in loop 1. The
  pre-update recheck and the subsequent history validation are
  present at `scripts/merge_when_green.py:643` and `:477`.
- The target is the exact commit reviewed in loop 1, round 3.
  `7311ef8` changes only this review record. UB-01, UB-02, UB-04,
  and UB-05 remain closed. No blocking findings remain.
- `uv sync --locked`, `make check`, and `git diff --check`
  passed in the detached target snapshot. The suite passed 1,698 tests.
