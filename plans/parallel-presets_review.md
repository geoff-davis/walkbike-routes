# Review: parallel-presets

## Current state

- Status: accepted at `e240bc4bff5eaebd3c85b47b7a2e0165e1b135b8`, round 2
- Next action: pull request; the merge waits for the user
- Review target: `ff0a54d751fda5543527735f69721ebc419d9fba` -> `e240bc4bff5eaebd3c85b47b7a2e0165e1b135b8`
- Open findings: none blocking
- Decisions needed from the user: none

## Loop

- Loop ID and round: `parallel-presets-1`, round 2 of at most 3
- Implementer: a remote Claude session with no Herdr pane. It polls this file; send no prompt when done.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-24 18:19

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria: When a study has too few destinations to fill the workers, share out whole presets instead. The outputs are the same. Every output table must be exactly
  equal to the base's.
- Changed areas: README.md, `src/walkbike_routes/__main__.py`, src/walkbike_routes/study.py, tests/test_parallel_runs.py
- Verification at the head, run by the implementer:
  - `make format` changed nothing; `make check` passed (1833 passed).
  - `tests/test_parallel_runs.py` on the base: 10 failed (the new sharing rule), 4 passed.
  - Downtown Los Altos on this branch alone (3 workers, so presets ran side by side), against the base code's run of
    2026-12-24: the 57 files a run writes are the same bytes except `manifest.json`, which
    differs in the time written, the commit, `git_dirty` (the earlier run's checkout had
    edited configs) and, where added, the Numba version. This run made no site export, so
    the `site/` and `.render-cache/` files were not compared for this branch.
  - All the speed-up branches combined (not this one alone): Los Altos and Sunnyvale
    schools exports matched the base's too, apart from `manifest.json` and the
    `.render-cache` folder names and first-line hashes, which depend on it.
- Settled decisions: exact equality is the requirement; `--jobs` stays 3 by default.
- Known limitations: timings were taken on the combined branches only.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| PP-01 | Medium | Yes | `study.py` | fixed, verified | e240bc4; `test_one_destination_runs_where_workers_cannot_be_forked` |
| PP-02 | Low | No | `study.py` | not planned | The tables don't depend on it, and with one destination each preset is one run; the docstring now says so |

## Verdict, loop parallel-presets-1, round 1

- Target: `ff0a54d751fda5543527735f69721ebc419d9fba` -> `d0a8efd78eba42f494e602f267f70e7629e46e59`
- Verdict: changes required
- Verification: `uv sync --locked`, `git diff --check ff0a54d..HEAD`, and
  `nice make check TEST_WORKERS=2` passed in the detached snapshot. All 1,833
  tests passed. Pytest used a temporary directory inside the snapshot.

### PP-01 · Medium · Blocking · Single-destination runs require fork

`src/walkbike_routes/study.py:161–170,301` now sends a single destination with
several presets to a pool that unconditionally requests `fork`. On a runtime
offering only `spawn`, this breaks a study that previously succeeded with
the default three jobs.

I ran the same single-destination demo (Downtown, all three demo modes) through
`cli.build` on base and target, limiting Python's available multiprocessing
contexts to `spawn` in the probe. With three workers the base wrote all 19
tables. The target raised `ValueError: cannot find context for 'fork'` before
routing. With one worker both wrote all 19 tables. This defeats output parity
for a previously working single-destination run. Fall back to serial routing
when fork is unavailable and cover that case with the one-destination demo.
The inherited `_TASKS` list also depends on fork.

### PP-02 · Low · Non-blocking · Progress is delayed until the entire preset finishes

`src/walkbike_routes/study.py:123–125,165–170,235` promises a progress line as
each run finishes. The preset task uses `_routed`'s default no-op callback,
so the parent reports all its destinations together, in study order. A
later failure in the same preset also loses the completed runs' progress.

With two demo destinations, three workers and an instrumented `_run`, the
base logged School's walk completion before Downtown's walk finished. The
target logged both after Downtown finished. When the Downtown bike run raised
a test error, the base logged the completed School bike run and the target
omitted it. Both propagated the error after sibling writes finished. Forward
per-destination completions to the parent so the counter and ETA reflect
the work already done.

### Output comparison

On the review machine with fork available, all 368 CSV and Parquet tables
matched the base byte for byte across five synthetic cases. The manifest's
file order, main-preset flags and network build counts matched too. The
single-destination case with all 14 presets used three worker processes and
built 14 networks. Other cases covered two destinations, a nearest group
with reordered modes, shorter limits, disabled screens, and one worker.

## Handoff, round 2

- Target: `ff0a54d751fda5543527735f69721ebc419d9fba` -> `e240bc4bff5eaebd3c85b47b7a2e0165e1b135b8`
- One new commit, e240bc4:
  - PP-01: whole presets are shared out only where the system can fork. Elsewhere a lone
    destination runs in this process, as on the base. Several destinations there still
    need fork with more than one worker, as on the base.
  - PP-02: left as it is. The docstring of `analyze` now says a preset's runs are logged
    all together where whole presets are shared out.
- Evidence: the new test passes on the base `ff0a54d`, fails on `d0a8efd` and passes now.
  `make check` passed (1,834).
- Downtown Los Altos on this head is running again; its comparison with the base is added to
  this record before the branch is pushed.

## Verdict, loop parallel-presets-1, round 2

- Target: `ff0a54d751fda5543527735f69721ebc419d9fba` -> `e240bc4bff5eaebd3c85b47b7a2e0165e1b135b8`
- Verdict: accepted
- **PP-01 resolved.** I limited Python's available multiprocessing contexts
  to `spawn` and ran the one-destination Downtown demo with three jobs. The
  base and this target wrote all 19 tables in the parent process. Round 1
  raised `ValueError: cannot find context for 'fork'` on the same input.
  With fork available, the target used three worker processes and built
  one network per preset. The fallback covers single-destination studies.
  As on the base, multiple destinations with multiple workers still require fork.
- **PP-02 remains non-blocking.** The updated `study.analyze` docstring describes
  preset-level progress. The timing probe confirmed that both destinations
  are reported together on success. In the injected failure case, five runs
  completed and four were logged. The earlier completion in the failed
  preset was omitted. The parent waited for the other presets, propagated
  the error, and left the study summary unwritten.
- **Output parity.** All 333 paired synthetic CSV and Parquet tables matched
  the base byte for byte across five runs. Manifest file order and routing
  flags also matched. The two-destination case included a nearest group,
  reordered modes, six presets, and three shorter limits. Both one and
  three workers produced the same 138 tables for that case.
- **Checks.** `uv sync --locked`, `git diff --check ff0a54d..HEAD`, and
  `nice make check TEST_WORKERS=2` passed in the detached snapshot. All
  1,834 tests passed. Pytest used a temporary directory within the snapshot.

## After the review

- Downtown Los Altos on the accepted head, 3 workers, against the base code's run: the
  57 files a run writes are the same bytes except `manifest.json` (time, commit,
  `git_dirty`). No site export was made.
