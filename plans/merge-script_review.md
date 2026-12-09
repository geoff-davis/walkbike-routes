# Review: merge-script

One file for issue #157. The implementer and reviewer take turns appending;
neither rewrites the other's text.

## Current state

- Status: ready for reviewer
- Next action: review round 1
- Review target: `016b5e3` -> `2561bdaa744f6379f719bfb5d1354ed9a1bc0e31`
- Open findings: none yet
- Decisions needed from the user: none

## Loop

- Loop ID and round: `merge-script-1`, round 1 of at most 3 (the cap is per
  loop; a further loop, `merge-script-2`, starts only when the user says so)
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 20:15`

## Handoff, round 1

- Tier: Critical. The script decides whether a pull request is merged
  under the standing approval (#142), and it deletes a remote branch.
- Intended behavior and acceptance criteria (issue #157):
  - `scripts/merge_when_green.py <PR> --head <SHA> --review plans/<task>_review.md`
    merges only when the PR's head is `--head`, or follows it along first
    parents only through:
    - commits that change exactly the review record and nothing else;
    - merges whose second parent is on `origin/main` and whose tree is the
      tree `git merge-tree --write-tree M^1 M^2` prints (exit 0).
  - Anything else stops it with a reason and exit 1:
    - a commit touching another file;
    - a merge resolved by hand, or carrying a change of its own;
    - a merge of a branch not on main;
    - `--head` not in the head's history, or not on its first-parent line.
  - `--exempt` allows only merges of `origin/main` after the head. It then
    requires every path in `merge-base(origin/main, head)..head` to be exempt
    by AGENTS.md's rule:
    - `docs/**`;
    - `*.md` other than `AGENTS.md` and `CLAUDE.md`;
    - or `uv.lock` alone.
  - Merges only when every check on the head has succeeded, and `quality` and
    `test` are both present. Pending or missing checks wait. Failed,
    cancelled, skipped, neutral or errored checks stop it.
  - Also stops on a conflict (`DIRTY`, `CONFLICTING`), a closed or
    retargeted PR, or the timeout (exit 3).
  - Merges with `gh pr merge --merge --match-head-commit <the head it checked>`.
  - After the PR reads MERGED, it deletes the remote branch with
    `--force-with-lease=<ref>:<merged head>` and leaves a fork's branch
    alone. It prints the local cleanup and never runs it.
  - Failed gh or git calls are retried at the next look, up to five in a row,
    and the failing call is named. This covers both reading the PR and
    checking the head. A merge GitHub refuses is reported and retried, up to
    five times in a row.
  - Bad arguments exit 2:
    - neither or both of `--review` and `--exempt`;
    - a review path that is not `plans/<name>_review.md`;
    - a `--head` that is not a full 40-character SHA.
  - AGENTS.md's Merging section says to run the script rather than merge by
    hand.
- Changed areas:
  - `scripts/merge_when_green.py` (new);
  - `tests/test_merge_when_green.py` (new);
  - `AGENTS.md` (Merging: a paragraph and two command lines).
  - Nothing under `src/` changes.
- Where it came from: bike-safety-ca's `scripts/merge_when_green.py`, with
  the differences issue #157 lists:
  - no update-from-main step (main's protection here is not strict);
  - this repository's allowed-commits rule, checked with local git instead
    of GitHub's commit API;
  - merge commits instead of squash;
  - every check must succeed;
  - the exempt mode;
  - retries when reading the PR fails (bike-safety-ca's lesson, #212).
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `uv run pytest -q -n 4 tests/test_merge_when_green.py` | `2561bda` | 67 passed in 2 s | implementer |
  | `make check` | `2561bda` (same tree) | passed; 1,572 passed; coverage 95.64% | implementer |
  | Mutation probes: each guard below disabled with `sed`, test file run, file restored | `2561bda` | each caught; counts below | implementer |

- Condition inventory (the tests run real git against a bare origin in
  `tmp_path`, with `refs/pull/7/head` published as GitHub keeps it; only gh
  is scripted):

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | Merge tree differs from the clean merge | `test_a_merge_that_adds_a_change_of_its_own_stops`; mutation | caught (1 test fails) | |
  | Merge resolved by hand (merge-tree exits 1) | `test_a_merge_resolved_by_hand_stops` | caught | |
  | Commit after the head touching more than the record | `test_any_other_commit_after_the_accepted_head_stops` (4 cases); mutation | caught (6 fail) | includes an empty commit and another task's record |
  | Second parent not on origin/main | `test_a_merge_of_a_branch_not_on_main_stops`; mutation | caught (1 fails) | |
  | `--head` not in history / only via a second parent | `test_a_head_without_the_accepted_commit_stops`, `test_an_accepted_commit_reached_only_through_a_merge_stops` | caught | |
  | Exempt by path | `test_an_exempt_slice_is_checked_by_path` (7 cases), `..._after_a_merge_of_main`; mutation | caught (4 fail) | |
  | Every check must succeed | `test_every_check_must_succeed` (12 cases); mutation | caught (6 fail) | |
  | Push while waiting | `test_a_push_while_waiting_stops_before_any_merge` | caught | |
  | Failed git calls (fetch, merge-base, rev-list, merge-tree) retried, then stop | `test_a_failed_git_call_is_tried_again`, `test_a_head_that_can_never_be_checked_stops` | caught | the stop comes even while checks still run |
  | Failed PR reads; refused merges | four tests | caught | |
  | Deadline; a sent merge not resent | three tests | caught | |
  | Branch moved, already gone, from a fork; cleanup quoting | four tests | caught | |

- Settled decisions (do not re-report):
  - The review record's path is given explicitly (`--review`), not inferred
    from the branch name: task names and branch names have differed (for
    example, loop `test-speed-2` was recorded in `test-speed_review.md`).
  - The head is checked with local git after fetching `main` and
    `refs/pull/<PR>/head`. The fetch updates `refs/remotes/origin/main`, as
    any `git fetch origin main` does. No other ref is written.
  - `CLAUDE.md` is treated as not exempt, like `AGENTS.md`: it is an agent
    instructions file (it imports AGENTS.md).
  - `mergeStateStatus` must be `CLEAN` or `HAS_HOOKS` before merging. With
    green checks, any other value (such as `BLOCKED` or `UNKNOWN`) waits
    until the timeout. `BEHIND` cannot occur here because main's protection
    is not strict.
  - Dependabot PRs are not a mode of the script: they still go by hand or
    by the user.
- Known limitations and out of scope:
  - The script is not type-checked by `make typecheck`, because mypy's
    `files` are `src` and `tests`, as for the other scripts. Ruff checks it.
  - The exempt path check reads the slice's files from `origin/main`'s
    merge-base. It trusts that the person running it chose `--exempt`
    honestly; the check catches a mistake, not intent.
