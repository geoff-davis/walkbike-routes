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
