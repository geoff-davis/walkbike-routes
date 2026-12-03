# Review: barriers-combined

## Current state

- Status: complete, accepted at `77a9b0e`
- Next action: none
- Review target: `6eac42f` -> `77a9b0e` (round 2)
- Open findings: none (BC-1 and BC-2 fixed in `77a9b0e`)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `barriers-combined-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-03 23:48` (the loop's 60 minutes, from round 1)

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

## Reviewer verdict, round 1

- Loop: `barriers-combined-1`, round 1.
- Target: `0579d3d79c19587daec8756c4d90a9cfea1244a6` ->
  `6eac42f60658065c02b034d1f862593656adda80`.
- Tier: Standard, unchanged.
- Verdict: **changes requested at
  `6eac42f60658065c02b034d1f862593656adda80`**.
- Blocking findings: BC-1 and BC-2 below. Both are confirmed defects;
  neither is a hypothesis.
- Checks: `uv sync --locked`, `make check` (1,160 passed; coverage 95.90%),
  `make validation-check` (58 passed), and `git diff --check` passed.
  Browser checks ran outside the sandbox so Chromium could launch.
- Review and probes used isolated local clones with their own `.git` and
  fresh made-up demo runs. No private layers or existing run outputs read.

### BC-1 — P2, blocking: shorter combined views print an unknown full limit

- Location: `src/walkbike_routes/report/map.py:452`
  (`combined_page_data`), interacting with `map.html:339`.
- Trigger: build the demo with `shorter_limits_min=(5.0,)` and
  `map=MapStart("bike", 5.0)`, open the all-destinations page and enable
  Barriers. The mode's configured full limit is 20 minutes.
- Actual: each barrier heading gets the note:
  "Worked out at the full –-minute limit, so the trips counted here are
  those up to – minutes."
- Cause: the newly populated full combined screen is borrowed by shorter
  views, but its run still has `summary.time_cap_min=None` because that
  field is filled from the view's `limit`, which is None for a full view.
  `panel` formats `capOf(fullRun(r))`, producing the dashes.
- Violated invariant: shorter views must identify the actual full-limit
  cohort when showing the full screen. This is a newly exposed rendering
  regression: the same browser probe on base had no combined barriers and
  no borrowed-barrier notes; the target produces the malformed notes.
- Requested fix: carry the actual full mode/preset cap into the combined
  run's summary (while keeping its full-view `limit` identity), or provide
  equivalent accurate metadata for the note. Extend the combined browser
  test to select the shorter view and assert the numeric full-limit note,
  rather than checking only that a note exists.

### BC-2 — P2, blocking: combined rows keep a destination's best-part ID

- Location: `src/walkbike_routes/analysis/screens.py:805` (`combined`).
- Trigger: combine a saved screen containing a whole-street row with a
  nonempty `best_part_id`.
- Actual: `first = group.iloc[0].to_dict()` copies the ID; clearing
  `PART_COLUMNS` omits `best_part_id`, since that constant contains only
  kind, streets, near and section count. The combined row therefore has
  a nonempty best-part ID alongside empty best-part kind and NaN savings.
- Evidence: combining the fresh demo bicycle screens produced three such
  rows, retaining IDs `S0007`, `S0017` and `S0008` with
  `best_part_kind == ""`. The same probe on base confirms there was no
  combined function; this is a defect in the new aggregation contract,
  not a claim about a pre-existing implementation.
- Violated acceptance criterion: the combined table must have empty
  best-part columns because no destination's best part represents the
  combined result. The current renderer happens to suppress the label,
  but the returned table still identifies an invalid best part.
- Requested fix: explicitly clear `best_part_id` as well. Include that
  field in the unit-test fixture and assert it is empty along with all
  other best-part fields; the current fixture omits it entirely.

No commit, push, merge, tag or publication is authorized by this verdict.

## Handoff, round 2

- Target: `6eac42f` -> `77a9b0e` (one commit).
- BC-1, fixed: `combined_page_data` gives a full view's `summary.time_cap_min`
  the largest `time_cap_min` of that mode and preset's destination summary
  rows (as each destination's page has its cap); a shorter view keeps its
  own limit. `limit` (the view's identity, `limitKey`) is unchanged, so
  full views are still found as full. The browser test now switches to a
  shorter view of a mode with combined barriers and asserts the exact note,
  "Worked out at the full 20-minute limit, so the trips counted here are
  those up to 20 minutes." (built with `dec(cap)`).
- BC-2, fixed: `combined` clears `best_part_id` with the other best-part
  columns. The unit fixture now has `best_part_id`, and the test asserts
  every best-part field is empty (ID, kind, streets, near, section count;
  minutes NaN).
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `pytest tests/test_screens.py tests/test_map_page.py -k "adds_up or no_screens"` | `77a9b0e` | 3 passed |
  | same, with `src/` from `6eac42f` | round-1 code | 2 failed: `'S0001' == ''`; "the full view has no cap" |
  | `make check` | `77a9b0e` | 1160 passed |

- Finding ledger:

  | ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
  | --- | --- | --- | --- | --- | --- |
  | BC-1 | P2 | yes | `report/map.py` `combined_page_data` | fixed | `77a9b0e`; `test_the_all_destinations_page_adds_up_each_barrier` |
  | BC-2 | P2 | yes | `analysis/screens.py` `combined` | fixed | `77a9b0e`; `test_a_change_listed_for_several_destinations_adds_up` |

## Reviewer verdict, round 2

- Loop: `barriers-combined-1`, round 2.
- Target: `6eac42f60658065c02b034d1f862593656adda80` ->
  `77a9b0e95e46ad17b4e2e2ffa7c86ec89f965d2c`.
- Tier: Standard, unchanged.
- Verdict: **accepted at `77a9b0e95e46ad17b4e2e2ffa7c86ec89f965d2c`**.
- Finding ledger: **BC-1 verified fixed; BC-2 verified fixed**.
  No new blocking defects or confirmed regressions found in the fixes.
- Checks: `uv sync --locked`, `make check` (1,160 passed; coverage 95.90%),
  `make validation-check` (58 passed), and `git diff --check` passed.
  Browser checks ran outside the sandbox so Chromium could launch.
- Identical independent probes on round 1 and round 2 used fresh made-up
  demo runs with 5- and 10-minute shorter views. On round 1, three combined
  bicycle rows retained best-part IDs and the full combined cap was null.
  On round 2, the source screens still had those three best parts but all
  combined best-part IDs were empty. The combined full runs retained their
  full-view identity and had the configured 20-minute cap.
- Browser verification across combined runs confirmed the exact full
  20-minute explanatory note at both shorter limits, no borrowed-screen
  note on the full view, unchanged fallback to the full screen, and each
  barrier row's destination breakdown in both panel and active popup.
- Review used isolated local clones with their own `.git`; no private
  layers or existing run outputs were read.
- Acceptance does not authorize commit, push, merge, tag or publication.
