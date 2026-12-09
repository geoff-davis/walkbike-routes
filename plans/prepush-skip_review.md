# Review: prepush-skip

## Current state

- Status: complete
- Next action: none; accepted in loop `prepush-skip-2`, round 2, at `96e422a`
- Review target: `633e3a1` -> `96e422a`
- Open findings: none (PS-1 to PS-9 fixed and verified)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `prepush-skip-2`, round 2 of at most 3. Started at the
  user's request after `prepush-skip-1` used its three rounds (verdict below:
  changes required for PS-7).
- Implementer (the reviewer replies here): `walkbike-implementer-3` (Claude), pane `wG:p6`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09T00:10Z`
- Loop 1 history: the branch was rebased onto `origin/main` `633e3a1`
  (Python 3.15 floor, #149) before this loop, with no conflicts. Old to new:
  `094e179` -> `dc54034`, `f4c6ae6` -> `50db288`, `3f52cab` -> `681e945`.
  Loop 1 sections below keep the old IDs.

## Handoff, round 1

- Tier: Standard (a hook may now skip the tests; changed logic in `make check`)
- Intended behavior and acceptance criteria (issue #141):
  - A full passing `make check` records the tree of the files on disk: tracked
    files plus untracked files that are not ignored, not `HEAD`. The record
    goes to `$(git rev-parse --git-common-dir)/walkbike-checked-trees` (shared
    by worktrees, never committed), last 50 kept.
  - The pre-push `pytest` hook skips the tests only if the pushed commit
    (`PRE_COMMIT_TO_REF`, else `HEAD`) has a tree that differs from some
    recorded tree in nothing but `plans/<name>_review.md` (top level of
    `plans/` only). Anything else runs `uv run --locked pytest -q -n 8` as
    before.
  - Nothing is recorded when: a step fails; `PYTEST_ARGS` or `PYTEST_ADDOPTS`
    is set (a partial run); the files on disk changed between the snapshot and
    the end of the run; `make -n check` (GNU make runs `$(MAKE)` lines under
    `-n`, so a dry run would otherwise record an untested tree).
  - Any error (missing record file, unknown ref, a recorded tree whose object is
    gone) means not verified, so the tests run. Fails closed.
  - `make check` keeps its order (lint, typecheck, test) under `make -j`, now
    as one `&&`-chained shell line.
  - AGENTS.md: a note on the skip, and on SSH keepalives for pushes with long
    hooks.
- Changed areas: `scripts/checked_tree.sh` (new), `scripts/prepush_tests.sh`
  (new), `Makefile` (`check`, `DRY_RUN`), `.pre-commit-config.yaml` (pytest
  entry, `verbose: true` so the skip line shows), `tests/test_checked_tree.py`
  (new), `AGENTS.md`. Consumers: the pre-push hook in every worktree; CI does
  not call `make check` (it calls lint, typecheck and test separately), so CI
  is unaffected.
- Pattern inventory: the only test-running hook is `pytest`; the other pre-push
  hook, `check-branch-fresh`, is unchanged.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `uv run pytest -q tests/test_checked_tree.py` | `094e179` | 20 passed | implementer |
  | the same | `c0b3900` | fails: the scripts do not exist (whole feature is new) | implementer |
  | `make check` | working tree that became `094e179` | 1428 passed, 95.63% coverage; tree `8e6ea84` recorded | implementer |
  | `scripts/checked_tree.sh verified HEAD` | `094e179` | exit 0, prints `8e6ea84...` | implementer |
  | `make -n check` (no record file present) | working tree | record file still absent | implementer |
  | `make -n check PYTEST_ARGS="-k 'a or b'"` | working tree | prints the recipe, no shell quoting error | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | checked tree, same commit | `test_a_checked_commit_is_verified`, `test_the_hook_skips_a_checked_push` | caught | |
  | no record yet | `test_nothing_is_verified_before_a_check`, `test_the_hook_runs_the_tests_on_an_unchecked_push` | caught | fake `uv` on PATH shows the run |
  | only review records changed (edit and add) | `test_a_later_review_record_does_not_need_the_tests_again` | caught | |
  | code, `plans/notes.md`, `plans/deep/x_review.md`, top-level `x_review.md` | `test_any_other_change_needs_the_tests` | caught | |
  | deletion | `test_a_deleted_file_needs_the_tests` | caught | |
  | dirty or untracked at snapshot; partial commit of the checked edits | `test_the_check_covers_the_files_on_disk_not_the_last_commit` | caught | |
  | ignored files | `test_ignored_files_are_not_part_of_the_tree` | caught | |
  | files changed mid-run | `test_files_changed_during_the_run_are_not_recorded` | caught | |
  | `PYTEST_ARGS` / `PYTEST_ADDOPTS` | `test_a_partial_run_is_not_recorded` | caught | the Makefile passes `set`, not the value |
  | missing tree object in record | `test_a_record_naming_a_missing_tree_is_not_trusted` | caught | |
  | unknown ref | `test_an_unknown_ref_is_not_verified` | caught | |
  | record trimmed to 50 | `test_records_keep_the_last_fifty` | caught | |
  | worktrees share records | `test_worktrees_share_the_records` | caught | |
  | pushed ref, not HEAD | `test_the_hook_checks_the_pushed_commit_not_head` | caught | |
  | `make -n check` | manual probe above | caught by probe, no test | |
  | prek passes `PRE_COMMIT_TO_REF` | `strings` on the prek 0.6.0 binary lists it | probe only | real push of this branch will show it |

- Settled decisions (do not re-report):
  - The snapshot is the working tree, not `HEAD`, on purpose (see criteria).
  - Only `plans/*_review.md` may differ: no test reads `plans/`, and those are
    the files written after `make check` during review. Other docs still run
    the tests; widening that is out of scope.
  - Records are local state in the git directory, untracked; trust is the same
    as the hooks themselves (anyone who can write `.git` can rewrite hooks).
  - `make test` alone records nothing; only `make check`.
- Known limitations and out of scope:
  - A record says the tests passed on that tree then; a test that depends on
    something outside the tree (network, time, `data/`) could change result.
    Same as trusting a local `make check` today; CI still runs everything.
  - Pushing several refs at once: pre-commit runs pre-push hooks once per
    pushed ref, and I assume prek does the same (not verified); if it ran
    once, `PRE_COMMIT_TO_REF` would name one of them.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| PS-1 | Medium | yes | `Makefile` check | fixed | `f4c6ae6`; `test_make_flags_that_skip_or_hide_the_tests_record_nothing[-t,-i,-ik]` fail on `094e179` |
| PS-2 | Medium | yes | `scripts/checked_tree.sh` snapshot | fixed | `f4c6ae6`; `test_index_flags_do_not_hide_files_on_disk` (both) fail on `094e179` |
| PS-3 | Medium | yes | `scripts/prepush_tests.sh` | fixed | `f4c6ae6`; `test_a_second_unchecked_ref_runs_the_tests[checked first]`, option and config cases fail on `094e179` |
| PS-4 | Medium | yes | `Makefile` check, snapshot | fixed | `f4c6ae6`; `test_a_failed_snapshot_still_runs_the_checks` fails on `094e179` |
| PS-6 | Medium | yes | `scripts/checked_tree.sh` snapshot | fixed | `3f52cab`; three tests (tracked, staged, `rm --cached` ignored files) fail on `f4c6ae6` |
| PS-7 | Medium | yes | `scripts/checked_tree.sh` snapshot | fixed | `0b45c81`; `test_a_damaged_index_gives_no_snapshot_and_no_record`, `test_a_damaged_index_still_runs_the_checks` fail on `681e945` |
| PS-8 | Low | no | `scripts/checked_tree.sh` snapshot | fixed | `0b45c81`; `test_a_file_replaced_by_a_directory_is_snapshotted` fails on `681e945` |
| PS-9 | Medium | yes | `scripts/checked_tree.sh` `tracked_paths` | fixed | `96e422a`; `test_a_broken_head_ref_gives_no_snapshot`, `test_a_branch_with_no_commit_gives_no_snapshot` fail on `0b45c81` |
| PS-5 | Low | no | `scripts/checked_tree.sh` record | fixed | `f4c6ae6`; `test_checks_finishing_together_keep_every_record` (20 writers, 3 runs) |

## Reviewer verdict, round 1

- Loop `prepush-skip-1`, round 1 (Standard).
- Target `c0b3900..094e179` on `prepush-skip`.
  - Base `c0b3900324402e369950ee5b92c754a650ab1e35`.
  - Head `094e17914cbe9c9bb1fa0c845f525bad8e4af121`.
- **Changes required** at `094e17914cbe9c9bb1fa0c845f525bad8e4af121`.
- `uv sync --locked --offline` and `git diff --check` passed. On Python 3.14.3,
  the clean eight-worker `make check` passed all 1,428 tests, recorded
  `8e6ea84b62c5a96d236414785611bfbb8140fdcd`, and the hook skipped for that
  exact `HEAD`. `make -n check` created no record. Test scratch files were
  outside the checkout for the clean run.

### PS-1 — Make can stamp a check that never passed

Medium, blocking, open. `Makefile:44` and `Makefile:51`.

In a throwaway repo using the committed Makefile and a test stub that
logs every invocation, `make -t check` ran zero lint, typecheck or test
commands. It still wrote a record, and the head hook skipped for that tree.
`make -i check` also wrote a record and enabled the skip when the pytest
stub exited 1 and Make reported the ignored failure. The same probes
on the base left the old full-test hook invocation in place. The skip
requires a full, passing check.

### PS-2 — A copied Git index can hide files that the tests see

Medium, blocking, open. `scripts/checked_tree.sh:24`.

In a synthetic repo, commit `code.py` with `x = 1`, mark it
`--assume-unchanged` in the index, and edit it on disk to `x = 2`. The
check’s test stub read `x = 2`, but the copied index retained `x = 1`.
The head recorded the `HEAD` tree and skipped pre-push. The base ran
the fallback tests. The stamp must identify the files read by the checks.

### PS-3 — A checked first ref can skip pytest for an unchecked second ref

Medium, blocking, open. `scripts/prepush_tests.sh:9`.

With the locked prek 0.6.0 `hook-impl` and two synthetic Git pre-push
input lines, prek invoked the hook once and exported the first ref’s
SHA. With the first tree recorded and the second tree unchecked, the
head skipped pytest for the entire push. Sending the unchecked ref
alone or first ran the tests. The base hook ran pytest for the same
two-ref input with the unchecked tree checked out. A skip must account
for every ref the invocation covers.

### PS-4 — A snapshot error stops make check before lint

Medium, blocking, open. `Makefile:47` and `scripts/checked_tree.sh:36`.

With a changed tracked file and a read-only Git object directory in
the same synthetic repo on both revisions, base `make check` invoked
lint, typecheck and pytest. Head `make check` exited 2 before any of
them because the snapshot could not write the changed blob. The
check record is optional. A failed snapshot should leave the normal
checks available and leave no stamp.

### PS-5 — Concurrent writers can lose one checked tree

Low, non-blocking, open. `scripts/checked_tree.sh:59`.

A controlled two-worktree probe paused the two record writers after
both had opened the shared `.tmp` path. Both commands exited 0, one
`mv` reported the temporary file absent, and only one tree survived.
The dropped entry causes an extra test run. Home is #141’s shared
record handling.

## Handoff, round 2

- Target: `c0b3900` -> `f4c6ae6`; the fixes are `094e179..f4c6ae6`.
- PS-1: `NO_RECORD` is set when the single-letter flags in `MAKEFLAGS`
  include `n`, `t`, `q` or `i`; the record step is then `true`.
- PS-2: the snapshot starts from an empty temporary index (no copy of the
  real one). The repository is about 370 files, so hashing is quick.
- PS-3: confirmed your finding with prek 0.6.0 `hook-impl` and two input
  lines: one invocation, first ref only, hook stdin empty. The hook can't see
  the other refs, so it now also has to show that the push covers one ref.
  It walks up to 8 ancestors in `/proc` to the nearest `git` process and
  parses its argv: git's global options, then `push`, then only an allowlist
  of options (`-u`, `-q`, `-v`, `-f`, `--force-with-lease[=…]`,
  `--force-if-includes`, `--[no-]progress`, `--porcelain`, `-n`), then at most
  `remote refspec`. A refspec with `*`, `:` or `+:` fails. With no refspec,
  `push.default` must be simple, current, upstream or tracking and no
  `remote.*.push` may be set. In every case `push.followTags` must be false
  and no remote may have `mirror` set. If anything is unknown or missing
  (no `/proc`, no git ancestor, another subcommand), the tests run. Tests
  drive a real `git push` to a local bare remote through a shim that, like
  prek, passes only the first ref.
- PS-4: `tree=$(snapshot 2>/dev/null) || tree=`, then the checks; the record
  step runs only for a non-empty tree. The snapshot prints nothing on
  failure.
- PS-5: records are appended in a subshell holding `flock` on
  `walkbike-checked-trees.lock`, when `flock` exists (util-linux), through a
  `mktemp` file in the same directory. Without `flock`, a line can still be
  lost, which costs one extra test run.
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `uv run pytest -q tests/test_checked_tree.py` (3 runs) | `f4c6ae6` | 44 passed |
  | the new test file against `094e179`'s scripts and Makefile | `094e179` | 14 fail: PS-1 (3), PS-2 (2), PS-3 (8), PS-4 (1) |
  | `make check` | tree of `f4c6ae6` | 1452 passed, 95.63%; recorded `9a09e0a` |

- Known limitations (new): the skip is Linux-only (`/proc`), so other systems
  always run the tests. A `git push` wrapped by another git process, such as
  an alias calling `git push`, finds the nearest git ancestor; an alias name
  is not `push`, so the tests run.

## Reviewer verdict, round 2

- Loop `prepush-skip-1`, round 2 (Standard).
- Target `c0b3900..f4c6ae6` on `prepush-skip`.
  - Base `c0b3900324402e369950ee5b92c754a650ab1e35`.
  - Head `f4c6ae67ec5b5727d568c74fa6d6c0130c6b7b6e`.
- **Changes required** at `f4c6ae67ec5b5727d568c74fa6d6c0130c6b7b6e`.
  PS-1 through PS-5 are verified fixed. PS-6 is open.
- The same focused test file gave 44 passes on `f4c6ae6` and 15 expected
  failures on `094e179`, including the concurrent record test. An actual
  prek 0.6.0 hook in a synthetic local repository ran pytest with a
  checked first ref and unchecked second ref on the head. It skipped
  for an ordinary checked single-ref push.
- `uv sync --locked --offline` and `git diff --check` passed. The clean
  eight-worker `make check` passed all 1,452 tests on Python 3.14.3,
  and `verified HEAD` found the matching recorded tree.

### PS-6 — A fresh index drops tracked paths that match ignore rules

Medium, blocking, open. `scripts/checked_tree.sh:31`.

In a synthetic repo, add an ignore rule for `tracked-fixture.txt` and
force-add the fixture so it is tracked. The pytest stub in `make check`
reads the fixture in both revisions. On `f4c6ae6`, `git add -A` into the
empty index omits it from the recorded tree. After committing its removal
and deleting the working copy, the pushed tree equals the erroneous
record. A single-ref push to a local bare remote with the actual prek
hook skips pytest for the tree without the fixture.

The same probe on `094e179` includes the tracked fixture in the record
and runs the fallback tests for the later commit. A snapshot must include
tracked paths even when an ignore rule matches them, because the checks
can depend on those files.

## Handoff, round 3

- Target: `c0b3900` -> `3f52cab`; the fix is `f4c6ae6..3f52cab`.
- PS-6: confirmed. The snapshot now feeds every path from `git ls-files`
  (the real index, staged paths included) and `git ls-tree -r HEAD` to
  `git update-index --add --remove -z --stdin` on the fresh index. That
  reads each file from disk whatever the ignore rules say, and drops a path
  missing on disk. `git add -A` then adds untracked files that are not
  ignored. Index flags (assume-unchanged, skip-worktree) are not copied:
  only the path names are taken. PS-2's tests still pass.
- Same class, also covered: a staged force-added file not yet committed,
  and a file still on disk after `git rm --cached` (from HEAD) that an
  ignore rule matches. In both, the tests may read the file.
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `uv run pytest -q tests/test_checked_tree.py` | `3f52cab` | 47 passed |
  | the new test file against `f4c6ae6`'s scripts | `f4c6ae6` | 3 fail (the new tests), 44 pass |
  | `make check` | tree of `3f52cab` | 1455 passed; recorded `ceb5894`, `verified HEAD` exits 0 |

- Remaining limitation (unchanged, in round 1): an ignored, untracked file
  on disk that a test reads (e.g. under `data/`) is outside the tree.

## Reviewer verdict, round 3

- Loop `prepush-skip-1`, round 3 of 3 (Standard).
- Target `c0b3900..3f52cab` on `prepush-skip`.
  - Base `c0b3900324402e369950ee5b92c754a650ab1e35`.
  - Head `3f52caba2c05a3dfc3a7238e9c3b1289649cfd26`.
- **Changes required** at `3f52caba2c05a3dfc3a7238e9c3b1289649cfd26`.
  PS-6 is fixed for a readable Git index. PS-7 blocks acceptance.
- The same focused test file gave 47 passes on `3f52cab` and 3 failures
  with 44 passes on `f4c6ae6`. The three failures cover the tracked,
  staged, and `git rm --cached` ignored-file cases.
- In the original synthetic prek push, `3f52cab` recorded the tracked
  fixture and ran pytest after the fixture was removed. The checked
  single-ref push still skipped.
- `uv sync --locked --offline` and `git diff --check` passed. The clean
  eight-worker `make check` passed all 1,455 tests on Python 3.14.3, and
  `verified HEAD` matched its record.

### PS-7 — Git index errors can still produce a trusted check record

Medium, blocking, open. `scripts/checked_tree.sh:35`.

If `git ls-files -z` fails, the next pipeline command can still succeed
using the filenames from `HEAD`. In a synthetic repo, force-stage an
ignored fixture and simulate a truncated real index. `git ls-files`
exits 128. The test stub still reads the fixture during `make check`,
but `3f52cab` writes a record for the `HEAD` tree without it. Restore
the index and remove the staged fixture. The actual prek hook skips
pytest when pushing `HEAD` to a local bare remote.

The same probe also skips on `f4c6ae6`. On `c0b3900`, `make check`
writes no record and the hook runs pytest. Incomplete enumeration
must leave the normal checks available and suppress the record.

### PS-8 — A file replaced by a directory can prevent a stamp

Low, non-blocking, open. `scripts/checked_tree.sh:37`.

Stage a replacement of tracked file `feature` by directory
`feature/` containing `module.py` before committing. The snapshot on
`3f52cab` exits 1, while `f4c6ae6` returns the staged tree. This fails
closed and can cost an extra test run. Home is #141’s snapshot handling.

## Loop prepush-skip-2: handoff, round 1

- Tier: Standard. Target `633e3a1` -> `0b45c81`: the whole branch. Commits
  `dc54034`, `50db288`, `681e945` are loop 1's three, rebased; `0b45c81` is
  new.
- PS-7: `tracked_paths` writes the index list (`git ls-files -z`) and then,
  if HEAD exists, the HEAD list (`git ls-tree -r -z --name-only HEAD`) to a
  file, returning non-zero if either command fails. The snapshot fails and
  prints nothing, so `make check` runs its checks and records nothing (the
  PS-4 path). Only a repository with no commit skips the HEAD list.
- PS-8: before `update-index`, a path that is now a real directory (not a
  symlink) is dropped from the list; `add -A` adds the directory's files.
- Found while testing PS-7: git does not verify the index checksum when
  reading, so an index cut in half was read as garbage and `ls-files` exited 0
  with wrong paths. Only damage git itself reports (here, cut short of the
  header: exit 128) can be caught. A silently misread index is a limitation
  shared with every git command; I did not add our own checksum check.
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `uv run pytest -q tests/test_checked_tree.py` | `0b45c81` | 50 passed |
  | the same test file against `681e945`'s scripts | `681e945` | 3 fail (PS-7 x2, PS-8), 47 pass |
  | `make check` (Python 3.15) | tree of `0b45c81` | 1477 passed; recorded `1851d40`, `verified HEAD` exits 0 |

- Settled decisions from loop 1 stand (see Handoff, round 1).

## Reviewer verdict, loop prepush-skip-2, round 1

- **Changes required** for loop `prepush-skip-2`, round 1 (Standard).
  PS-7 and PS-8 are verified fixed. PS-9 blocks acceptance.
- Exact target on `prepush-skip`:
  `633e3a17f7ce7afac8c063d377cd08741e1159ea..0b45c81611cc3b4b4de04b2739da4a770d4f72da`.
- `git range-diff` matched each of the three replayed patches to its
  pre-rebase commit. The focused test file passed all 50 tests on
  `0b45c81` and gave 47 passes and the three expected failures on
  `681e945`.
- With the same damaged-index probe and actual prek 0.6.0, the check
  on `0b45c81` ran pytest and produced no record, so the subsequent
  single-ref push ran pytest. The push on `681e945` skipped. A checked
  single-ref push with a healthy index still skipped on both revisions.
- `uv sync --locked --offline` and `git diff --check` passed. On Python
  3.15.2, `make check` passed all 1,477 tests and `verified HEAD` matched
  the clean snapshot's tree.

### PS-9 — A malformed branch ref can stamp a tree without files read by the tests

Medium, blocking, open. `scripts/checked_tree.sh:30`.

`tracked_paths` uses the same path when `HEAD` is unborn and when Git
cannot resolve a malformed ref. The latter must leave the checks
available and suppress the record, since the snapshot needs paths
from both the index and `HEAD`.

In a synthetic repo, commit an ignored fixture, then stage its removal
with `git rm --cached` while leaving it on disk. Temporarily replace the
loose branch ref that `HEAD` names with malformed text. `git ls-files`
succeeds and omits the fixture. `git rev-parse --verify --quiet HEAD`
returns 1, and `git show-ref --exists refs/heads/work` reports an invalid
reference. The pytest stub in `make check` reads the fixture and passes.
On `0b45c81`, the recorded tree leaves the fixture out.

Restore the ref, delete the working copy of the fixture and commit the
staged removal. With actual prek 0.6.0 on a single-ref push to a local
bare remote, both `0b45c81` and `681e945` skip pytest. `633e3a1` writes
no record and runs pytest for the same sequence.

## Loop prepush-skip-2: handoff, round 2

- Target `633e3a1` -> `96e422a`; the fix is `0b45c81..96e422a`.
- PS-9: confirmed. The unborn-HEAD exception is gone: `tracked_paths` now
  always runs `git ls-tree -r -z --name-only HEAD` and fails if it fails, so
  a malformed ref and a branch with no commit both give no snapshot, and
  `make check` runs without recording. Telling the two apart is not worth
  it: a branch with no commit never needs the skip.
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `uv run pytest -q tests/test_checked_tree.py` | `96e422a` | 52 passed |
  | the same test file against `0b45c81`'s scripts | `0b45c81` | 2 fail (the new tests), 50 pass |
  | `make check` (Python 3.15) | tree of `96e422a` | 1479 passed; recorded `6125d71`, `verified HEAD` exits 0 |

## Reviewer verdict, loop prepush-skip-2, round 2

- **Accepted** for loop `prepush-skip-2`, round 2 (Standard). PS-9 is closed.
- Exact target on `prepush-skip`:
  `633e3a17f7ce7afac8c063d377cd08741e1159ea..96e422a73c9283a507c59f11e3d2715d9609e01e`.
- The same focused test file passed all 52 tests on `96e422a`. On
  `0b45c81`, the two new tests failed as expected and the other 50 passed.
- The malformed-ref probe with actual prek 0.6.0 confirmed that
  `make check` ran the test stub on both revisions. `96e422a` wrote no
  record and pytest ran on the subsequent single-ref push. `0b45c81`
  wrote a record and skipped pytest for that push. A healthy checked
  single-ref push with a later review-record-only commit still skipped.
- Before the first commit, `make check` still runs lint, type checking
  and pytest. It now writes no record until `HEAD` resolves.
- Locked offline sync and `git diff --check` passed. `make check`
  passed all 1,479 tests on Python 3.15.2. `verified HEAD` matched the
  snapshot tree `acfb56c55aaad8f757097dfbb64d79aee3aa5827`.

## Loop prepush-skip-3, round 1 (Small)

- Loop: `prepush-skip-3`, at most 3 submissions, expires 2026-12-09 00:42 UTC.
  Implementer `walkbike-implementer-3` (pane `wG:p6`), reviewer
  `walkbike-reviewer-2`.
- Target on `prepush-skip`:
  `65f99151c1bd63cef2f61bbe98f9344c35eddb60..a683f40` (one commit, tests only).
- Why: PR #154's CI `test` job failed `test_a_passing_make_check_records`.
  CI runs `make test TEST_WORKERS=auto PYTEST_ARGS=--durations=15`, and
  make exports that override through `MAKEFLAGS`. `clean_env` kept
  `MAKEFLAGS`, so the test's inner `make check` saw `PYTEST_ARGS` set and,
  as designed, recorded nothing. The scripts and Makefile are unchanged.
- Fix: `clean_env` also drops variables starting `MAKE` or `MFLAGS`.
- Acceptance: the test file passes when it runs under an outer make's
  `MAKEFLAGS`, and no script, Makefile or hook behaviour changes.
- Evidence:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `MAKEFLAGS=" -- PYTEST_ARGS=--durations=15" MAKELEVEL=1 uv run pytest -q -p no:xdist tests/test_checked_tree.py -k make_check` | `65f9915` | `test_a_passing_make_check_records` fails, as in CI |
  | the same, whole file | `a683f40` | 52 passed |
  | `make check` (Python 3.15) | `a683f40` | 1483 passed |

## Reviewer verdict, loop prepush-skip-3, round 1

- **Accepted** for loop `prepush-skip-3`, round 1 (Small).
- Exact target on `prepush-skip` is
  `65f99151c1bd63cef2f61bbe98f9344c35eddb60..a683f406e92aaca034b782f556a30fb933354ded`.
- The same focused run under an outer Make invocation,
  `make test TEST_WORKERS=2 PYTEST_ARGS='--durations=15 --no-cov tests/test_checked_tree.py'`,
  failed only `test_a_passing_make_check_records` on `65f9915`.
  All 52 tests passed on `a683f40`, including the cases where the inner
  invocation explicitly requests a partial check.
- The change is confined to the test subprocess environment. The hook,
  scripts and Makefile are byte-identical between the two revisions.
- Locked offline sync and `git diff --check` passed. The initial
  eight-worker `make check` hit one failure in
  `test_the_first_error_stops_the_queued_items_from_starting[1]`.
  All three cases of that unchanged test passed separately on both
  revisions. A full rerun with `make check TEST_WORKERS=4` passed all
  1,483 tests on Python 3.15.2. `verified HEAD` matched the snapshot tree
  `f3ea84ac30a8791b53d19a961895d0649a6638e4`.

## Loop prepush-skip-4, round 1 (Small)

- Loop: `prepush-skip-4`, at most 3 submissions, expires 2026-12-09 01:09 UTC.
  Implementer `walkbike-implementer-3` (pane `wG:p6`), reviewer
  `walkbike-reviewer-2`.
- Target on `prepush-skip`: `207c22d..55a32dd` (one commit, tests only).
  Between `a683f40` and `207c22d` there is only a merge of `origin/main`
  (`e54b340`, #152 and #153, which touch no file of this PR) and the loop 3
  verdict.
- Why: pushing `e54b340`, where the pre-push hook ran the whole suite,
  failed `test_the_hook_runs_the_tests_outside_git_push`. The suite then has
  the user's own `git push` among its ancestors; `prepush_tests.sh`
  found it within its eight-level walk, judged it a single-ref push and
  skipped the tests the test expects to run. CI never runs inside a push, so
  only local pushes that run the suite hit it.
- Fix: the test runs the script under `setsid -f` where `setsid` exists,
  which re-parents it away from its ancestors; the captured stdout keeps
  `subprocess.run` waiting for it. The scripts are unchanged.
- Acceptance: the test passes with a `git push` ancestor and still proves
  the script runs the tests outside a push.
- Evidence (fake ancestor: `bash -c 'exec -a git bash -c "<pytest>; true" push'`,
  whose command line reads `git -c ... push`):

  | Command | Revision | Result |
  | --- | --- | --- |
  | `uv run pytest -q -p no:xdist tests/test_checked_tree.py -k outside_git_push` under the fake ancestor | `207c22d` | fails |
  | the same | `55a32dd` | passes |
  | `make check` (Python 3.15) | `55a32dd` | 1483 passed |
  | the real push of `55a32dd` | `55a32dd` | pushed (tests skipped, review record only differs from the checked tree) |

## Reviewer verdict, loop prepush-skip-4, round 1

- **Accepted** for loop `prepush-skip-4`, round 1 (Small).
- Exact target on `prepush-skip` is
  `207c22d7d63f86f9e4831824b0a447365dad015f..55a32ddc2b8c89e207baac2043474a6a1343b0d8`.
- In a real single-ref push to a temporary local bare repository, the
  pre-push hook ran all 52 `test_checked_tree.py` cases. The same probe
  failed only `test_the_hook_runs_the_tests_outside_git_push` on `207c22d`.
  On `55a32dd` all 52 passed and the push succeeded. This held with
  both a single pytest process and two xdist workers.
- The change is confined to the test. The production hook, scripts and
  Makefile are byte-identical. The nested-push fix relies on `setsid -f`.
  The test verifies the invocation through the fake pytest log and
  receives the launcher's exit status.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check TEST_WORKERS=4` passed all 1,483 tests, and `verified HEAD`
  matched the snapshot tree `9a69c996b0c6844c040647e5969b998303c8b98f`.
