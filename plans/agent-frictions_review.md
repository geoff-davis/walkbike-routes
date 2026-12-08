# Review: agent-frictions

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer verifies the AFR fixes (round 2)
- Review target: `e8bf029` -> `51246d1` (round 2 checks `3f55fb1` -> `51246d1`)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `agent-frictions-1`, round 2 of at most 3 (tier now Critical, raised by the reviewer)
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08 19:50`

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
