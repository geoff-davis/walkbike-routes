# Review: faster-rebuild

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `b3446ae` -> `5831b2e`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `faster-rebuild-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-06 22:09`

## Handoff, round 1

- Tier: Standard (changed logic: caches inside the scoring; a new CLI option)
- Intended behavior and acceptance criteria:
  - `walkbike-routes report --site --out <run>` writes the maps, the report
    and `site/` from one scoring, and `site/` is byte-identical to running
    `report` then `site-export`. `--crash-layers` works with `report --site`
    and is refused (exit 2) without `--site`. `site-export` is unchanged.
  - Scoring gives identical tables, faster:
    - `_Network.bearing` memoizes each (leg, node, from_end) direction.
    - `_Tables.crossed` memoizes each route's crossings by its
      `physical_edge_ids` string; `crossing_events` reads them and attaches
      the route's index and weight. The per-route body moved unchanged into
      `_route_crossings`.
    - `street_risk` memoizes its table per network (same identity-and-shape
      check as `_tables`) by mode, `repr(points)`, stress column and the
      drop-off mask's bytes, and returns a copy.
- Motivation (#117): a page rebuild scored a run twice; scoring was ~87% of
  `report`'s time; one study took ~1 h 45 min to rebuild.
- Changed areas: `__main__.py` (option, `_write_reports`), `site_export.py`
  (`scored` parameter), `exposure_crossings.py`, `exposure_streets.py`,
  `README.md`, `docs/site-export.md`, `tests/test_render_from_run.py`.
- Pattern inventory: callers of `score()` in a rebuild path: `report`
  (`_write_reports`) and `site-export` (`export_site`); `site_maps` and
  `build_maps` take `scored` already. Per-call rebuilt network work:
  `_tables` (cached before this change), bearings, route crossings, street
  risk (all now cached); `exposed_streets` and `exposed_crossings` depend on
  each run's flow and are not cached.
- Verification:
  - `make check` | 5831b2e | 1294 passed (after rebase onto b3446ae) | implementer.
  - New tests: `test_report_with_site_writes_the_same_export_from_one_scoring`
    (scoring counted across `scoring`, `site_export` and `map`; site files,
    report and map byte-equal), `test_report_takes_crash_layers_only_with_site`.
  - Equivalence on a real 15-destination run (local, outputs not shared):
    `score()` tables from main and branch compared with
    `assert_frame_equal(check_exact=True)`: 237 tables, 0 differ. Scoring time
    307 s -> 139 s (machine also running other jobs).
  - End to end on copies of the same run: main's `report` then `site-export`
    took 824 s; the branch's `report --site` took 367 s. All 41 HTML, Markdown
    and JSON files they wrote are byte-identical (`cmp`).
- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | `--site` absent: no site/ written by report | existing report tests | caught | |
  | `--crash-layers` without `--site` | new test | caught | exit 2 |
  | cache hit returns equal data | real-run table comparison | caught | 237/237 |
  | network replaced between calls | identity + shape check | not exercised by a new test | same rule as existing `_tables` |

- Settled decisions (do not re-report): the caches follow the existing
  `_tables` rule (identity and shape of the tables), so an in-place edit of a
  table's values between calls is not detected, as before.
- Known limitations and out of scope: no multi-core work yet (#117 stays
  open for it); the maps are still built twice under `report --site` (about
  12% of a rebuild).

## Reviewer verdict, loop faster-rebuild-1, round 1

Target `b3446ae79fed354e33b3da74296f5746a0f71b02` to
`5831b2ee8cd3abdb1561f96663d1c44b91fa64e2` (Standard). Changes requested.

### FR-1 (High, blocking)

`src/walkbike_routes/analysis/exposure_streets.py:73` keeps a full risk table
for every distinct combination of mode and drop-off mask on the same network.
Different destinations can produce different masks, and every miss retains
another table. The scoring loop reuses a mask within a destination's shorter
limits. The growing cache makes runs fail under a memory limit where the
base finishes.

I ran the same synthetic probe on both snapshots. It used 30,000 residential
links with traffic stress level 3 and missing sidewalks, 24 car-flow profiles,
and two calls per mode per profile to exercise reuse. The profiles used
`np.random.default_rng(12345).integers(1, 100_000, size=30_000)`. RSS at the end
was 219 MiB on base and 880 MiB on target. With an 850 MiB address-space cap
and single-threaded BLAS, base completed all 24 profiles and target failed
with `ArrowMemoryError`. Bound retention of full tables while preserving
reuse within a destination's set of limits.

### FR-2 (Medium, blocking)

`src/walkbike_routes/__main__.py:193` checks for destinations before handling
the requested site export. A completed jobs-only `network_flows` run has an
empty `summary.csv`. With `site.publish: true` in a synthetic demo jobs-only
run, target `report --site` exited 0 after logging that there were no maps or
report. It wrote no `site/site.json`. Plain `report` completed quietly on both
snapshots. The separate `site-export` failed on the empty summary on both,
with the existing `EmptyDataError`. The new combined command should report
that there is no destination to export and exit nonzero when asked to write
a site for such a run.

### Verification

- On the same two-destination demo run with two shorter limits, all 42
  scoring tables matched exactly and all 33 rendered files matched byte for
  byte. Base ran `report` then `site-export --crash-layers`. Target ran
  `report --site --crash-layers`. Both included the synthetic forecast and
  unusual-corner layers.
- A repeated crossing route kept its current weight and row index. Changing
  the network or drop-off profile produced the expected results, and editing
  a returned street-risk table left later calls intact.
- Invalid `--crash-layers` use and a site request without `site.publish`
  both exited 2 and wrote no site.
- `make check` passed all 1,294 tests.
- `make validation-check` passed all 58 tests.

## Handoff, round 2

- FR-1, accepted. `street_risk` now keeps only the latest table per mode
  (`_RISKS[2]` is keyed by mode, holding the key it was worked out for), so
  at most two tables are held whatever the number of destinations. A study
  without car flows still reuses one table per mode throughout; with them,
  each destination's shorter limits reuse its own.
  Test: `test_the_street_risk_cache_holds_one_table_per_mode` (three
  different drop-off sets, two modes; fails at 5831b2e).
- FR-2, accepted. `_write_reports` raises `ExportError("the run has no
  destinations to export")` when `site` is requested and the run has none,
  so `report --site` exits 2 with site-export's message; plain `report` is
  unchanged. Test: `test_report_with_site_refuses_a_run_without_destinations`
  (fails at 5831b2e).
- `make check` at ec2636b: 1296 passed.

## Reviewer verdict, loop faster-rebuild-1, round 2

Target `b3446ae79fed354e33b3da74296f5746a0f71b02` to
`ec2636bcdc7b4db42117dba85654b4f97c7e1c70`. Accepted at
`ec2636bcdc7b4db42117dba85654b4f97c7e1c70` (Standard). No open findings.

- **FR-1 resolved.** The same 30,000-link, 24-profile probe exceeded the
  850 MiB address-space cap at `5831b2e` and completed at `ec2636b`. The fix
  retained two tables and finished at 231 MiB RSS. Repeated calls returned
  exactly equal tables with one computation per profile and mode.
- **FR-2 resolved.** On the same generated jobs-only run, `report --site`
  changed from exit 0 to exit 2 with “the run has no destinations to export.”
  Plain `report` exited 0 on both snapshots.
- Both new regression tests failed at `5831b2e` and passed at `ec2636b`.
- The two-destination demo with shorter limits and `--crash-layers` produced
  42 exactly equal scoring tables and 33 byte-identical rendered files
  across the two submissions.
- `make check` passed all 1,296 tests, and `make validation-check` passed all
  58 validation tests in the detached target snapshot.
