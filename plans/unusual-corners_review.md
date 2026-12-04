# Review: unusual-corners

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `f2dbf6f` -> `36b8b63`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `unusual-corners-1`, round 1 of at most 2
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 23:15

## Handoff, round 1

- Tier: Standard. A new map layer, two new columns read from the private
  forecast file, and a new value in the export's `crash_layers`.
- Intended behavior and acceptance criteria:
  1. A crash forecast file may mark corners `unusual` (true or false) and
     give `background_bike_crashes`, what a corner like each would usually
     have. `layers.crash_forecast` keeps both in `crash_forecast.parquet`.
     Only a true mark counts (the boolean, or the text "true" in any case);
     anything else, or no column, is not unusual. A missing background is
     kept as missing, not zero.
  2. The maps draw the marked corners within the streets as their own layer,
     "Unusually many crashes", off at first, with its checkbox beside
     Recorded crashes and hidden on a map with no such corners. Each corner
     is a ring, larger with `expected_bike_crashes - background_bike_crashes`,
     and they reach the page in that order, largest first.
  3. A corner's pop-up gives its streets and one sentence: the crashes
     recorded, the forecast's years when known, and what a corner like it
     would usually have ("about 0.2", or "fewer than 0.1" below 0.05). It
     says the records cannot tell a corner that leads to crashes from one
     with more riders, that the layer is not used in the routes or lists, and
     links how the corners are picked. The key says the same in short.
  4. The maps apply no rule of their own. A forecast without the mark has no
     such layer. A run whose `crash_forecast.parquet` was written before the
     mark was read has none either, and its maps still build.
  5. The layer is a crash layer like the other two: it changes no route or
     list; a site export leaves it out unless the study sets
     `site.crash_layers`; when kept, `site.json` names it `"unusual"` in
     `crash_layers` and its credit joins the credits of the maps and of
     `site.json`, before the two record sources.
  6. A link to a view carries the layer as `unusual`; Layer help lists it;
     the printed line names it.
- Changed areas and affected producers and consumers:
  - `src/walkbike_routes/layers.py`: `crash_forecast` reads and keeps the two
    columns. The parquet is a drawn-only file for keep-routes
    (`DRAWN_FILES`), so a forecast that gains the mark does not work the
    routes out again; nothing there changed.
  - `src/walkbike_routes/report/map.py`: `unusual_points`, the `unusual` key
    in the page data and in `NO_CRASH_LAYERS`, and `crash_credits`.
  - `src/walkbike_routes/report/text.py`: `UNUSUAL_DOC`, a credit, a map link.
  - `src/walkbike_routes/report/map.html`: checkbox, pane, layer, key, link
    name, printed line.
  - `src/walkbike_routes/report/site_export.py`: a comment only; the list of
    layers comes from `crash_credits`.
  - Consumers: a site that reads `site.json` may now meet `"unusual"` in
    `crash_layers`; `docs/site-export.md` says a reader should pass over a
    name it does not know. The site that publishes these maps has been told.
  - Docs: `README.md`, `docs/using-the-maps.md`, `docs/site-export.md`.
- Pattern inventory (class-level fixes): every place that lists the crash
  layers at the base, and how each is handled: `NO_CRASH_LAYERS`,
  `_crash_layers`, `crash_credits` (all extended); `CRASH_CREDITS`,
  `MAP_DOCS` (extended); in `map.html` the checkboxes, `LAYER_BOX`, the
  panes, `draw`, the key, the change listeners and `filters` (all
  extended); Layer help reads the checkboxes' notes, so it needs no entry of
  its own; `tests/test_report.py`'s list of links that are not methods pages
  (extended).
- Verification:

  | Command | Revision | Result | Skips | Run by |
  | --- | --- | --- | --- | --- |
  | `make check` | `36b8b63` | lint, format and mypy pass; 1241 tests pass | none | implementer |
  | `uv run pytest -q tests/test_crash_forecast.py tests/test_map_page.py -k "unusual or marked or mark"` with the base's `src/` | tests of `36b8b63` | 7 fail, as below | none | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | A marked corner inside the streets is drawn, with its count, usual figure and extra | `test_the_marked_corners_are_drawn_as_their_own_layer` | caught (fails on base) | also the doc link and the credit order |
  | A marked corner outside the streets is left out | same test | caught | the far corner is marked in the made-up file |
  | No `unusual` column: no layer, no credit | `test_a_forecast_without_the_mark_has_no_such_layer` | caught (fails on base: no `unusual` key) | |
  | A parquet from before the mark: no layer, maps still build | `test_a_run_from_before_the_mark_was_read_has_no_such_layer` | caught (fails on base) | |
  | Only a true mark counts; a missing background stays missing | `test_only_a_plain_true_marks_a_corner` | caught (fails on base) | true, "true", "TRUE" count; false, "no", null and 1.0 do not |
  | Export without the opt-in drops the layer; with it keeps it, names it and credits it | `test_the_marked_corners_are_exported_only_when_the_study_allows_it` | caught (fails on base) | |
  | Checkbox off at first, shown only with corners; layer, key, pop-up wording, ring size, link name, Layer help, removal | `test_the_unusual_corners_layer_toggles_with_a_key_and_popups` | caught (fails on base) | headless Chrome |
  | A usual figure under 0.05 reads "fewer than 0.1" | same test | caught | |
  | A map with no such corners hides the checkbox | `test_a_map_without_unusual_corners_hides_their_box` | caught (fails on base) | |
  | A missing usual figure leaves the comparison out of the sentence | none | not exercised | `usually(null)` returns an empty string; the author's files give the figure for every marked corner |

- Settled decisions (do not re-report):
  - The rule for which corners are unusual stays with the forecast's author.
    The maps neither copy its thresholds nor fall back to a rule of their
    own (the user's decision).
  - The layer is not used in the routes or the ranked lists, like the other
    crash layers.
  - It is one checkbox beside Recorded crashes, not a mark inside the Crash
    forecast layer, which sits under More options.
  - The property name `unusual` has been proposed to the forecast's author
    and may change before any real file carries it; a rename would be a
    follow-up of one string and its tests.
- Known limitations and out of scope:
  - No real forecast file carries the mark yet, so the layer has been seen
    only with made-up corners in the demo town.
  - The guide (`docs/using-the-maps.md`) describes the layer in words; it
    has no picture of it, because the demo town has no crash data.
  - The corners are bike crashes only, on walking maps too; the checkbox's
    note, the key and the pop-up say "bike".

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

Status is one of: open, fixed, deliberately unchanged, deferred, withdrawn.
Each non-blocking finding names its recommended home. A deferred finding
names its issue number; it is not deferred until it has one.
