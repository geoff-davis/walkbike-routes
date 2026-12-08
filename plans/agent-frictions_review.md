# Review: agent-frictions

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `e8bf029` -> `3f55fb1`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `agent-frictions-1`, round 1 of at most 3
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
