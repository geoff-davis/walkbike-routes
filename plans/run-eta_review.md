# Review: run-eta

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer-2 reviews round 1
- Review target: `14890ae` -> `5f329ed`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `run-eta-1`, round 1 of at most 2
- Implementer (the reviewer replies here): `walkbike-implementer-2`
  (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 00:31`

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
