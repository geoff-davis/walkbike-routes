# Review: faster-rebuild

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `b3446ae` -> `5831b2e`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `faster-rebuild-1`, round 1 of at most 3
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
