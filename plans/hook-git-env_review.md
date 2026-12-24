# Review: hook-git-env

## Current state

- Status: accepted at `6fcb8703f1da2d1a58c65a720ed8d38e65d5e1e3`, round 1
- Next action: pull request; the merge waits for the user
- Review target: `ddd7ce676f825149392f4b5846611d88387c9170` -> `6fcb8703f1da2d1a58c65a720ed8d38e65d5e1e3`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `hook-git-env-1`, round 1 of at most 3
- Implementer: a remote Claude session with no Herdr pane. It polls this file; send no prompt when done.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-24 20:33

## Handoff, round 1

- Target: `ddd7ce676f825149392f4b5846611d88387c9170` -> `6fcb8703f1da2d1a58c65a720ed8d38e65d5e1e3`
- Tier: Small. One test file; no guard is removed or loosened.
- Intended behavior and acceptance criteria: the pre-push hook runs this suite with git's
  `GIT_DIR` set. From a linked worktree that names the real repository, and the first
  `git init` of `test_a_hooks_git_settings_never_reach_the_repository_they_name` ran before
  the test dropped it, so it set `core.bare` to true in the shared config. The test now drops
  the hook's variables first. What the test checks is unchanged.
- Verification, in throwaway clones with `GIT_DIR` naming a clone's linked worktree: the
  base's test fails and changes the clone's `core.bare` from false to true; the new one
  passes and leaves the config as it was. After the whole suite, run the same way, no file
  in the clone's git folder (objects aside) had changed.
- Pattern inventory: `test_checked_tree.py` and the repository `test_fails_on_base.py` builds
  already use an environment without git's variables; the latter's other calls only list
  worktrees. The rest of `test_merge_when_green.py` goes through `_isolate`.
- `make check` passed (1,907 tests).
- Please try `GIT_DIR` only in a clone, never against this repository.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Verdict, loop hook-git-env-1, round 1

- Target: `ddd7ce676f825149392f4b5846611d88387c9170` -> `6fcb8703f1da2d1a58c65a720ed8d38e65d5e1e3`
- Findings: none. The test clears inherited Git settings before its first `git init`,
  then reinstates its own `GIT_DIR` and `GIT_WORK_TREE` to exercise `_isolate`.
  The original assertions still check the temporary repository.
- In disposable linked worktrees with only `GIT_DIR` set, the base test failed and
  flipped the shared `core.bare` from false to true. The target passed and left the
  Git metadata unchanged. It also passed with inherited worktree, index, common
  directory and config settings. Both commits passed with a clean environment.
- `uv sync --locked` and `make check TEST_WORKERS=2` passed at the target
  (1,907 tests, 95.89% coverage). With `GIT_DIR` pointing to a separate disposable
  linked checkout, only its index refreshed. The staged entries matched HEAD.
  Running `git status --porcelain` alone from the same directory reproduced that
  refresh on both commits.
- Verdict: accepted
