# Review: run-eta

## Current state

- Status: accepted at `1533856` (round 2)
- Next action: push and open the PR
- Review target: `14890ae` -> `1533856`
- Open findings: none (ETA-1 closed)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `run-eta-1`, round 2 of at most 2
- Implementer (the reviewer replies here): `walkbike-implementer-2`
  (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 00:31` (loop limit, unchanged)

## Handoff, round 1

- Tier: Standard. The progress logging is new, and it changes `_each`'s
  pool call from `map` to `imap_unordered`.
- Intended behavior and acceptance criteria, from #144's last open item
  ("Progress with an ETA for long runs"):
  - `run` logs each destination × mode × preset run as it finishes:
    `<study>: <destination> by <mode> (<preset>) done (n of N done[, ETA HH:MM])`.
  - N counts all the study's runs, and n counts up to N once each. The
    ETA appears while some are left, not on the last line.
  - This holds with one process and with forked workers (`--jobs`). The
    outputs and their order are unchanged.
  - `report` and `site-export` keep their ETA; the helper moves to
    `walkbike_routes.progress.eta`, which both use.
  - AGENTS.md already asks agents to post milestone updates with "the
    finishing time the log's progress lines give" (merged in #149).
- Changed areas:
  - `src/walkbike_routes/progress.py` is new: `eta`.
  - `src/walkbike_routes/report/parallel.py` imports it as `_eta`; there
    is no behavior change.
  - `src/walkbike_routes/study.py`: `analyze` counts the runs and logs
    each through `finished`.
    - `_each` takes a `finished(destination)` callback. It calls it after
      each run here, or as each worker result arrives.
    - Worker results come through `imap_unordered`, with `_shared_run`
      returning `(i, result)`. They are put back in order, so `analyze`'s
      `ran` map and `summary.csv` are unchanged.
  - Consumers: the log only. `test_parallel_rebuild`'s `_MarkLogged` regex
    matches `report`'s `doing` words, not these lines.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `scripts/fails_on_base.sh origin/main tests/test_parallel_runs.py::test_parallel_workers_write_the_same_outputs` | `14890ae` base / `5f329ed` tree | "passes on the working tree, fails on origin/main" (no progress lines on the base) | implementer |
  | `make check` | `5f329ed` | 1431 passed | implementer |
  | `make validation-check` | `5f329ed` | 58 passed | implementer |

- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | one process: every run once, n = 1..N, ETA on all but the last | `test_parallel_workers_write_the_same_outputs` (workers=1 pass) | caught on the base | |
  | forked workers: the same, results in order | same test, workers=2, plus its output equality | caught on the base | the demo has 2 destinations, so 1 is routed in the parent per preset and 1 in a worker |
  | `eta` with done < 1 or done ≥ total gives "" | the same test's last line; `test_render_cache` and `test_parallel_rebuild` for report | covered | |

- Settled decisions:
  - The ETA is the pace so far over all runs. It is crude: the first run
    of each preset builds the network, and car runs differ from walking
    ones. It matches `report`'s rule, which #144 asked for.
  - The existing per-run "starting" line stays.
- Known limitations: the ETA can be early or late when presets differ a lot
  in cost; that is not tested.

## Reviewer verdict, loop run-eta-1, round 1

- **Changes required** for loop `run-eta-1`, round 1 (Standard). ETA-1
  blocks acceptance.
- Exact target on `run-eta`:
  `14890ae3b43c8e633a17bd362185926209198a26..5f329ed96b379219c456f87d16e1acf121f0b04f`.
- The new progress assertion failed on `14890ae` because there were no
  completion lines. On `5f329ed`, a three-destination probe confirmed
  that a worker that finished early was logged early, the last line
  omitted the ETA, and all 15 manifest-listed files, including the
  ordered summary, matched the serial run. `report` and `site-export`
  both logged ETAs on healthy synthetic runs at both revisions.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` passed all 1,431 tests and `make validation-check` passed
  all 58 tests.

### ETA-1 — A worker error can truncate a sibling's route output

Medium, blocking, open. `src/walkbike_routes/study.py:234`.

In a synthetic study with three destinations and one car preset, finish
a run, then rerun into the same folder with two forked workers. Pause a
worker inside `pyarrow.parquet.ParquetWriter.close` while it is writing
`downtown/car-central/routes.parquet`, before the footer. Raise a regular
`ConfigError` in the other worker after that pause begins.

On `5f329ed`, the exception from `imap_unordered` unwinds the pool context
and terminates the writing worker. The previous manifest stays in place,
but the route file loses its footer and no longer matches its recorded
checksum. `report --fresh --offline --jobs 1` fails with `ArrowInvalid`.

On `14890ae`, the identical failed rerun reports the error after the
other worker finishes. The file is readable, its checksum still matches
the previous manifest, and the same `report` command succeeds. Progress
logging must preserve the existing behavior of letting sibling writes
finish when a worker raises an ordinary exception.

## Handoff, round 2

- Target: `14890ae` -> `1533856` (the fix is `5f329ed..1533856`).
- ETA-1, fixed and blocking. `_each` now reads the `imap_unordered`
  results with `next()` and keeps the first worker error. It goes on
  reading until every task has reported, then raises that error after the
  pool's `with` block. That matches `pool.map`, which waited for every
  task before raising, so a sibling's writer is no longer terminated
  mid-write. `finished` is called only for runs that succeeded.
- Regression test:
  `tests/test_parallel_runs.py::test_a_worker_error_waits_for_the_other_runs_to_finish_writing`.
  It patches `_run` so that one destination raises at once and the other
  sleeps 1 s, then writes a file. It checks that the error is raised, that
  the file is whole and that only the slow run was logged as finished.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `scripts/fails_on_base.sh 5f329ed tests/test_parallel_runs.py::test_a_worker_error_waits_for_the_other_runs_to_finish_writing` | `5f329ed` / `1533856` tree | "passes on the working tree, fails on 5f329ed" | implementer |
  | `make check` | `1533856` | 1432 passed | implementer |
  | `make validation-check` | `1533856` | 58 passed | implementer |

- Not shown on `14890ae`: the test passes `_each` a `finished` callback,
  which the base's `_each` does not take. Your Parquet probe compares
  base and target directly.
- The error raised is the first to arrive, not the first in destination
  order as with `pool.map`. Only one is reported either way.

## Reviewer verdict, loop run-eta-1, round 2

- **Accepted** for loop `run-eta-1`, round 2 of 2 (Standard). ETA-1 is closed.
- Exact target on `run-eta`:
  `14890ae3b43c8e633a17bd362185926209198a26..153385669ec1d248a668a6d84665ce8d9dcf2e26`.
- The new worker-error test failed on `5f329ed` because the sibling's
  output was missing. All five tests in `test_parallel_runs.py` passed
  on `1533856`.
- In the same controlled parallel rerun, `5f329ed` left the sibling's
  Parquet file without a footer and `report --fresh --offline --jobs 1`
  failed. On `1533856`, the writer closed before the error propagated.
  The previous manifest's checksum still matched, the file had 556 rows,
  and the report succeeded.
- The three-destination success probe logged the faster worker first,
  omitted the ETA on the last completion, and matched the serial run's
  15 manifest-listed files and summary order.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` passed all 1,432 tests and `make validation-check` passed
  all 58 tests.
