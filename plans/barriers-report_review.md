# Review: barriers-report

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `12eab4a` -> `9302485`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `barriers-report-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-04 00:47`

## Handoff, round 1

- Tier: Standard (a new table in the report; `screen_table` gains a mode)
- Last part of issue #73; follows #75 (`screens.combined`, the
  all-destinations map list).
- Intended behavior and acceptance criteria:
  - In the report's "All destinations together" section, after each mode's
    risk lists, a fold "<Mode>: where a change would open new routes" holds
    the table of that run's barriers combined over the destinations
    (`screens.combined` of each destination's `screen.parquet` for the same
    mode and preset, cut by `priorities` as every screen table is). No fold
    when no destination has a screen for that run.
  - `screen_table(..., labels=...)` is the combined mode: the fifth column
    is "Saved for each destination" ("<name> N.N min, ...", most first, from
    `by_destination`), left-aligned, in place of "Share of those counted"
    (a combined screen has no single counted total). Without `labels` the
    table is unchanged.
  - The fold's note is the usual screen terms plus: savings are added up
    over the destinations that list the change, so the totals are at least
    what is shown, and someone counted for two destinations is helped twice.
  - The new column has a hover note (`text.tips`).
- Changed areas: `report/tables.py` (`screen_table`, `_combined_screen`,
  `COMBINED_SCREEN_NOTE`, `combined_sections`); `report/text.py`
  (`SAVED_FOR_EACH` and its tip); tests.
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `pytest tests/test_map_page.py tests/test_screens.py -k "barriers_together or combined_barriers"` | `9302485` | 2 passed |
  | same, with `src/` from `12eab4a` | base | 2 failed (no fold in the section; `screen_table` has no `labels`) |
  | `make check` | `9302485` | 1162 passed |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | combined table rows and header | `test_the_report_lists_combined_barriers_with_each_destinations_minutes` | caught on base | minutes per destination, total, helped |
  | demo report's all-destinations section | `test_the_report_lists_the_destinations_barriers_together` | caught on base | fold, column, note |
  | runs with no screens (shortest presets) | `tests/test_combined_exposure.py` (unchanged, passes) | exercised | no fold added |
  | per-destination screen tables | existing `screen_table` tests | exercised | unchanged without `labels` |

- Settled decisions (do not re-report): the limits of `screens.combined`
  accepted in the barriers-combined review (exact `section_id` match, lower
  bounds, helped summed per destination).
- Known limitations and out of scope: the combined table is in the main
  report only where the all-destinations section already appears (it needs
  that section's exposure lists to exist).
