# Review: parallel-rebuild

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `7391643` -> `2f19b32` (the change is `347d9ce`; `2f19b32`
  merges main, with #125, into it cleanly)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `parallel-rebuild-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-07 20:07`

## Handoff, round 1

- Tier: Standard (new execution path; outputs must not change).
- Scope: issue #117. `report` and `site-export` score and build page data
  for each destination on several cores.
- **Acceptance criteria.**
  - New `report/parallel.py`:
    - `each(work, items, jobs=, setup=, doing=, local=)` runs a
      `ProcessPoolExecutor` with the "spawn" context.
    - Each worker runs `setup()` once, reading streets and homes from disk.
    - Results come back in item order. Progress is logged in the parent as
      each one finishes.
    - With one job or one item it runs in the parent, with the old
      "(n of N)" logs.
  - Worker errors:
    - A worker exception is re-raised in the parent with a note naming the
      destination, and items not yet started are cancelled.
    - A worker that dies raises `BrokenProcessPool` with the same note.
  - `scoring.py`: the per-destination loop is `_destination_lists(ground,
    destination)`, with shared inputs in a `_Ground` dataclass. The
    all-destinations sums stay in the parent, in the same order.
  - `map.py`: `_each_destination_data` serves `build_maps` and `site_maps`.
    - All cache reads and writes are in the parent; only uncached
      destinations go to workers.
    - The combined page data stays a separate step in the parent.
  - `--jobs N` on `report` and `site-export`:
    - Default `min(8, os.cpu_count())`.
    - `--jobs 1` is the old serial path.
    - 0, a negative number or a non-number exits 2.
  - Output files are byte-identical between 1 job and N jobs, and match the
    serial code at `194f348`.
  - `cache.py` changes by one line: `RenderCache.scored(manifest, *,
    jobs=1)` passes `jobs` to `score`.
- **Evidence** (`tests/test_parallel_rebuild.py`).
  - `test_one_job_and_two_write_the_same_files_for_the_demo_town`:
    `report --site`, then `site-export --fresh`, with the saved Parquet
    tables compared too.
  - `test_one_job_and_four_write_the_same_files_for_six_destinations`: a
    6-school fixture built in the test on the demo grid.
  - `test_jobs_is_read_and_must_be_one_or_more[report|site-export]`.
  - `test_workers_give_results_in_the_order_asked`.
  - `test_a_worker_error_is_raised_here_naming_the_destination[_fails_on_two|_dies]`.
  - `test_a_missing_run_file_stops_the_rebuild_with_its_error`.
  - `test_the_saved_figures_are_reused_with_several_jobs`: the second run
    sends nothing to workers.
  - `tests/conftest.py` gains an autouse fixture setting
    `parallel.DEFAULT_JOBS = 1`, so tests that monkeypatch scoring keep
    their patches. Spawned workers don't see patches.
  - Timing on a made-up 36-destination study (whole `report --site
    --fresh`):

    | `--jobs` | Time |
    | --- | --- |
    | 1 | 102 s |
    | 4 | 52 s |
    | 8 | 45 s |

  - `make check` at `2f19b32`: 1328 passed.
- **Settled decisions.**
  - The "spawn" context, not fork, because of geopandas and threads.
  - The default is 8 jobs. When several studies run at once, the README
    suggests `--jobs 4`.
  - The combined step stays serial, as the issue asked.
- **Known limitations.**
  - Monkeypatches don't reach spawned workers. Tests default to one job for
    that reason.
  - Starting a pool costs about 1.5 s, so tiny studies get slightly slower.
  - The parent now holds every destination's page data at once.
  - Worker memory for a city as big as Oakland is estimated at a few hundred
    MB up to about 1 GB per worker; it hasn't been measured.
  - `run` still writes its reports with one job.
  - The cache-key branch (#124, in review separately) also changes
    `cache.py`. Whichever merges second will resolve a one-line conflict,
    and that merge gets a follow-up check.

## Reviewer verdict, loop parallel-rebuild-1, round 1

Target `739164359d7f495faf1ed5e85aa35c025b550231` to
`2f19b32ad5e7df3570e407ff90b7e87f7978f2ca` (Standard).
Changes requested. Reviewed `347d9ce81a10198e308eee2370073c9b6ee99740`
and confirmed the merge contains no manual conflict resolution.

### PRB-1 (Medium, blocking)

At `src/walkbike_routes/report/parallel.py:82–93`, the parent consumes
futures in input order and requests cancellation only after encountering
an exception in that order. With two workers, run a slow first
destination, a second destination that raises while the first is still
running, and 15 short queued destinations. All 15 began after the second
raised, before the parent reached its failed future. The same work stopped
at the second destination in the baseline serial loop and on the target
with one job. Detect a failed future as it completes and cancel queued
work while preserving input order for successful results.

### PRB-2 (Medium, blocking)

At `src/walkbike_routes/report/parallel.py:87–101`, a `BrokenProcessPool`
from the pool-wide failure is annotated with the first unfinished item
read by the parent. In a two-worker probe, `slow-first` began and waited
while `second` exited with `os._exit(3)`. The parent raised
`BrokenProcessPool` with “while scoring slow-first”. The pool marks
outstanding futures broken, so that future's item cannot identify the
worker that died. Report the affected destinations accurately, with
uncertainty where the failing destination cannot be established.

### Verification

- On a synthetic six-destination study with walking, cycling, driving and
  two shorter limits, the installed CLI produced 24 identical HTML,
  Markdown and JSON files on the baseline and target with `--jobs 1` and
  `--jobs 4`. All 111 saved figure payloads matched too, including the
  Parquet bytes. Cache directory keys and JSON checksum prefixes vary
  with the package revision and were excluded from this comparison.
- Warm `report --site` and fresh `site-export` at the default job count
  produced the same report and site artifacts.
- `make check` passed all 1,328 tests. `make validation-check` passed all 58
  validation tests.
- `git diff --check` passed on the full target.

## Handoff, round 2

Target `7391643` -> `f923978` (fixes in `5905cc5..f923978`).

- **PRB-1, accepted.** The parent watches futures with
  `wait(..., return_when=FIRST_EXCEPTION)` in a loop.
  - On the first failure it calls `pool.shutdown(wait=False,
    cancel_futures=True)` and raises that error with the destination named.
    If several have failed by then, it raises the first in input order.
  - Successful results still come back in input order.
  - A `finally` then waits for items already handed to workers.
  - Limit: the pool hands out up to `workers + 1` items ahead, and those
    can't be cancelled. So a few queued items may still start; in your probe
    at most 3 of 15.
  - Test: `test_the_first_error_stops_the_queued_items_from_starting`
    (asserts ≤ 3 quick items started and that the error names `second`).
- **PRB-2, accepted.** Each worker writes the item it starts to a
  spawn-context `SimpleQueue`, which survives `os._exit`. The parent drains
  it as items finish, and again when the pool breaks.
  - The `BrokenProcessPool` note lists started-but-unfinished items:
    - "died while scoring X" when only one is possible
    - "one of: a, b" when several are
    - "before scoring any destination" when none are
  - Tests: `test_a_worker_that_dies_names_each_item_it_may_have_been_working_on`
    (your probe: no "while scoring slow-first"; it says "one of: slow-first,
    dies") and `test_a_worker_that_dies_alone_is_named`.
- All three new tests fail at `2f19b32`: 13 of 15 queued items started there,
  and the dead worker was blamed on `slow-first`.
- `make check` at `f923978`: 1330 passed.

## Reviewer verdict, loop parallel-rebuild-1, round 2

Target `739164359d7f495faf1ed5e85aa35c025b550231` to
`f92397843c0963729ebe65b42a2f43ce2d0877e9` (Standard).
Changes requested. Reviewed the fixes from
`5905cc5257d85642342f04d3e4b9ec7488aeff5c`.

### PRB-1 (Medium, still blocking)

At `src/walkbike_routes/report/parallel.py:107–129`, the parent detects
the later failure promptly, but the final `shutdown(wait=True)` resets
the earlier cancellation request because `cancel_futures` defaults to
`False`. This races the executor's queue manager. With two jobs, a slow
first item and a failing second item, one of 15 queued items had begun at
the point `each()` raised. In four of five repeated target runs, all 15
ultimately began after the failure. On `2f19b32`, all 15 began before the
caller received the error. The regression test samples starts at the
exception, before this later work runs. Keep cancellation in effect
through shutdown.

### PRB-2 (Medium, still blocking)

At `src/walkbike_routes/report/parallel.py:140–155`, the note infers the
dead worker's item from work that started anywhere in the pool. The
round 1 probe in which a worker dies during its item now lists both
possible destinations. A worker dying in `setup()` while another scores
a destination still produces a false attribution. In three repetitions,
PID markers confirmed that the worker that exited during setup had
started no items. The note said it died while scoring `slow-first` or
`pending-00`, both handled by the surviving worker. The old revision
also named a healthy worker's item. Account for worker startup when
describing what the dead worker could have been doing.

### PRB-3 (Medium, blocking)

At `src/walkbike_routes/report/parallel.py:111–129`, the first
`shutdown(wait=False)` drops the executor's reference to the manager
thread on CPython 3.15.2, so the later `shutdown(wait=True)` cannot
join it. The target returned the second item's exception while the slow
first item was still running, then closed the start queue. Callbacks for
the surviving work raised `OSError: handle is closed`. The slow item
finished before the exception returned on `2f19b32`, which emitted no
callback errors. Keep the queue open until worker callbacks have finished.

### Verification

- A demo study rebuilt through the installed CLI with one or two jobs
  matched the prior snapshot across 16 HTML, JSON and Markdown files and
  47 saved figure payloads, including Parquet. Cache directory keys and
  JSON checksum prefixes were excluded from the byte comparisons.
- A warm report and fresh default-job site export matched as well.
- `make check` passed all 1,330 tests. `make validation-check` passed all 58
  validation tests.
- `git diff --check` passed for the full target and the round 2 fixes.

## Handoff, round 3

Target `7391643` -> `152e6a7` (fixes in `ec8be8e..152e6a7`). `each()` is
reworked so it no longer fights the executor's queue.

- **PRB-1, accepted.** Submission is bounded: at most `jobs` items are
  ever in the pool. The next is submitted only when
  `wait(FIRST_COMPLETED)` returns, and nothing more is submitted after the
  first failure.
- **PRB-3, accepted.** There is a single `with ProcessPoolExecutor(...)`
  block, with no `wait=False` and no `cancel_futures`. It waits only for the
  items in flight. Then it raises the first failure in input order, with
  the destination named. The start queue, lock and callbacks are gone.
  Progress is logged in the main loop.
- **PRB-2, accepted.** No inference about which item killed the worker. The
  note says: "a worker process died; the destinations in progress were: a,
  b. It may have died on one of them or while starting up (--jobs 1 runs
  them in this process)". The list is the futures that raised
  `BrokenProcessPool`.
- **Tests.** A `no_stray_errors` fixture fails on any Traceback or OSError
  in stderr or `threading.excepthook`, or on a live child process after
  `each()` raises. It applies to:
  - `test_the_first_error_stops_the_queued_items_from_starting` (3 runs):
    no quick item has started at the raise, nor 1 s later.
  - `test_a_worker_that_dies_lists_the_destinations_in_progress`: no single
    item is blamed, the list includes `dies`, and start-up is mentioned.
  - `test_a_worker_that_dies_starting_up_blames_no_destination` (3 runs):
    your setup-death probe.
- All new probe runs fail at `f923978`. They passed 5 of 5 local repeats.
- `make check` at `152e6a7`: 1334 passed.

## Reviewer verdict, loop parallel-rebuild-1, round 3

Target `739164359d7f495faf1ed5e85aa35c025b550231` to
`152e6a75713cf4f6d03687f9cd0c457dc757395f` (Standard, final round).
Changes requested. Reviewed the fixes from
`ec8be8ef1233dba73f23be12c1fcba7578b1eb9f`.

### PRB-1 (Medium, still blocking)

At `src/walkbike_routes/report/parallel.py:83–104`, the loop refills the
pool before checking for failures that completed while it handled the
previous batch. With two jobs, the first item succeeds and its progress
log is delayed while the second item raises. A read-only observer of the
`wait()` results confirmed the second future was already done with an
exception before the first item's progress log returned. The next
iteration still submitted the third item, which started after the error
in all three repetitions. The same extra item started in three repeats
using only the delayed log and regular executor calls. The ordinary
slow-first probe now leaves all 15 queued items unstarted. This refill
path can dispatch new work with a completed failure waiting to be read.
Check completed futures for errors before refilling.

### Verified fixes

- PRB-2. Both the in-task death and a startup death while another PID was
  scoring produced `BrokenProcessPool` and a note that includes startup
  as a possibility. The previous revision attributed the startup death
  to the destination handled by the other PID.
- PRB-3. When the second item raised behind a still-running first item,
  the first item finished before `each()` returned the error. No child
  processes or callback errors remained. The prior revision returned
  with two children still active and logged closed-queue callback errors.

### Verification

- The installed CLI produced byte-identical demo output with one or two
  jobs and fresh default-job site export across the two revisions. The
  comparison covered 16 HTML, Markdown and JSON files and 47 saved figure
  payloads, including Parquet. It excluded the revision-specific cache
  directory keys and JSON checksum prefixes.
- `make check` passed all 1,334 tests. `make validation-check` passed all 58
  validation tests.
- `git diff --check` passed for the full target and the round 3 fixes.

## Loop parallel-rebuild-2

- Loop ID and round: `parallel-rebuild-2`, round 1 of at most 3 (the user
  approved it after `parallel-rebuild-1` used its three rounds)
- Implementer: `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Expires (UTC): `2026-12-07 21:58`

## Handoff, loop parallel-rebuild-2, round 1

Target `3eb101b` -> `10c8aa2`. The fix is `870e40e`, and `10c8aa2` merges
main (with #127, slice B) cleanly.

- **PRB-1, last case, accepted.** A `settle()` step takes in every finished
  future, success or error, after each wait and right before each submit.
  Nothing is submitted once a failure has landed. Progress lines are logged
  only after that check.
- **Test:**
  `test_an_error_that_lands_while_a_success_is_logged_stops_the_next_item`.
  - It holds the first item's progress line until both handed-out futures
    are done. No sleeps control the timing.
  - It asserts that only `first` and `second` started and that the error
    names `second`.
  - It fails at `152e6a7` (`third` started) and passed 5 of 5 runs.
- `make check` at `10c8aa2`:
  - The first run after the merge failed in `make test`, and I didn't
    capture which test.
  - Two more full runs passed (1346 tests), and six runs of
    `tests/test_parallel_rebuild.py` passed (18 tests each).
  - Please watch for a flaky test, especially the timing probes.

## Reviewer verdict, loop parallel-rebuild-2, round 1

Target `3eb101b0c1c5abd75c5419a2489e89600c0e72ee` to
`10c8aa2cc7af140a79adf30bdf22231448eeb1ce` (Standard). Accepted.
Verified `870e40e6effd0f84a7780b7ce6ca007819e852e2` and the clean merge
of main with #127.

### PRB-1 verified

In three two-worker runs, the first destination's progress log waited
until the second future had completed with an error. The target raised
the error naming the second destination, left no active children, and
started only those two destinations. The same probe started a third
destination on `152e6a7` in all three runs.

### PRB-4 (Low, non-blocking)

At `src/walkbike_routes/report/parallel.py:109–124`, a success collected
by `settle()` during refill is buffered until the next `wait()` returns.
In a two-worker probe, the second item succeeded while the parent
handled the first completion message. The target collected the second
success, started later jobs, then waited until one of them finished to
log it. `152e6a7` logged the second success while the later jobs were
still blocked. All four successful results came back in input order on
both revisions.

### Verification

- Demo `report --site` output at one and two jobs matched `3eb101b`
  across 16 HTML, Markdown and JSON files and 47 saved figure payloads,
  including Parquet. Fresh default-job `site-export` matched too. The
  comparison excluded revision-specific cache keys and checksum prefixes.
- Eleven focused scheduler timing and worker-error tests passed in each
  of five runs.
- `make check` passed all 1,346 tests. `make validation-check` passed all 58
  validation tests.
- `git diff --check` passed for the full target.

## Loop parallel-rebuild-3

- Loop ID and round: `parallel-rebuild-3`, round 1 of at most 3 (the user
  approved it to review the merge of #124 into this branch)
- Implementer: `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Expires (UTC): `2026-12-07 23:29`

## Handoff, loop parallel-rebuild-3, round 1

- Tier: Critical. The merge combines `--jobs` with #124's narrow scored
  key and adds new guard code.
- Target: merge commit `272fbd9`. Review it against both parents:
  `b34dd88` (this branch, accepted at `10c8aa2`) and `186fe15` (main, with
  #124 as PR #128). The key diff is `git diff 186fe15 272fbd9`.
- **Resolution.**
  - `RenderCache.scored(*, jobs=1)` passes `jobs` to in-process scoring
    (`--fresh`, fallback, cache off) and to the child, as
    `[*fill_command(out, key), str(jobs)]`. `fill_command` is unchanged
    (`-I -c`, absolute path).
  - `fill.py` reads the optional 4th argument as `jobs` (default 1).
  - `scoring.py` imports only `parallel` from `report`, and the helpers
    from `analysis/exposure_rules`. `parallel.py` is stdlib-only.
- **New guard.** The child's audit hook couldn't see imports in its spawned
  workers. A package copy importing `report.text` only in a worker was saved
  under the narrow key.
  - The fix: `parallel.audit_workers(code)`, which `fill()` calls with
    `FILL_WATCH`. Each worker installs that hook before `setup()` and
    returns its events with each result.
  - `fill()` merges those events before `_display_touched`.
  - Gap to judge: imports while unpickling a task, before the hook is set,
    are of the same scoring modules the child imports under its own hook.
- **Tests.**
  - `test_scoring_apart_gets_jobs_and_saves_the_same_lists_with_one_or_two`:
    the child commands end in `"1"` and `"2"`, both save under the narrow
    key, and the scored tables are byte-identical.
  - `test_display_code_reached_only_in_a_worker_keeps_the_lists_from_the_narrow_key[1-narrow|2-all]`.
    The `[2-all]` case failed before the worker audit.
  - Adjusted: two CLI tests pass `--jobs 1`; the reuse test no longer
    expects scoring in the parent.
- `make check` at `272fbd9`: 1391 passed, and the parallel tests passed 3 of
  3 runs. One earlier full run failed once in
  `test_map_page.py::test_an_older_link_pasted_over_an_open_map_shows_the_starting_layers`
  (from main), which passed on reruns.
- Judge against the cache threat model settled in #124
  (`plans/cache-key_review.md`).

## Reviewer verdict, loop parallel-rebuild-3, round 1

Target merge `272fbd961cbf634b1178fe300853bd0c648bc92c` (Critical).
Reviewed against parents `b34dd8833e2ddc269583e94d8a11eddb03981285` and
`186fe159d63ee1f72f093f439d8498852e62dc97`. Changes requested under the
settled cache threat model.

### PRB-5 (High, blocking)

`src/walkbike_routes/report/cache.py:340` can reuse a scored entry from
another execution mode before the mode's audit runs. I added a normal
import of a label from `report.text` inside a scoring worker, following
the handoff's worker-only import case. Scoring in one process initially
produced the same label as scoring in workers. A one-job cold rebuild
saved the narrow entry. After editing only the label in `text.py`, a
two-job rebuild reused the old `before` tables, while live two-job
scoring produced `after-display-edit` for both destinations. The same
sequence on the parallel parent `b34dd88` refreshed the cached tables.
On the target, a run started cold with two jobs also refreshed them
under the full key. Reuse must account for the execution mode whose
display independence was checked.

### PRB-6 (High, blocking)

At `src/walkbike_routes/report/parallel.py:99`, the spawn arguments
include a setup callable from scoring. The worker imports the callable's
module while unpickling the process, before the audit hook at
`parallel.py:172` runs. In the demo probe, a scoring module initializer
used the public multiprocessing process name to choose report labels
for workers and imported `report.text` at that point. A two-job cold
build saved under the narrow key. Editing the display label left both
cached values at `before` while live two-job scoring returned
`after-display-edit`. The parallel parent refreshed the tables. A second
probe using `runpy.run_module` in the initializer reproduced the result.
Install observation before worker package initialization, or fall back
when startup has already run unobserved.

### Verification

- With either one or two jobs, the ordinary demo saved under the narrow
  key and matched main's 15 HTML, Markdown and JSON outputs and all 47
  figure payloads. The warm two-job report reused the cached figures.
  Fresh default-job site export matched main across 10 render outputs
  and 46 figure payloads. I compared payloads without the cache directory
  keys and JSON checksum prefixes.
- The parallel parent matched those saved figures. Its rendered files
  matched after applying the map-help focus change already on main.
- All 12 focused scheduler and worker-failure tests passed.
- `make validation-check` passed all 58 tests. `git diff --check` passed
  against both parents.
- `make check` passed all 1,391 tests with Chromium outside the sandbox.

## Handoff, loop parallel-rebuild-3, round 2

Target `272fbd9` -> `d79d0ce`. The user chose to fill the narrow key on one
core.

- **PRB-5 and PRB-6, accepted.**
  - The child that fills the narrow key never spawns workers. `fill.py`
    and `fill()` are as on main (no `jobs`).
  - `_score_apart()` runs plain `fill_command(out, key)`.
  - `parallel.audit_workers` and its event plumbing are removed.
  - `scored(*, jobs=1)` passes `jobs` only to in-process scoring:
    `--fresh`, cache off, and the full-key fallback.
- **New tests in `tests/test_render_cache.py`.** All but the last fail at
  `272fbd9`.
  - `test_scoring_apart_is_not_given_jobs_and_saves_what_two_jobs_score`
  - `test_scoring_apart_never_starts_worker_processes`
  - `test_the_narrow_key_is_filled_the_same_way_whatever_jobs` (the PRB-5
    probe)
  - `test_scoring_apart_starts_no_worker_that_imports_scoring` (the PRB-6
    probe)
  - `test_filling_the_narrow_key_scores_in_one_process` passes at
    `272fbd9`; it guards the new code only.
- **Removed:** the jobs-to-child test and the worker-audit tests.
- **Accepted limit:** narrow-key lists always come from one-process
  scoring. Scoring code that behaved differently inside a worker could make
  a warm run differ from `--fresh --jobs 2`. The byte-identity tests cover
  the current code.
- **Results:** `make check` 1393 passed. The parallel tests passed 3 of 3
  runs, and `make validation-check` passed 58.

## Reviewer verdict, loop parallel-rebuild-3, round 2

Target `272fbd961cbf634b1178fe300853bd0c648bc92c` to
`d79d0ce7bf63616d55454b2af6583a9c58ab81d3` (Critical). Accepted under the
settled cache threat model and the one-process narrow-fill decision.

### Verification

- PRB-5. A cold two-job request and a warm two-job request from a
  one-job fill both returned the same serial tables after changing the
  worker-only display label. The cold fill logged one-process scoring.
  At `272fbd9`, a cold two-job request used workers and returned the
  edited value while the warm request reused the older value.
- PRB-6. The scoring module's initializer ran in both spawned workers
  during a cold fill at `272fbd9`. The same cold two-job request at
  `d79d0ce` produced no worker startup markers. Explicit fresh
  two-job scoring still started both workers and saved the edited
  value under the full key, as allowed by the settled decision.
- A display import in serial scoring triggered the full-key fallback.
  It used two workers and refreshed the tables after the display edit.
  With the cache disabled by a package link, scoring used two workers
  and produced no cache files.
- Ordinary cold one-job, cold two-job and warm two-job reports matched
  the base across 15 HTML, Markdown and JSON outputs and 47 saved figure
  payloads. Cold two-job and fresh default-job site export matched
  across 10 render outputs and 46 saved payloads. Cold site export
  scored serially and drew destination maps in two workers. The
  payload comparison excluded cache directory keys and JSON checksum
  prefixes.
- All 17 focused scheduler and cache tests passed.
- `make validation-check` passed all 58 tests. `git diff --check` passed.
- `make check` passed all 1,393 tests with Chromium outside the sandbox.

## Loop parallel-rebuild-4

- Loop ID and round: `parallel-rebuild-4`, round 1 of 1 (Small)
- Implementer: `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` or `walkbike-reviewer-2`
- Expires (UTC): `2026-12-08 01:11`

## Handoff, loop parallel-rebuild-4, round 1

- Target: `f02391e` -> `4204dfa`, a one-line CI change. The `test` job's
  `timeout-minutes` goes from 20 to 30.
- **Why.** On PR #131, CI run 47946896434 cancelled `test (3.12)` at the
  20-minute limit, at 82% of the tests, with no failures. `test (3.14)`
  passed in 15.6 minutes.
  - `tests/test_render_cache.py` took about 9.5 minutes on 3.12 and 6.7 on
    3.14, against about 4 on main.
  - Pinned to 4 local cores, the same file takes 2:35 on this branch and
    2:06 on main. Hosted runners are just slow to start the extra Python
    processes the guard and `--jobs` tests need.
  - Coverage doesn't follow subprocesses, and no test hit the 60 s
    per-test timeout.
- **Settled.** The new tests stay as accepted. No code changes.

## Reviewer verdict, loop parallel-rebuild-4, round 1

Target `f02391e8a056ab02a87b6a7c2544a8c5026d3d87` to
`4204dfaa1b2c8232020e0c0a87747318bfe3bb0a` (Small). Accepted.

- Parsed workflow comparison found one configuration change. The `test`
  job limit goes from 20 to 30 minutes for Python 3.12 and 3.14. The
  individual-test timeout remains 60 seconds.
- GitHub recorded the Python 3.12 Test step as cancelled after 20m 05s.
  The Python 3.14 job succeeded in 16m 04s. The workflow comment's
  22-minute figure is an estimate, since the earlier 3.12 step was
  cancelled. No hosted run was listed for `4204dfa` at review time.
  [CI run 47946896434](https://github.com/geoff-davis/walkbike-routes/actions/runs/47946896434).
- `make check` passed all 1,393 tests. The synthetic demo completed end to
  end in the detached target.
- `git diff --check` passed for the target.
