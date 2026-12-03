# Review: barriers-combined

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `0579d3d` -> `6eac42f`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `barriers-combined-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-03 23:48`

## Handoff, round 1

- Tier: Standard (new aggregation and a new list on the all-destinations map)
- Part two of issue #73; part one (barriers at shorter limits, clickable
  rows) is #74, merged.
- Intended behavior and acceptance criteria:
  - `screens.combined(screens_by_destination)` returns one saved-screen
    table: rows with the same `treatment` and `section_id` across
    destinations become one, with `weighted_generalized_minutes_saved` and
    `benefiting_weight` summed, `by_destination` as `(destination,
    minutes)` pairs most first, place words and geometry from the first
    listing, `analyzed_weight` and `best_part_minutes_saved` NaN and the
    best-part columns empty (no single total or best part spans
    destinations). Ranks restart within each treatment, most minutes first
    (ties by `section_id`). Empty input gives an empty table.
  - The all-destinations map's full-limit runs get `screen` from the
    combined table of every destination's `screen.parquet` for that run,
    cut by the existing `priorities`. Shorter-limit runs keep `[]` and so
    show the full limit's list (from #74).
  - Each combined row has `from`: "<destination name> N.N min, ..." in the
    popup and the panel as "From each destination: ...". Per-destination
    maps have `from` "" and are unchanged.
  - The panel's barrier note on the all-destinations page says the sums are
    added up over the destinations that list each change, and are at least
    what is shown.
- Changed areas: `analysis/screens.py` (`combined`); `report/map.py`
  (`_screen` split into `_screen_rows`; new `_combined_screen` and
  `_from_each`; `combined_page_data` fills `screen`); `report/map.html`
  (popup, panel row, note); tests.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `pytest tests/test_screens.py tests/test_map_page.py -k "adds_up or no_screens"` | `6eac42f` | 3 passed | implementer |
  | same, with `src/` from `0579d3d` | base | 3 failed (ImportError x2; "the all-destinations page lists no barriers") | implementer |
  | `make check` | `6eac42f` | 1160 passed | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | same change, two destinations | `test_a_change_listed_for_several_destinations_adds_up` | caught on base | sums, order, rank, empty best part |
  | destination with an empty screen | same test (`empty`) and `test_combining_no_screens_gives_an_empty_table` | caught on base | skipped |
  | demo all-destinations page | `test_the_all_destinations_page_adds_up_each_barrier` | caught on base | per-destination minutes add up to the row |
  | per-destination pages | same test, `none` branch; existing smoke test | exercised | no `from` |

- Settled decisions (do not re-report): changes merge only when
  `treatment` and `section_id` match exactly; the existing `priorities`
  cut applies to the combined table; the report's all-destinations section is
  not changed in this slice.
- Known limitations and out of scope:
  - A long street can be listed twice when destinations saved different
    stretches of it (different `section_id`); merging overlapping stretches
    is not attempted.
  - Each destination's saved screen holds only its own top places, so the
    sums are lower bounds; the page says so.
  - People helped are summed over destinations, so someone counted for two
    destinations (different age groups) counts twice; the column is "helped"
    per destination added up, not distinct people.
