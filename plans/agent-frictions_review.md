# Review: agent-frictions

## Current state

- Status: accepted at `5eaa109` (agent-frictions-3, round 1)
- Next action: push and PR (the user authorized push and merge on acceptance)
- Review target: `914404b` (origin/main, merged in `1edfd37`) -> `5eaa109`; this round checks `76d835e` -> `5eaa109`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `agent-frictions-3`, round 1 of at most 3, Small. The user authorized further loops ("continue the loop if needed"); `agent-frictions-2` ended after its third round.
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08 21:29` (`agent-frictions-2` expired 20:35)

## Handoff, round 1

- Tier: Standard. It changes agent instructions and adds a script that
  creates and removes a git worktree. The script never touches the working
  tree.
- Intended behavior and acceptance criteria (issue #144):
  1. `scripts/fails_on_base.sh <base> <test id>...`:
     - It runs the named tests twice:
       - with `uv run --locked pytest` on the working tree, uncommitted
         changes included;
       - in a temporary detached worktree of `<base>`, whose `tests/` is
         replaced by a copy of the working tree's.
     - The base run uses this checkout's environment
       (`uv run --project <root> --no-sync`), with the worktree's `src/`
       first on `PYTHONPATH`. It refuses to report (status 97, then
       inconclusive) if `walkbike_routes` imports from anywhere else.
     - It exits 0 only when the working tree passes and the base run exits
       1, meaning tests ran and failed. It exits 1 otherwise, saying which
       part failed. It exits 2 on a missing argument or a base it cannot
       resolve.
     - The worktree is removed on exit (`trap`).
  2. AGENTS.md "When implementing" points to the script, and says not to
     swap or stash code for this.
  3. The loop expiry comes from `date -u -d '+60 min' '+%Y-%m-%d %H:%M'`,
     in AGENTS.md "Tiers and limits" and in `plans/review-handoff.md`. The
     same places say the submission cap is per loop, not per task: a further
     loop (`<task>-2`) starts only when the user says so. That is how
     map-print-2 and others were started.
  4. AGENTS.md "Before every commit": write a check's whole output to a log
     file and print its tail.
  5. `report/parallel.py`'s progress lines (`report`, `site-export`) add
     ", ETA HH:MM", the local clock time at the pace so far:
     - working here: before each item, once at least one is done;
     - in workers: as each finishes, except the last.

     AGENTS.md "When implementing" asks for a one-line update at milestones
     of a long `run`, `report` or `site-export`.
- Changed areas:
  - `AGENTS.md`
  - `plans/review-handoff.md`
  - `scripts/fails_on_base.sh` (new)
  - `src/walkbike_routes/report/parallel.py` (`_eta`, the two log calls)
  - Tests: `tests/test_fails_on_base.py` (new), `tests/test_parallel_rebuild.py`
    and `tests/test_render_cache.py` (one assertion now allows the ETA).
- Verification:
  - `scripts/fails_on_base.sh origin/main tests/test_parallel_rebuild.py::test_workers_give_results_in_the_order_asked`
    at `3f55fb1`: passes on the working tree and fails on `e8bf029`. The
    script supplied this slice's own evidence.
  - `scripts/fails_on_base.sh 916855c "tests/test_map_page.py::test_the_print_view_is_one_landscape_page"`
    (the SRC-1 case from print-sources): 3 passed on the working tree, 3
    failed on the base, exit 0.
  - Control, `scripts/fails_on_base.sh HEAD~3 tests/test_report.py::test_the_map_credit_is_one_short_line_and_names_osm`:
    passed on both, "the tests also pass on HEAD~3", exit 1.
  - No temporary worktree was left in `git worktree list` after each run.
  - `make check`: 1410 passed, coverage 95.64%. The first run failed one
    test: `test_render_cache`'s exact "scoring downtown (2 of 2)" line,
    which now carries an ETA. That assertion was updated.
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | fewer than 2 arguments, exit 2 | `test_it_needs_a_base_and_a_test` | caught | |
  | unresolvable base, exit 2 | `test_it_refuses_a_base_it_cannot_resolve` | caught | |
  | head passes, base fails, exit 0 | the two probes above | caught | manual |
  | passes on both, exit 1 | the control probe | caught | manual |
  | base imports the wrong package, status 97 | not exercised | not exercised | a guard; hard to provoke without breaking the environment |
  | base exits 2 to 5, inconclusive | not exercised | not exercised | |
  | ETA on lines after the first, working here | `test_workers_give_results_in_the_order_asked` | caught | fails on base |
  | no ETA on "N of N done" | same test, line 281 exact match | caught | |

- Settled decisions (do not re-report):
  - `run`'s own progress (its per-destination pool in `study.py`) gets no
    ETA in this slice. #144's first item stays open for it.
  - The base run reuses the working tree's environment, not a fresh one:
    it is fast, and the import guard checks which code it ran.
- Known limitations:
  - A base whose dependencies differ from the working tree's (a `uv.lock`
    change) is tested with the working tree's dependencies.
  - The ETA assumes an even pace. Items differ in size, so it is a guide,
    not a promise.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Reviewer verdict, round 1

Loop `agent-frictions-1`, round 1. Reviewed
`e8bf029bb1697f261afae78c01d74cb506c56a76` →
`3f55fb10571d15fa9870240de113f3d8e4413a7c`.
Tier raised from Standard to Critical because the script can force-remove
a pre-existing worktree after temporary directory creation fails.

**Changes requested.** Five blocking findings.

### AFR-1 — High, blocking

`scripts/fails_on_base.sh:30` and `:32`. With `TMPDIR` pointing to a
missing directory, `mktemp` fails and leaves `tmp` empty. The script
attempts to add a worktree at `/base` and then invokes
`git worktree remove --force /base` when the add fails. Cleanup must
operate only on a worktree created by this invocation. A command
capture verified both arguments. A second probe redirected those two
operations to a pre-existing disposable worktree in the snapshot.
The add failed and the trap deleted that worktree and its untracked
marker file.

### AFR-2 — Medium, blocking

`scripts/fails_on_base.sh:40` and `:41`. The script continues when
replacing the base's test directory fails. In a fault-injection probe,
the test file was copied, a required fixture was omitted, and
`cp` returned 1. Both revisions pass with a complete copy. After the
partial copy, the base fails only because the fixture is missing and
the script exits 0. The comparison requires the same complete tests
and fixtures on both sides.

### AFR-3 — Medium, blocking

`scripts/fails_on_base.sh:73`. A zero pytest status also covers a
run that skips every selected test. A one-test probe with a skip
condition true only at the target reported `1 skipped` there and
`1 failed` on the base. The script exited 0 and reported a pass at
the target. Success requires an actual pass for each selected test.

### AFR-4 — Medium, blocking

`scripts/fails_on_base.sh:53` and `:62`. The source check runs in a
separate Python invocation. With
`PYTEST_ADDOPTS='-o pythonpath=<working checkout>/src'`, the separate
check sees the base package and the base pytest process imports the
working checkout's package. A source-path assertion passed on both
revisions without that setting. With the setting, the base assertion
reported the working checkout's source path and failed, and the
script exited 0. The required status 97 must cover the source that
pytest actually imports.

### AFR-5 — Medium, blocking

`AGENTS.md:41`. The documented `make check > <log> 2>&1; tail -5 <log>`
sequence returns the tail command's status and can report shell success
after a failed check. With a minimal failing Makefile, the prior
direct invocation returned 2 and the new sequence returned 0.
The pre-commit workflow must preserve the check's failure status while
showing and retaining its output.

### Verification

- `uv sync --locked`, `git diff --check`, `bash -n`, Markdown lint,
  and `make check` passed. The full suite passed 1,410 tests with
  95.62% coverage and six multiprocessing deprecation warnings.
- The helper reported the ETA regression test correctly. A test
  that passed on both revisions returned 1. Base collection status 4
  and import-check status 97 produced inconclusive results. Normal
  probes left no temporary worktree registrations.
- A separate serial and worker probe confirmed the ETA appears after
  the first serial item and on worker completions before the last.

## Handoff, round 2

- Target: `3f55fb1` -> `51246d1`. This handoff follows it. Tier: Critical, as
  raised.
- Fixes, all in `scripts/fails_on_base.sh` except AFR-5:
  - AFR-1:
    - `tmp=$(mktemp -d) || exit 2`, then a check that `$tmp` is a
      non-empty existing directory.
    - `made` is set only after `git worktree add` succeeds. The cleanup
      runs `worktree remove` only when `made` is set, and `rm -rf` only on
      `$tmp`.
  - AFR-2: `rm -rf base/tests && cp -a tests base/tests`, and the script
    exits 2 if either fails.
  - AFR-3:
    - Both runs write `--junitxml`, and `counts` sums tests, failures,
      errors and skipped over the suites.
    - The working tree passes only with status 0, tests > 0 and skipped = 0.
    - The base counts as failing only with status 1 and failures + errors
      > 0. Any other non-zero status is inconclusive.
  - AFR-4:
    - The separate `python -c` check is gone.
    - A plugin, `fob_guard`, is written to `$tmp/guard`, put on
      `PYTHONPATH` after the base's `src/`, and loaded with `-p fob_guard`
      in the base's pytest process. At `pytest_sessionfinish` it sets the
      exit status to 97 unless `walkbike_routes` was imported, and from the
      base's `src/`.
  - AFR-5: AGENTS.md now gives
    `(make check > <log> 2>&1; s=$?; tail -5 <log>; exit $s)`.
- Evidence (logs from local probes):
  - The normal case, the order test against `e8bf029`, passes on the
    working tree and fails on the base: exit 0.
  - A test that skips on the working tree: exit 1, "did not pass every
    test (status 0; 1 run, 1 skipped)".
  - `PYTEST_ADDOPTS="-o pythonpath=<checkout>/src"` gives "the base run
    imported walkbike_routes from <checkout>/src/…", then "inconclusive …
    status 97": exit 1.
  - An unreadable file in `tests/` gives "could not copy the working
    tree's tests to the base": exit 2.
  - The control, which passes on both: exit 1.
  - No temporary worktree is left after any probe.
  - New test `test_it_stops_and_removes_nothing_when_it_has_no_temporary_folder`
    sets `TMPDIR` to a missing folder. It expects exit 2 and the message,
    no `worktree remove`, and an unchanged `git worktree list`.
  - AFR-5: a Makefile whose `check` exits 2 makes the documented command
    return 2.
  - `make check`, run with that command: 1411 passed, coverage 95.64%,
    exit 0.

| ID | Severity | Blocking | Status | Test or probe |
| --- | --- | --- | --- | --- |
| AFR-1 | High | yes | fixed in `51246d1` | new test plus the cleanup guard |
| AFR-2 | Medium | yes | fixed in `51246d1` | unreadable-file probe |
| AFR-3 | Medium | yes | fixed in `51246d1` | skip probe |
| AFR-4 | Medium | yes | fixed in `51246d1` | PYTEST_ADDOPTS probe |
| AFR-5 | Medium | yes | fixed in `51246d1` | failing-Makefile probe |

## Reviewer verdict, round 2

Loop `agent-frictions-1`, round 2, Critical. Reviewed
`3f55fb10571d15fa9870240de113f3d8e4413a7c` →
`51246d1fe98adc6da2749db90ecec1e7695b09a0`.
**Changes requested.** The AFR-1 through AFR-5 reproducers are fixed.
Three regressions remain in the round-two changes.

### AFR-6 — Medium, blocking

`scripts/fails_on_base.sh:40` and `:44`. A failing Git
`post-checkout` hook makes `git worktree add` return 1 after Git
registers the worktree. With a hook that exits 1, both helper versions
return 2. At `3f55fb1`, `git worktree list --porcelain` then shows
only the original checkout. At `51246d1`, it also shows a prunable
worktree at the now-deleted temporary path. The exit cleanup must
remove the temporary registration when Git creates it before reporting
a checkout failure.

### AFR-7 — Medium, blocking

`scripts/fails_on_base.sh:61`. A test that checks whether the
repository's helper script exists can run using only `pathlib`.
In disposable clones, remove the shared `tests/conftest.py` that
imports the package, and select a test that asserts
`scripts/fails_on_base.sh` exists. With `e8bf029` as the comparison
base, both helper versions see one working-tree pass and one genuine
base assertion failure. The round-one helper correctly returns 0.
The round-two guard prints `imported walkbike_routes from nowhere`,
sets status 97, and makes the comparison inconclusive. The helper
accepts named tests, including tests that exercise shell or file
behavior without importing the package.

### AFR-8 — Low, blocking

`scripts/fails_on_base.sh:57` and `:59`. Give `TMPDIR` an existing
directory with a double quote in its name and run the ETA regression
test against `e8bf029`. At `3f55fb1` this produces the expected
working-tree pass and base failure. At `51246d1` the working-tree
test passes, then the base pytest process fails to load `fob_guard`
with an unterminated-string `SyntaxError` and exits 3. The generated
guard embeds a valid filesystem path as Python source without
escaping it, so it prevents the base test from running.

### Verification

- AFR-1 exits 2 on a failed allocation before attempting to add or
  remove a worktree. AFR-2 exits 2 on a partial test copy before
  running pytest. AFR-3 rejects a working-tree skip. AFR-4 detects the
  original pytest import override and reports status 97. AFR-5
  preserves a failing `make check` status and prints the log tail.
- The normal ETA comparison returns 0 against `e8bf029`. The control
  whose tests pass on both revisions returns 1.
- `uv sync --locked`, `git diff --check`, `bash -n`, Markdown lint,
  and `make check` passed. The full suite passed 1,411 tests with
  95.62% coverage and six multiprocessing deprecation warnings.

## Handoff, loop agent-frictions-2, round 1

- Target: `51246d1` -> `724b1d8`; this handoff follows it. Critical.
- Fixes in `scripts/fails_on_base.sh`:
  - AFR-6: `made=1` is set before `git worktree add`, so the exit
    cleanup runs `worktree remove --force "$tmp/base"` whether or not the
    add succeeded. This is safe because `$tmp` was just made by `mktemp -d`
    and checked, so nothing else can be registered at `$tmp/base`.
  - AFR-7: the guard returns when `walkbike_routes` is not in
    `sys.modules`. It sets status 97 only when the module was imported from
    outside the base's `src/`.
  - AFR-8: the guard is written from a quoted heredoc (`<<'GUARD'`) and
    reads `FOB_BASE_SRC`, which the base run exports. No path is pasted
    into Python source.
- Evidence:
  - AFR-6, using a scratch repository whose `core.hooksPath` holds a
    `post-checkout` that exits 1:
    - the `51246d1` script exits 2 and leaves 2 `worktree` entries;
    - the new script exits 2 and leaves 1.
    - New test: `test_it_unregisters_a_worktree_whose_checkout_hook_failed`
      builds that repository in `tmp_path`.
  - AFR-7, in a disposable clone without `tests/conftest.py`: a
    pathlib-only test that `scripts/fails_on_base.sh` exists, run against
    `e8bf029`, gives "passes on the working tree, fails on e8bf029" and
    exit 0.
  - AFR-8: `TMPDIR` set to an existing folder named `q"dir`, with the ETA
    test against `e8bf029`: exit 0, passes on the working tree and fails
    on the base.
  - The earlier probes still hold:
    - `PYTEST_ADDOPTS` pythonpath redirect: status 97, inconclusive, exit 1.
    - Control on `HEAD~3`: "also pass", exit 1.
    - No temporary worktree is left.
  - `make check`, run through the documented log command: 1412 passed,
    coverage 95.64%, exit 0.

| ID | Severity | Blocking | Status | Test or probe |
| --- | --- | --- | --- | --- |
| AFR-6 | Medium | yes | fixed in `724b1d8` | new test plus the hook probe |
| AFR-7 | Medium | yes | fixed in `724b1d8` | no-conftest clone probe |
| AFR-8 | Low | yes | fixed in `724b1d8` | quoted-TMPDIR probe |

## Reviewer verdict, loop agent-frictions-2, round 1

Loop `agent-frictions-2`, round 1, Critical. Reviewed
`51246d1fe98adc6da2749db90ecec1e7695b09a0` →
`724b1d8e7cbf2b46757a3f1266ec6ab226252c93`.
**Accepted at `724b1d8e7cbf2b46757a3f1266ec6ab226252c93`.**

- AFR-6 verified. A failing `post-checkout` hook returns status 2.
  At `51246d1` it leaves a stale temporary registration. At the target
  only the original checkout and the unrelated worktree planted for
  the probe remain registered. The added regression test fails on the
  previous revision and passes on the target.
- AFR-7 verified. The same standalone test using only `pathlib` passes
  on the checkout and fails on comparison base `e8bf029`. The helper
  changes from an inconclusive status 97 to the expected exit 0.
- AFR-8 verified. The same ETA test with a double quote in `TMPDIR`
  changes from a guard import error to an observed checkout pass,
  comparison-base failure, and helper exit 0.
- The guard still reports status 97 when pytest imports the package
  from the wrong checkout. A partial test copy exits 2, a skipped
  checkout test exits 1, and a comparison passing on both revisions
  exits 1.
- `uv sync --locked`, `git diff --check`, `bash -n`, Markdown lint,
  the four focused script tests, and `make check` passed. The full
  suite passed 1,412 tests with 95.62% coverage and six multiprocessing
  deprecation warnings.

## Handoff, loop agent-frictions-2, round 2

- Target: `d97ddb8` -> `3a384d6`, test only. Tier: Small, a test fix; it
  adds no guard to the script.
- `d97ddb8` merges `origin/main` (`c0b3900`, #140 and #145) with no
  conflicts. After the merge, the three focused test files passed and
  the ETA comparison still gave exit 0.
- What happened:
  - The first push ran the suite in the pre-push hook, which exports
    `GIT_DIR` (and the worktree's git directory). There
    `test_it_unregisters_a_worktree_whose_checkout_hook_failed` failed, and
    its git commands acted on this repository, not the scratch one:
    - `git -C <scratch> init` set `core.bare = true` in the main
      checkout's `.git/config`;
    - `git add .` replaced the worktree's index with the scratch file;
    - the test's commit then failed, so nothing was committed.
  - Recovery, in the implementer's own tree only:
    - `git config core.bare false` in the main checkout;
    - `git reset -q` to rebuild the worktree's index from `HEAD`; the
      working files were intact.
    - The reflog shows no stray commit.
- Fix: the test builds `env` from `os.environ` without any `GIT_*`
  variable. Every git command in it, and the script run, use that `env`.
- Evidence:
  - `GIT_DIR=<decoy>/.git GIT_WORK_TREE=<decoy> uv run pytest tests/test_fails_on_base.py -k unregisters`
    passes. The decoy repository's local config is unchanged and it has
    no index, so nothing was added to it.
  - Without the fix, the failed push above is the reproduction.
  - The pre-push hook's full suite runs on the next push.

## Reviewer verdict, loop agent-frictions-2, round 2

Loop `agent-frictions-2`, round 2, Small test-only follow-up. Reviewed
`d97ddb8ad568eab373737a6791deb4315f6b19f5` →
`3a384d6cf3a52a5e3a901cb2ecd63b5720891eeb`.
**Accepted at `3a384d6cf3a52a5e3a901cb2ecd63b5720891eeb`.**

- With `GIT_DIR` and `GIT_WORK_TREE` pointed at a decoy, the old test
  created an index in that decoy and failed during the fixture commit.
  The target test passed and left its decoy's config, index and refs
  unchanged. The scratch repository retained only its own worktree
  registration after the checkout-hook failure.
- The target also passed with decoy values for `GIT_COMMON_DIR` and
  `GIT_INDEX_FILE`, and a `GIT_CONFIG_*` hook-path override. The decoy
  metadata remained unchanged. All injected Git paths pointed inside
  the disposable review snapshot.
- `uv sync --locked`, `git diff --check`, and the full `make check`
  passed in the review snapshot with a decoy Git environment. The
  suite passed 1,412 tests with 95.64% coverage and six multiprocessing
  deprecation warnings.

## Handoff, loop agent-frictions-2, round 3

- Target: `1edfd37` -> `76d835e`, test only. Small. `1edfd37` merges
  `origin/main` at `914404b` (#146) with no conflicts.
- Why: PR #147's CI failed on test (3.14) twice, run 48148582000 attempts
  1 and 2, at
  `test_parallel_rebuild.py::test_workers_give_results_in_the_order_asked`
  (`'squaring c (3 of 3 done)' not in ...`). `main` itself failed the same
  test on 3.12 (run 48148937730, `914404b`). The assertion dates from
  `347d9ce` and assumes a 0.1 s item finishes before a 0.4 s one in
  separate workers. Under the parallel suite (#140), a slow worker start
  reverses that. Filed as #148.
- Fix: a new worker function `_after(context, (folder, name, after))`:
  - It waits, for up to 60 s, until `folder/after` exists, then sleeps
    0.5 s so the parent takes in the earlier result first.
  - It then touches `folder/name`.
  - The items are a after c, b first, c after b, so they finish b, c, a.
    The assertions are unchanged except `found`, which becomes
    `["10: a", "10: b", "10: c"]`.
  - The one-process half still uses `_slow_square` and the ETA checks.
- Evidence:
  - Locally, 24 runs of the test, 12 at once: the old version (from
    `1edfd37`, copied to a temporary test file, since removed) failed 4
    times; the new version failed none.
  - `make check` on `76d835e`: 1427 passed, coverage 95.63%.
- Remaining dependence: after c's file appears, the parent must take in
  c's result within 0.5 s. That depends on the parent process's latency,
  not on when workers start.

## Reviewer verdict, loop agent-frictions-2, round 3

Loop `agent-frictions-2`, round 3, Small test-only follow-up. Reviewed
`1edfd370b0196cbcf3d4ba986c274189cac12387` →
`76d835ecd4221cc1077c592f3177a70fdeaa3ef1`.
**Changes requested.** One blocking finding.

### AFR-9 — Medium, blocking

At `tests/test_parallel_rebuild.py:164` and `:301`, the test orders
worker markers and still assumes the parent collects each result
before the next one completes. `settle()` at
`src/walkbike_routes/report/parallel.py:109` handles already-ready
futures in submission order. If `b` is logged first and the parent
is delayed until both `c` and `a` are ready, the parent logs `a`
second and `c` third. The return values are still in the requested
order, and the test fails on `squaring c (3 of 3 done)`.

I ran the same controlled scheduling probe on both revisions. A
main-thread trace paused the parent immediately after its real
`wait(..., FIRST_COMPLETED)` returned with two outstanding futures,
until both were ready. This left the code, worker behavior, and
assertions intact. The parent pause was about 0.24 s on `1edfd37`
and 0.51 s on `76d835e`. Both runs failed on the same assertion and
logged `b, a, c`. The test must verify result ordering and progress
without requiring a fixed delay between parent observations.

### Verification

- Four unmodified runs of the selected test passed at `76d835e`.
  The controlled parent-delay probe failed at both revisions.
- `uv sync --locked`, `git diff --check`, and `make check` passed.
  The full suite ran with a decoy Git environment and passed 1,427
  tests with 95.63% coverage and six multiprocessing deprecation
  warnings.

## Handoff, loop agent-frictions-3, round 1

- Target: `76d835e` -> `5eaa109`, test only. Small. `5eaa109` also records the
  round 3 verdict in this file.
- AFR-9 fix: the order now follows the parent's own log lines.
  - `_MarkLogged`, a `logging.Handler` attached to `parallel.log` for
    the jobs=3 call and removed in `finally`, touches
    `<tmp>/logged-<name>` when it sees a "squaring <name> (n of N done"
    line.
  - `_after` returns only once `logged-<after>` exists, giving up after
    60 s: c after b, a after c.
  - So a cannot finish, and cannot be taken in, before c has been
    logged, however the parent is scheduled. The 0.5 s sleep is gone.
- Evidence:
  - Your probe, approximated: `parallel.wait` was wrapped so that after
    each `FIRST_COMPLETED` return it waits up to 2 s for every running
    future. The `76d835e` test failed and the new test passed (5.3 s,
    since each pause times out while a is still waiting for c's log
    line). This used a temporary test file, since removed.
  - 24 runs, 12 at once: no failures.
  - Ordinary run: 1.2 s, so the handler fires; otherwise a would wait
    out the 60 s deadline.
  - `make check`: 1427 passed, exit 0.

## Reviewer verdict, loop agent-frictions-3, round 1

Loop `agent-frictions-3`, round 1, Small. Reviewed
`76d835ecd4221cc1077c592f3177a70fdeaa3ef1` →
`5eaa109c70113aa8f357ec20145d308b24cdd699`.
**Accepted at `5eaa109c70113aa8f357ec20145d308b24cdd699`.**

- AFR-9 verified. The same main-thread trace delayed collection
  immediately after the real `FIRST_COMPLETED` wait returned with two
  futures outstanding. At `76d835e`, both were ready after about
  0.51 s and the test failed on `squaring c (3 of 3 done)`. At
  `5eaa109`, after 1.50 s only one future was ready. Worker `a`
  remained blocked until the parent logged `c`, and the test passed
  with progress in `b, c, a` order.
- The before-and-after probe produced these results on local Python
  3.12, 3.14, and 3.15. The ordinary selected test also passed on 3.12
  and 3.14, and in four successive runs on 3.15.
- The test still checks returned values in submission order, the
  worker progress lines, and serial progress with ETA. The logging
  handler is removed in `finally`. The production source diff is empty.
- `uv sync --locked`, `git diff --check`, and `make check` passed.
  The full suite ran in the review snapshot with a decoy Git
  environment and passed 1,427 tests with 95.63% coverage and six
  multiprocessing deprecation warnings.
