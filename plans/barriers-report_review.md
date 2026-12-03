# Review: barriers-report

## Current state

- Status: complete, accepted at `9302485`
- Next action: none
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

## Reviewer verdict, round 1

- Loop: `barriers-report-1`, round 1.
- Target: `12eab4a4a0adf86e61766dc7c21945e60f49f94f` ->
  `9302485a2f663d9f5c5abf099dba2ed7349dafb6`.
- Tier: Standard, unchanged.
- Verdict: **accepted at `9302485a2f663d9f5c5abf099dba2ed7349dafb6`**.
- Findings: none. No blocking defects or confirmed regressions found.
- Checks: `uv sync --locked`, `make check` (1,162 passed; coverage 95.91%),
  `make validation-check` (58 passed), and `git diff --check` passed.
  Browser checks ran outside the sandbox so Chromium could launch.
- Independent base/head probes built fresh made-up demo reports using
  default presets and a shortest-route variant. The target default report
  added two combined barrier folds: walking (10 rows) and cycling (6 rows),
  with destination savings, numeric totals and helped values. The base had
  no combined barrier folds. Both shortest-route reports had no such folds.
- Probes verified the combined fifth-column header, left alignment,
  nonempty hover note and destination breakdowns. Everything after the
  all-destinations section, including per-destination screen tables, was
  byte-identical in the base/head Markdown reports for both variants.
- Existing and new tests passed for aggregation values, combined report
  placement and wording, and the unchanged per-destination table mode.
- Review used isolated local clones with their own `.git`; no private
  layers or existing run outputs were read.
- Acceptance does not authorize commit, push, merge, tag or publication.
