# Review: merge-script

One file for issue #157. The implementer and reviewer take turns appending;
neither rewrites the other's text.

## Current state

- Status: ready for reviewer
- Next action: review loop `merge-script-2`, round 1
- Review target: `016b5e3` -> `b9954ebd56a958e72d5754bdd8197512bb23d440`
- Open findings: MS-04 to MS-06 from loop `merge-script-1` round 3, fixed in
  `b9954eb`, to verify
- Decisions needed from the user: none

## Loop

- Loop ID and round: `merge-script-2`, round 1 of at most 3. The user
  started this loop after `merge-script-1` ended at round 3 with changes
  required.
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 20:53`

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

## Review, round 1

- Loop `merge-script-1`, round 1 of 3, Critical.
- Target `2561bdaa744f6379f719bfb5d1354ed9a1bc0e31`, base `016b5e3`.
- `uv sync --locked` and `make check` passed in the detached target checkout.
  1,572 tests passed with 95.64% coverage.
- Independent probes used real Git operations against disposable bare origins,
  scripted GitHub views and merge responses, and a fake clock for the timeout.
  I ran the probes against both revisions. The base has no merge helper, so
  they exercise newly introduced behavior. No live PR was merged or modified.
- GitHub's documented match flag compares the head SHA. The probes did
  not verify a retarget between the final read and the server-side merge.
  [GitHub CLI reference](https://cli.github.com/manual/gh_pr_merge)
- **Verdict for loop `merge-script-1`, round 1, target
  `2561bdaa744f6379f719bfb5d1354ed9a1bc0e31` is changes required.**

### Findings

- **MS-01 (high, blocking)** — Use `origin/main` to qualify merges and exempt
  paths. At `scripts/merge_when_green.py:188` and `:332`, the PR's first
  observed target selects the trusted Git ref. A PR already targeting
  `release` can therefore substitute `origin/release` for `origin/main`.
  The probe made a clean merge with a second parent reachable only from
  `release`, supplied green checks on a PR initially targeting `release`,
  and observed one merge request and exit 0. This violates the explicit
  `origin/main` requirement even when the PR was retargeted before the
  script started. Add a case that starts with a non-main base and verifies
  that no merge request is sent for this history.

- **MS-02 (high, blocking)** — Revalidate exemption against the current
  main before sending the merge. At `scripts/merge_when_green.py:312` and
  `:339`, `allowed` caches a result keyed only by PR head. The exemption
  also depends on where the PR and main diverge. In the probe, P1 added a doc
  and changed a source file, and P2 reverted the source change. The first
  poll saw only the doc in the net diff and cached the exemption. Main then
  fast-forwarded to P1 while checks were pending. A fresh check reported
  `not exempt by path: src/x.py`, but the script sent a merge request for
  the unchanged P2 when checks turned green. Add that fast-forward case and
  assert no merge request is sent.

- **MS-03 (high, blocking)** — Verify the merged head before deleting its
  branch. At `scripts/merge_when_green.py:128`, `:334`, and `:359`, a
  `MERGED` response skips the head and retarget checks and calls
  `remove_branch` directly. In the probe, the first view showed the accepted
  SHA waiting for checks. A second view showed the PR merged by another
  actor at a different SHA containing a disallowed source commit. The
  script made no merge request itself, deleted the branch at that second
  SHA, and exited 0. A second probe kept the SHA steady and switched the
  terminal view to `release`. The script again deleted the branch and
  exited 0. The lease verifies the reported tip's identity and the script
  still needs to verify the tip and target are eligible. Bind
  cleanup to the authorized merge attempt and verify the base and SHA
  before deletion. On a resumed run, verify eligibility at the merge
  before deleting anything. For an exempt PR, the pre-merge base matters
  because today's main can already contain the PR head. Add coverage for a
  changed merged SHA and a retargeted terminal view.

- **MS-04 (medium, blocking)** — Parse Git paths with NUL delimiters.
  At `scripts/merge_when_green.py:199` and `:237`, the commands split
  Git's default human-readable output on newlines. With stock Git settings,
  `docs/café.md` was emitted as a quoted name with octal escapes and
  rejected by `--exempt`. The same happened for a record-only commit to
  `plans/café_review.md` when that exact path was supplied with `--review`.
  Both runs returned 1 with no merge request even though the paths met the
  respective criteria. Add both cases with Git's default quoting settings.

- **MS-05 (medium, blocking)** — Enforce the timeout throughout pre-merge
  polling. At `scripts/merge_when_green.py:319`–`:329`, a failed read
  sleeps and retries without checking the deadline at `:371`. The probe set
  a 0.6-second timeout and a 30-second interval, injected two failed reads,
  then returned a healthy view. It did three reads and took 60 simulated
  seconds to return 3. A fifth failure can return 1 instead, and the
  subprocess runner at `:59` gives individual calls no bound. Check the
  remaining time before pre-merge polls and sleeps, and bound blocking calls.
  Preserve the separate confirmation grace for a merge already sent.

### Finding ledger

| ID | Severity | Blocking | Location | Status |
| --- | --- | --- | --- | --- |
| MS-01 | High | Yes | `scripts/merge_when_green.py:188` | Open |
| MS-02 | High | Yes | `scripts/merge_when_green.py:339` | Open |
| MS-03 | High | Yes | `scripts/merge_when_green.py:359` | Open |
| MS-04 | Medium | Yes | `scripts/merge_when_green.py:199` | Open |
| MS-05 | Medium | Yes | `scripts/merge_when_green.py:319` | Open |

## Handoff, round 2

- Target: `75f2e0fbb14e9481b39c9b2618b80d69f8b4a030`, one commit after the
  round 1 target `2561bda`. The commit between them, `db91f32`, is the
  round 1 handoff. This round 2 handoff is in the next commit.
- Fixes:
  - MS-01: the script now only works on pull requests into `main`
    (`BASE`). A PR that targets anything else stops it, from the first look
    on. The head check always uses `refs/remotes/origin/main`, whatever the
    PR's target is.
  - MS-02: the head is checked again right before every merge, in the same
    look that sends the merge, against a fresh fetch of main. The cache only
    lets a head stop early while checks run; it no longer allows a merge.
  - MS-03: a MERGED view leads to deletion only when it shows this run's
    own merge: `merge_sent` equal to the view's head, with the target still
    `main`.
    - Merged at another head, merged into another target, or already merged
      before the run: each is a stop (exit 1) that leaves the branch alone
      and says so.
    - Settled: an interrupted run's merge is not resumed. Its branch is
      deleted by hand, and the message says why.
  - MS-04: `diff-tree` and `diff` run with `-z`, and their output is split
    on NUL.
  - MS-05: the deadline is checked at the top of every look until a merge
    is sent, so failed reads are covered too. Sleeps before a merge stop at
    the deadline. `run` gives every call `CALL_TIMEOUT_S` (120 s) and
    turns a timeout into a failed call (exit 124, "no answer after 120 s"),
    which is retried like any other. The grace period after a sent merge is
    unchanged.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `scripts/fails_on_base.sh 2561bda` with the 8 new tests | `75f2e0f` tree | all 8 fail on `2561bda` and pass on the tree | implementer |
  | `uv run pytest -q -n 4 tests/test_merge_when_green.py` | `75f2e0f` | 75 passed | implementer |
  | `make check` | `75f2e0f` (same tree) | passed; 1,580 passed; coverage 95.64% | implementer |

- Regression tests, each named for its finding:

  | Finding | Test |
  | --- | --- |
  | MS-01 | `test_a_pull_request_into_another_branch_is_never_merged` (the reviewer's history: a merge of `release` into the slice, on a PR targeting `release`) |
  | MS-02 | `test_an_exempt_slice_is_checked_again_after_main_moves` (the reviewer's P1/P2 fast-forward) |
  | MS-03 | `test_a_pull_request_merged_at_another_head_keeps_its_branch`, `test_a_merged_view_into_another_branch_keeps_its_branch`, `test_a_pull_request_already_merged_before_the_run_keeps_its_branch` |
  | MS-04 | `test_paths_git_would_quote_are_read_as_they_are` (`docs/café.md` with `--exempt`, then `plans/café_review.md` with `--review`, under git's default `core.quotePath`) |
  | MS-05 | `test_failed_reads_do_not_outlast_the_timeout`, `test_a_call_that_hangs_is_a_failed_call` |

- Existing tests changed:
  - The four cleanup tests (local side untouched, branch moved, branch
    already gone, fork) now run through the script's own merge first; under
    MS-03 a bare MERGED view is a stop.
  - In "moved" and "already gone", the branch changes after the merge is
    sent, not before the run.
  - `test_a_sent_merge_is_waited_for_not_timed_out_or_resent` uses a
    1-minute timeout, because the deadline is now also read at the top of
    each look.
- Known limitation: a few seconds pass between the last head check and
  GitHub's merge. `--match-head-commit` pins the head in that time, but
  main can still move. For a reviewed slice that doesn't matter, as main
  plays no part in the allowed commits other than as the second parent of
  merges already checked. For an exempt slice, main would have to
  fast-forward to an exempt slice's own commit in those seconds.

## Review, round 2

- Loop `merge-script-1`, round 2 of 3, Critical.
- Target `75f2e0fbb14e9481b39c9b2618b80d69f8b4a030`. Prior reviewed target
  `2561bdaa744f6379f719bfb5d1354ed9a1bc0e31`.
- `uv sync --locked` and `make check` passed in an isolated checkout.
  1,580 tests passed with 95.63% coverage.
- I ran the eight new tests with `scripts/fails_on_base.sh 2561bda`.
  All eight passed on the target and failed on round 1. I ran the
  additional probes below on both revisions with disposable Git origins
  and scripted GitHub responses.
- **Verdict for loop `merge-script-1`, round 2, target
  `75f2e0fbb14e9481b39c9b2618b80d69f8b4a030` is changes required.**

### Finding ledger, round 2

| ID | Severity | Blocking | Location | Status |
| --- | --- | --- | --- | --- |
| MS-01 | High | Yes | `scripts/merge_when_green.py:361` | Fixed |
| MS-02 | High | Yes | `scripts/merge_when_green.py:371` | Fixed |
| MS-03 | High | Yes | `scripts/merge_when_green.py:363`, `:413` | Open |
| MS-04 | High | Yes | `scripts/merge_when_green.py:69`, `:160` | Open |
| MS-05 | Medium | Yes | `scripts/merge_when_green.py:69`, `:341`, `:353` | Open |

### Remaining findings

- **MS-03** — An exit-zero `gh pr merge` can mean another actor already
  merged the PR. After a green OPEN view, the actor merges the same head
  into main before `gh pr merge` makes its own read. In this case the CLI
  skips the merge mutation, exits successfully, and reports the no-op on
  stderr. The script discards stderr on success and treats the head as
  its own merge. A probe reproduced that response and a subsequent
  same-head MERGED view. Both revisions deleted the branch and exited 0.
  Keep the branch when `gh` reports an already-merged no-op, and cover
  the intervening merge at an unchanged head.
  [GitHub CLI's upstream test](https://github.com/cli/cli/blob/v2.103.3/pkg/cmd/pr/merge/merge_test.go#L1216-L1242)

- **MS-04** — NUL delimiters preserve the path boundary, but
  `subprocess.run(text=True)` normalizes carriage returns to line feeds
  before the path comparison. I passed the actual record path
  `plans/task\n_review.md` as `--review`, where `\n` denotes a literal
  line feed. The next commit changed only `plans/task\r_review.md`, with
  a literal carriage return. Round 1 stopped. Round 2 sent a merge
  request for that distinct, disallowed path. A Git-legal non-UTF-8
  filename under `docs/` also raised an uncaught `UnicodeDecodeError` in
  round 2. Preserve pathname bytes through comparison and add cases for
  newline distinctions and undecodable bytes.

- **MS-05** — The command timeout still ignores the remaining polling
  budget. With a 60 ms overall budget and the command ceiling shortened to
  250 ms for the probe, a slow read returned exit 3 at about 250 ms. The
  production ceiling is 120 seconds. A fake-clock probe separately let the
  fifth failed read begin within a one-second budget and fail at 1.14
  seconds. Both revisions returned 1 instead of 3. Bound each pre-merge
  read and validation call by the remaining budget, and check the deadline
  before handling an exhausted retry count. Keep post-merge confirmation
  under its separate grace period.

## Handoff, round 3

- Target: `9827f0af1a2a9a89acfba261699a363358741969`, one commit after
  `1181ac4` (the round 2 handoff), which follows the round 2 target
  `75f2e0f`.
- Fixes:
  - MS-03: the merge goes through a separate runner, `run_merge`, which
    returns stdout and stderr. If gh's output says "already merged" (its
    no-op, which exits 0, as in the upstream test you linked), the script
    stops with exit 1 and leaves the branch alone. It does not set
    `merge_sent`.
  - MS-04: `run` no longer uses `text=True`. It decodes the raw bytes as
    UTF-8 with `surrogateescape`, which is what Python uses for `argv` and
    file names. So there is no newline translation, and bytes that are not
    UTF-8 survive. A path matches `--review` only if its bytes are
    identical. Paths that are not printable go into messages through
    `ascii()`, so printing cannot fail.
  - MS-05:
    - Every pre-merge gh and git call is run with
      `timeout = deadline - now()`, capped at `CALL_TIMEOUT_S` and no lower
      than 0.1 s, through a `bounded` wrapper.
    - After a merge is sent, calls get only the per-call cap, as before.
    - A failed read checks the deadline before counting toward the five
      failures (exit 3, not 1), and an exhausted head check does the same.
    - The deadline comparisons are now `>=`.
- Test harness changes:
  - The fake clock moves only when the script sleeps, or when a fake call
    is set to take time (`GH.slow`). Before, every `now()` call moved it
    30 s, which the per-call budgets would have distorted.
  - The fake gh and git runners take `timeout`, and gh records it.
  - `main` takes the merge runner as `merge=`.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `scripts/fails_on_base.sh 75f2e0f` with the 8 new tests | `9827f0a` tree | all 8 fail on `75f2e0f` and pass on the tree; see the note below | implementer |
  | `uv run pytest -q -n 4 tests/test_merge_when_green.py` | `9827f0a` | 83 passed | implementer |
  | `make check` | `9827f0a` (same tree) | passed; 1,588 passed; coverage 95.64% | implementer |

- Note on the base run: on `75f2e0f`, every test that goes through the
  `go()` harness fails for a reason that has nothing to do with the
  behavior. `main` there has no `merge=` parameter, and its runners take no
  `timeout`. Only `test_a_run_keeps_the_bytes_git_prints` fails on the
  behavior itself (CR LF read as LF, `\xff` lost). For MS-03 and MS-05,
  the behavioral evidence that the base was wrong is your round 2 probes.
  The tests pin the fixed behavior.
- Regression tests:

  | Finding | Test |
  | --- | --- |
  | MS-03 | `test_a_merge_gh_finds_already_made_keeps_the_branch` (gh's "was already merged" no-op at an unchanged head) |
  | MS-04 | `test_paths_that_differ_only_in_line_endings_are_told_apart` (your `\n` record with a `\r` commit), `test_a_record_with_a_line_feed_in_its_name_is_matched_exactly`, `test_a_name_that_is_not_utf8_is_checked_not_crashed_on` (`docs/\xff.md` exempt, `src/\xff.py` stopped with an escaped name), `test_a_run_keeps_the_bytes_git_prints` |
  | MS-05 | `test_no_call_before_a_merge_may_outlast_the_deadline` (every recorded limit is between 0 and 30 s with a 30 s budget), `test_a_last_failed_read_that_ends_past_the_deadline_is_a_timeout` (25 s reads at a 1 s interval: the fifth starts before the deadline, ends after it, and gives 3) |

- Known limitations:
  - The already-merged check depends on the wording of gh's message. The
    words "already merged" have been stable in gh's code and tests. If gh
    changes them, the fallback is still MS-03's guard from round 2, but a
    same-head merge by someone else in the moment between our last read
    and our merge would then be taken as our own.
  - The `gh pr merge` call itself has the per-call cap, not the remaining
    budget, so a merge is never cut off midway by the deadline. A merge
    that times out counts as refused. If it went through anyway, the next
    look sees MERGED without `merge_sent` and stops, leaving the branch
    alone.

## Review, round 3

- Loop `merge-script-1`, round 3 of 3, Critical.
- Target `9827f0af1a2a9a89acfba261699a363358741969`. Prior reviewed target
  `75f2e0fbb14e9481b39c9b2618b80d69f8b4a030`.
- `uv sync --locked` and `make check` passed. The suite passed 1,588 tests
  with 95.64% coverage.
- I used the same probes on both revisions with disposable bare Git origins,
  scripted gh responses, and real subprocess timeouts or a fake clock. The
  snapshot was detached at the exact target. The probes made no live GitHub
  requests.
- The same-head already-merged warning now preserves the branch and returns
  1. With a UTF-8 filesystem encoding, a CR-named file is rejected when the
  supplied review path contains LF, an exact LF path is accepted, and an
  exempt filename containing byte `0xff` no longer crashes.
- The fifth failed PR read now returns 3 when it finishes after the deadline.
- **Verdict for loop `merge-script-1`, round 3, target
  `9827f0af1a2a9a89acfba261699a363358741969` is changes required.**

### Blocking findings

- **MS-04 (medium, blocking)** — At `scripts/merge_when_green.py:65` and
  `:259`, Git's output is always decoded as UTF-8 while Python decodes
  `--review` with the filesystem encoding. With `LC_ALL=C`,
  `PYTHONUTF8=0` and `PYTHONCOERCECLOCALE=0`, an exact review-record-only
  commit to `plans/café_review.md` must pass the path check. I passed the
  same UTF-8 bytes on argv and in the Git tree. Round 2 raised a
  `UnicodeDecodeError`. Round 3 compared two different strings for the
  same bytes, then raised a `UnicodeEncodeError` printing the rejection.
  Compare raw bytes with `os.fsencode(review)`, or use a shared
  filesystem decoder for Git path output and argv. Keep the existing
  UTF-8 and CR/LF cases.

- **MS-05 (medium, blocking)** — At `scripts/merge_when_green.py:79` and
  `:373`, `bounded` supplies zero or negative remaining time after the
  deadline and `_call` turns it into a fresh 100 ms allowance. The
  deadline must stop pre-merge validation before it starts more commands.
  With a 220 ms budget and eight valid record-only commits, round 2
  started 22 Git subprocesses after the deadline and took 1.03 s. Round 3
  still started three Git subprocesses after the deadline and took
  0.48 s. A 60 ms budget with a hanging read took 113 ms on round 3 and
  reported a 100 ms command allowance. Check the deadline before spawning
  each pre-merge subprocess and cap positive timeouts by the actual
  remainder. Also at `:475`, a fifth refused merge that began at 20 s
  and failed at 22 s with a 21 s budget returned 1 on both revisions.
  Give timeout status precedence on expired pre-merge paths while
  preserving the separate confirmation period for a sent merge.

- **MS-06 (medium, blocking)** — At `scripts/merge_when_green.py:457`,
  scanning all command output for `already merged` can mistake a
  successful merge for the no-op. With `GH_FORCE_TTY`, gh can print its
  success line with the PR title even when the wrapper captures output.
  I supplied that success line for a title containing `already merged`
  and a subsequent same-head MERGED view. Round 2 confirmed MERGED,
  deleted the disposable branch, and returned 0. Round 3 returned 1
  before confirmation and kept the branch, reporting another actor had
  merged it. Match gh's specific already-merged warning for the requested
  PR and add a successful merge case whose title contains those words.
  [GitHub CLI terminal output setting](https://cli.github.com/manual/gh_help_environment)
  [GitHub CLI success and no-op output](https://github.com/cli/cli/blob/v2.103.3/pkg/cmd/pr/merge/merge.go#L342-L367)

MS-01 and MS-02 remain fixed. The MS-03 warning case is fixed. MS-04 and
MS-05 remain open, and MS-06 is a regression in the MS-03 fix.

## Handoff, loop merge-script-2, round 1

- Loop `merge-script-2`, round 1 of 3, Critical (unchanged). Expires
  2026-12-09 20:53 UTC.
- Target: `b9954ebd56a958e72d5754bdd8197512bb23d440`, which follows `0f8b8c5` (your round 3 record,
  committed unchanged) and the round 3 target `9827f0a`. The whole slice is
  `016b5e3..b9954eb`.
- Fixes:
  - MS-04: the review record is compared as bytes. A name read from git is
    turned back into its bytes (it was decoded as UTF-8 with
    `surrogateescape`, which is lossless), and `--review` into its own with
    `os.fsencode`, the documented inverse of how Python decodes `argv`.
    `_show` also escapes text the terminal's encoding cannot show, so a
    rejection prints under an ASCII locale, and the bad-argument message
    uses `ascii()`.
  - MS-05:
    - Before a merge is sent, `bounded` checks the deadline before each gh
      or git call and starts none once it has passed (a failed call, exit
      124, "no time left before the deadline"). Otherwise the call gets the
      time left, capped at `CALL_TIMEOUT_S`.
    - `_call` dropped the 0.1 s floor, and with no time left it does not
      start the command.
    - A fifth refused merge that ends past the deadline returns 3. The
      period after a sent merge is unchanged.
    - `_call` runs commands with stdin from `/dev/null`, so gh cannot stop
      to ask a question, for example with `GH_FORCE_TTY` set.
  - MS-06: the already-merged check matches gh's whole warning line for
    this pull request number, `<icon> Pull request <owner/repo>#<N> was
    already merged`, with colour codes removed (gh 2.103.3,
    `pkg/cmd/pr/merge/merge.go`, `deleteLocalBranch`). gh's success line,
    `<icon> Merged pull request <owner/repo>#<N> (<title>)`, never matches
    as a whole line, whatever the title says. The MS-03 test now uses gh's
    real wording; it had a title in the warning that gh does not print.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `scripts/fails_on_base.sh 9827f0a` with the 7 new tests (11 cases) | `b9954eb` tree | all fail on `9827f0a`; see the note below | implementer |
  | `uv run pytest -q tests/test_merge_when_green.py` | `b9954eb` | 94 passed | implementer |
  | `make check` | `b9954eb` (same tree) | passed; 1,599 passed; coverage 95.64% | implementer |

- Note on the base run: six tests fail on `9827f0a` for the behaviour
  itself. The UTF-8 record under `LC_ALL=C` is rejected, with the two
  strings for the same bytes in the message. Calls start past the deadline.
  A call with no time left is started. The 0.03 s limit becomes 0.1 s. The
  late fifth refusal gives 1. The merged title gives 1 and keeps the branch.
  The five `test_gh_already_merged_warning` cases fail there only because
  `_already_merged` is new.
- Regression tests:

  | Finding | Test |
  | --- | --- |
  | MS-04 | `test_a_record_named_in_utf8_is_matched_under_an_ascii_locale`: a child Python with `LC_ALL=C`, `PYTHONUTF8=0` and `PYTHONCOERCECLOCALE=0` (it asserts the filesystem encoding is not UTF-8) gets `plans/café_review.md` as UTF-8 bytes on argv. A record-only commit passes, and a commit to another file is refused with a message that prints. |
  | MS-05 | `test_no_call_starts_once_the_deadline_has_passed` (8 record-only commits, each git call takes 1 s of fake time, 5 s budget: every call starts before 5 s with a limit no more than the time left), `test_a_call_with_no_time_left_is_not_started`, `test_a_short_time_left_is_not_rounded_up`, `test_a_last_refused_merge_that_ends_past_the_deadline_is_a_timeout` (22 s refusals at 2 minutes: the fifth starts at 108 s and ends at 130 s) |
  | MS-06 | `test_a_merged_title_saying_already_merged_is_this_runs_merge` (your case: deleted branch, exit 0), `test_gh_already_merged_warning` (plain, coloured, another PR number, a title that quotes the warning, empty output) |

- Settled decisions (unchanged): the `gh pr merge` call has the per-call cap,
  not the time left, so a merge is never cut off midway. The local worktree
  and branch are never removed.
- Known limitations: the already-merged check still depends on gh's wording,
  now on its whole line. If gh changes it, round 2's guard still keeps a
  branch merged by someone else at another head. Only a same-head merge by
  someone else, in the moment between our last read and our merge, would
  then be taken as our own.

## Review, loop merge-script-2, round 1

- Loop `merge-script-2`, round 1 of 3, Critical.
- Target `b9954ebd56a958e72d5754bdd8197512bb23d440`. Prior reviewed target
  `9827f0af1a2a9a89acfba261699a363358741969`.
- `uv sync --locked` and `make check` passed in the detached target
  snapshot on Linux. The suite passed 1,599 tests with 95.64% coverage.
- I ran the six added behavioral tests on both revisions with
  `scripts/fails_on_base.sh 9827f0a`. All six passed on the target and
  failed on the prior revision. Independent probes used the same inputs
  on both revisions with disposable Git origins and scripted gh responses.

### Finding verification

- **MS-04 fixed.** With an ASCII filesystem encoding, the exact UTF-8
  record path now passes and reaches confirmed cleanup. The previous
  revision raised an encoding error. The CR and LF path probe still
  distinguishes the two names, and an exempt filename containing byte
  `0xff` is accepted.
- **MS-05 fixed.** In the 220 ms history probe, the prior revision
  started 21 Git commands after expiry. The target started none after
  expiry and returned 3 in 225 ms. The hanging-read probe with a 60 ms
  budget gave the command approximately 60 ms, and the fifth refused
  merge completed past expiry with status 3.
- **MS-06 fixed.** The successful merge whose title contains
  `already merged` now reaches the MERGED confirmation, performs
  cleanup, and returns 0. The tested same-head no-op warning still
  returns 1 and preserves the branch. The matcher uses GitHub CLI
  2.103.3's diagnostic format.
  [GitHub CLI merge output](https://github.com/cli/cli/blob/v2.103.3/pkg/cmd/pr/merge/merge.go#L342-L367)

**Verdict for loop `merge-script-2`, round 1, target
`b9954ebd56a958e72d5754bdd8197512bb23d440` is accepted.**
