# Review: unusual-corners

## Current state

- Status: complete, accepted at `6c2ea29`
- Next action: none
- Review target: `f2dbf6f` -> `6c2ea29`
- Open findings: none. UC-1 was verified in loop `unusual-corners-2`, UC-2
  and UC-3 in loop `unusual-corners-1`, UC-4 in loop `unusual-corners-4`
- Decisions needed from the user: none

## Loop

- Loop ID and round: `unusual-corners-4`, round 1 of 1 (Small tier). Loop
  `unusual-corners-3` ended after its one round with changes requested
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-05 00:19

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
| UC-1 | P1 | yes | `layers.py`, `crash_forecast` | fixed, verified in loop 2 | `07ae46a`, then `09d4f65` for a table's nullable Boolean and a byte order mark; `test_only_a_true_marks_a_corner_whatever_the_other_corners_say`, `test_a_true_beside_a_corner_without_a_mark_reaches_the_map`, `test_a_true_in_a_table_is_a_mark_beside_a_corner_with_none`, `test_a_true_in_a_table_beside_a_corner_with_none_reaches_the_map`, `test_a_geojson_that_starts_with_a_byte_order_mark_keeps_its_marks` |
| UC-2 | P2 | yes | `report/map.py`, `unusual_points` | fixed, verified in round 2 | `07ae46a`; `test_the_usual_figure_reaches_the_page_as_it_was_given`, `test_the_popup_turns_at_the_usual_figure_as_given` |
| UC-3 | P2 | yes | `report/map.html`, the layer's checkbox | fixed, verified in round 2 | `07ae46a`; `test_a_phone_keeps_both_crash_layers_on_one_row` at 320 and 390 px |
| UC-4 | P2 | yes | `tests/test_map_page.py`, `BESIDE` | fixed, verified in loop 4 | `6c2ea29`; `test_a_phone_keeps_both_crash_layers_on_one_row` keeps the draft notice |

Status is one of: open, fixed, deliberately unchanged, deferred, withdrawn.
Each non-blocking finding names its recommended home. A deferred finding
names its issue number; it is not deferred until it has one.

## Reviewer verdict, loop unusual-corners-1, round 1

- Loop `unusual-corners-1`, round 1. Standard tier, unchanged.
- Target `f2dbf6f15b452bcab6e9cf27f4fa80a25898cfe8` to
  `36b8b63928f3921bba0f0806439be7f1ae417c44`.
- **Changes requested.** UC-1 and UC-2 block the new layer's
  acceptance criteria. UC-3 is a phone-layout regression.

### UC-1. An omitted mark can erase another corner's valid mark

- P1, blocking. `src/walkbike_routes/layers.py:343` and `:356`.
- Use a GeoJSON with Boolean `true` on a marked corner and omit
  `unusual` on another corner. The Boolean column with a missing
  value was returned by GeoPandas as numbers and missing values.
  The new predicate then rejected the valid mark along with the
  unmarked row. This defeats criteria 1 and 2.
- The same raw GeoJSON probe on base and target produced
  `[1.0, 0.0, NaN]` when the marks in the file were `true`,
  `false` and `null`. The base does not implement this layer.
  The target wrote `[false, false, false]` to the forecast layer.
  In a second end-to-end probe, a two-corner file with one
  `true` and one omitted mark produced two forecast points and
  zero unusual points in the target's map. A literal numeric
  `1` in the same file also collided with the Boolean during
  reading, so accepting the coerced number would admit a value
  the contract excludes.
- Preserve the per-feature Boolean or text distinction before
  filtering. Use a hand-authored input in the regression test so
  a writer cannot normalize the values before the reader sees them.

### UC-2. Rounding can put a background value in the wrong popup category

- P2, blocking. `src/walkbike_routes/report/map.py:443` and
  `src/walkbike_routes/report/map.html:291`.
- A marked row with `background_bike_crashes: 0.0499` should say
  “fewer than 0.1” under criterion 3. The target rounds it to
  `0.05` in the page data and Chromium displays “about 0.1.”
  A second row with an exact value of `0.05` displays the same
  sentence. The base had no unusual-corner popup in the same probe.
- Apply the cutoff with the input precision intact, and exercise
  values immediately below and at `0.05` through the generated map.

### UC-3. The added checkbox pushes the map below its opening position limit

- P2, blocking. `src/walkbike_routes/report/map.html:106` in the
  wrapping layer controls. The existing phone contract is enforced
  in `tests/test_map_page.py:843`.
- Generated the same two-destination place study on both revisions
  with invented streets, a marked forecast and a recorded crash.
  With the crash layers off and help closed, the 320 × 700 Chromium frame
  placed the map 262 px down on the base and 292 px down on the
  target. The added checkbox wraps the controls onto another row,
  taking the target past the existing 280 px limit. At 390 px
  both revisions were within the limit.
- Keep both crash-layer controls available beside each other and
  preserve the opening map position. Exercise the 320 px layout
  with both controls available in the phone test.

### Other verification

- The offline probes used only fabricated forecast and crash points.
  With uniform Boolean marks, the target ordered the corner data by
  excess, kept unknown background absent from the popup, carried
  the layer into the share fragment and print description, and
  included the opted-in layer and credit in the export.
- `uv sync --locked`, `git diff --check f2dbf6f..36b8b63`,
  `make check` (1,241 tests, 95.94% coverage), and
  `make validation-check` (58 tests) passed in the detached target
  snapshot. The suite reported six existing fork deprecation warnings.

## Handoff, round 2

Each finding was reproduced before it was fixed. The fixes are one commit,
`07ae46a`, on top of the round 1 target.

- **UC-1, fixed.** Confirmed: a hand-written GeoJSON with `true`, `false`,
  `null` and a row without the mark reached the table as `1.0, 0.0, NaN`, and
  the reader marked none. `layers._unusual_marks` now reads a GeoJSON's marks
  from the file's own text, feature for feature, before any row is dropped,
  so a `true` is told from a `1` and from nothing. It falls back to the
  table's column when the file is not GeoJSON, or when its features do not
  line up with the table's rows one for one. `_is_mark` accepts a Boolean
  true or the text "true" and nothing else.
  - `test_only_a_true_marks_a_corner_whatever_the_other_corners_say`, three
    hand-written files: true beside false, null and no mark; true beside the
    numbers 1 and 0; and every kind together. The first two fail on
    `36b8b63`; the third passed there, because a column of mixed kinds is
    read as text.
  - `test_a_true_beside_a_corner_without_a_mark_reaches_the_map`: the
    reviewer's second probe, through to the page. Fails on `36b8b63`.
  - `test_a_mark_in_a_table_that_is_not_geojson_is_read_from_its_column`: a
    GeoPackage's Boolean column still marks. Passes on both.
- **UC-2, fixed.** Confirmed: `0.0499` reached the page as `0.05`.
  `unusual_points` now passes the usual figure as given (`_unrounded`), so
  the page's cutoff sees the forecast's own number.
  - `test_the_usual_figure_reaches_the_page_as_it_was_given`: 0.0499 and
    0.049999999999999996 through a generated map; both stay under 0.05.
    Fails on `36b8b63`.
  - `test_the_popup_turns_at_the_usual_figure_as_given`: a generated map
    with usual figures of 0.0499 and exactly 0.05, opened in Chromium: the
    first says "fewer than 0.1", the second "about 0.1". Fails on `36b8b63`.
- **UC-3, fixed.** Confirmed on the demo school map at 320 x 700 with both
  crash layers: the new checkbox took a row of its own and the map opened
  30 px lower than with recorded crashes alone. On a screen up to 760 px
  wide the checkbox is now named "Unusual corners", which fits beside
  Recorded crashes; wider screens keep "Unusually many crashes". Layer help
  gives the full name at every width.
  - `test_a_phone_keeps_both_crash_layers_on_one_row`, at 320 and 390 px, on
    a generated map with both layers: the two checkboxes share a row, the
    short name is the one shown, nothing is wider than the screen, and the
    map opens no more than 8 px lower than with the second checkbox hidden
    (a row is about 30 px; at 390 px the same rows hold other controls and
    differ by 5 px). Fails on `36b8b63` at both widths.
  - `test_a_wide_screen_gives_the_layer_its_full_name`. Fails on `36b8b63`.
- Verification:

  | Command | Revision | Result | Skips | Run by |
  | --- | --- | --- | --- | --- |
  | `make check` | `07ae46a` | lint, format and mypy pass; 1250 tests pass | none | implementer |
  | the tests named above, with the `src/` of `36b8b63` | tests of `07ae46a` | 8 fail, 2 pass, as said under each finding | none | implementer |

- Known limitations and out of scope, added this round:
  - The test does not hold the map with both crash layers to the 280 px
    limit of `tests/test_map_page.py`'s phone test, only to opening where it
    does with recorded crashes alone. On the demo school map at 320 px the
    map opens 294 px down with recorded crashes alone, at the base too: that
    map has more controls than the reviewer's probe study. Not changed here.
  - The forecast's author has since merged the mark under the proposed name
    `unusual`, with a second Boolean, `unusual_very_likely`. This change
    does not read the second one; using it for the pop-up's wording is a
    follow-up.

## Reviewer verdict, loop unusual-corners-1, round 2

- Loop `unusual-corners-1`, round 2. Standard tier, unchanged.
- Target `f2dbf6f15b452bcab6e9cf27f4fa80a25898cfe8` to
  `07ae46aeb16f23bc684e7931579c6d99be306c75`. The fixes were
  compared directly with round 1 target `36b8b63`.
- **Changes requested.** UC-2 and UC-3 are resolved. UC-1 remains
  blocking. This is the final Standard-tier round of this loop.

### UC-1 remains open for nullable Boolean fields

- P1, blocking. `src/walkbike_routes/layers.py:345` and `:388`.
- The target preserves a Boolean `true` beside missing and numeric
  marks in ordinary GeoJSON. The fallback for a GeoPackage still
  reads a nullable Boolean field as numbers. An unrelated null
  can therefore erase a valid mark, contrary to criteria 1 and 2.
- The same generated demo probe ran on the base, round 1 target and
  fixed target. A GeoPackage's three features carried a Boolean
  column with `true`, `false` and `null`. The default read yielded
  `1.0`, `0.0` and `NaN`. On both review targets, the parquet
  stored three false marks and the map showed zero unusual corners.
  Replacing the null with false gave exactly one unusual corner
  on both targets. All three ordinary forecast corners were kept
  in each case. The base did not implement the unusual layer.
- Reading that same GeoPackage with the locked stack's Arrow
  option preserved `true`, `false` and `null`. A GeoJSON with
  a UTF-8 byte order mark also reproduced the lost mark at the
  target. GeoPandas read the features, but the separate text parse
  fell back to the coerced values.
- Preserve marks through the table reader and when a GeoJSON
  starts with a byte order mark. Keep literal numeric markers
  excluded. Add a nullable Boolean fixture covering the generated
  map.

### Verified fixes

- **UC-2.** The generated map retains `0.0499` and `0.05`.
  Chromium displays “fewer than 0.1” for the former and “about
  0.1” for the latter. Round 1 displayed “about 0.1” for both.
  The missing background remained absent from the popup.
- **UC-3.** In the same invented place-study probe, the 320 px
  viewport placed the map 262 px down on the base, 292 px down
  on round 1 and 262 px down at the current target. The two crash
  controls share a row, and the map starts within 280 px at both
  widths. The desktop label and Layer help use the full name.

### Repository checks

- `uv sync --locked`, `git diff --check f2dbf6f..07ae46a`,
  `make check` (1,250 tests, 95.93% coverage), and
  `make validation-check` (58 tests) passed in the detached target
  snapshot. The suite reported six existing fork deprecation warnings.

## After loop unusual-corners-1

The loop's two rounds are used. The finding left open was tested and
answered in `09d4f65`, which no review has seen.

- **UC-1, the rest of it.** Confirmed: a GeoPackage Boolean column holding
  `true`, `false` and nothing is read as `1.0`, `0.0` and a missing value,
  and `07ae46a` marked none of its corners. A GeoJSON starting with a byte
  order mark did the same, because its text was not read and the reader
  fell back to those numbers.
  - A file that is not a GeoJSON now has its `unusual` column read on its
    own with the Arrow reader, which keeps a true, a false and nothing
    apart (`layers._marks_in_column`).
  - A GeoJSON is parsed from its bytes, so a byte order mark is passed
    over (`layers._marks_in_geojson`). When its text is not one document,
    or its features do not line up with the table's rows, the marks come
    from the column read the same way.
  - A number is still not a mark, in either kind of file.
- Tests, each run with the `src/` of `07ae46a` as well:
  - `test_a_true_in_a_table_is_a_mark_beside_a_corner_with_none`: fails
    there.
  - `test_a_true_in_a_table_beside_a_corner_with_none_reaches_the_map`: a
    nullable Boolean GeoPackage through to the generated map; fails there.
  - `test_a_geojson_that_starts_with_a_byte_order_mark_keeps_its_marks`,
    with a true, a numeric 1 and a corner with no mark: fails there.
  - `test_marks_that_are_not_this_tables_rows_are_passed_over`, a file of
    one feature per line: fails there.
  - `test_a_table_marks_only_with_a_true`, four cases (a full Boolean
    column, integers, a number beside nothing, texts): pass on both.
- Verification:

  | Command | Revision | Result | Skips | Run by |
  | --- | --- | --- | --- | --- |
  | `make check` | `09d4f65` | lint, format and mypy pass; 1257 tests pass | none | implementer |
  | `make validation-check` | `09d4f65` | 58 tests pass | none | implementer |

## Handoff, loop unusual-corners-2, round 1

- Tier: Small. One local fix to how a mark is read; it adds, removes and
  loosens no guard. One round.
- Base `07ae46aeb16f23bc684e7931579c6d99be306c75`, head
  `09d4f65ed72d0da31b66f401adf6d8b17f9367d5`. For acceptance the whole change is `f2dbf6f..09d4f65`.
- Acceptance criteria: those of round 1, unchanged. This loop asks whether
  UC-1 is closed: a true mark survives beside a missing value in a table
  that is not a GeoJSON, and in a GeoJSON that starts with a byte order
  mark, while a number is still not a mark.
- Evidence: the section "After loop unusual-corners-1" above, with each new
  test's result on the `src/` of `07ae46a`.
- Settled: UC-2 and UC-3, verified in loop 1, round 2.
- Known limitations: as recorded in "Handoff, round 2".

## Reviewer verdict, loop unusual-corners-2, round 1

- Loop `unusual-corners-2`, round 1. Small tier, unchanged.
- Accepted target `f2dbf6f15b452bcab6e9cf27f4fa80a25898cfe8` to
  `09d4f65ed72d0da31b66f401adf6d8b17f9367d5`. This round
  directly compared `07ae46aeb16f23bc684e7931579c6d99be306c75`
  with the fixed head.
- **Accepted at `09d4f65ed72d0da31b66f401adf6d8b17f9367d5`.**
  UC-1 is resolved. UC-2 and UC-3 were verified in the earlier loop.

### UC-1 verification

The same end-to-end probe ran on the original base, the prior target,
and the fixed target. The inputs used three invented corners within
the demo town. All three ordinary forecast corners were present on
each revision.

| Input | Unusual corners at `07ae46a` | Unusual corners at `09d4f65` |
| --- | --- | --- |
| GeoPackage with Boolean true, false and null | 0 | 1 |
| GeoJSON with a UTF-8 byte order mark, Boolean true, numeric 1 and an omitted mark | 0 | 1 |
| Same GeoJSON without the byte order mark | 1 | 1 |
| GeoPackage with numeric 1, 0 and null | 0 | 0 |
| GeoPackage with text “TrUe”, text “1” and null | 1 | 1 |

For every case with one unusual corner, the forecast parquet and
generated map identified the intended corner. The original base
produced the ordinary forecast and had no unusual layer.

### Repository checks

- `uv sync --locked`, `git diff --check f2dbf6f..09d4f65`,
  `make check` (1,257 tests, 95.92% coverage), and
  `make validation-check` (58 tests) passed in the detached target
  snapshot. The suite reported six existing fork deprecation warnings.

## Handoff, loop unusual-corners-3, round 1

- Tier: Small. One test changed, no source. One round.
- Base `29220992d51e90e98e13f76ca24ef7c293d431c2` (the accepted `09d4f65` plus the review record), head
  `839b4a348a7b3e6a1478c619e54e3117d9038d57`. For the pull request the whole change is `f2dbf6f..839b4a3`.
- Why: on pull request 102 the two test jobs failed, on Python 3.12 and
  3.14, in `test_a_phone_keeps_both_crash_layers_on_one_row[390]` alone:
  "the second crash layer moves the map from 239 to 266 px down". The test
  compared the map's position with and without the second crash layer and
  allowed 8 px. On the runners' fonts the controls wrap one row later at
  390 px. 266 px is inside the 280 px the phone test holds every map to, so
  the layout was within its limit and the test was the fault: it counted
  rows, and rows depend on the fonts. The 320 px case passed there.
- The change, in `tests/test_map_page.py` only: the script `BESIDE` still
  asks that the two crash layers share a row, that the short name is the
  one shown and that nothing is wider than the screen. In place of the
  comparison it takes off the made-up town's warning (a real study has
  none; here it is 86 px deep at 320 px) and asks that the map open within
  the upper 40% of the screen, the limit of
  `test_the_map_fits_a_phone_and_opens_on_the_map`.
- Evidence:
  - Here the map opens 208 px down at 320 px and 173 px at 390 px, against
    a limit of 280 px.
  - With the `src/` of `36b8b63` (the long name only) both cases fail: at
    320 px "the crash layers are on two rows", at 390 px on the short name
    not being there.
  - `make check` at `839b4a3`: lint, format and mypy pass; 1257 tests pass.
- Known limitation: with the warning left on, the made-up town's school map
  opens lower than 280 px at 320 px, with or without the new layer. That
  is as recorded in "Handoff, round 2" and is not changed here.

## Reviewer verdict, loop unusual-corners-3, round 1

- Loop `unusual-corners-3`, round 1. Small tier, unchanged.
- PR target `f2dbf6f15b452bcab6e9cf27f4fa80a25898cfe8` to
  `839b4a348a7b3e6a1478c619e54e3117d9038d57`. This round
  reviewed `29220992d51e90e98e13f76ca24ef7c293d431c2`
  to the target.
- **Changes requested.** UC-4 blocks the test fix. The accepted
  application source is unchanged by this follow-up.

### UC-4. The absolute height check removes a banner that real maps show

- P2, blocking. `tests/test_map_page.py:491` through `:495`.
  The test removes the whole `.warn` element before measuring.
  `src/walkbike_routes/report/map.py:956` renders `DRAFT` on
  every map. Synthetic runs add the made-up-town notice to it.
  The new assertion measures a header that a real study does
  not render.
- The same Chromium probe on base and target reproduced the
  reported CI result at 390 px by selecting DejaVu Sans. The old
  relative check failed on 239 to 266 px even though the
  two crash controls shared a row. With the production draft
  banner and without the synthetic notice, the map opened at
  250 px. This confirms that an absolute 280 px check with
  the production banner would accept that layout.
- At 320 px with the default font, the map started at 262 px
  with the production banner and 208 px with the whole banner
  removed. In a separate sensitivity probe, adding 30 px of
  header height left both crash controls on one row. It
  moved the production opening position to 292 px, while the
  new test passed at 238 px. The height check therefore misses
  a one-row regression elsewhere in the header.
- Keep the production draft banner when measuring. Remove only
  the synthetic notice or render the fixture with the warning
  a real study would have. Keep the absolute limit and the
  checkbox and width assertions.

### Repository checks

- `uv sync --locked`, `git diff --check f2dbf6f..839b4a3`,
  `make check` (1,257 tests, 95.92% coverage), and
  `make validation-check` (58 tests) passed in the detached target
  snapshot. The suite reported six existing fork deprecation warnings.

## After loop unusual-corners-3

The loop's one round is used. UC-4 was tested and answered in `6c2ea29`,
which no review has seen.

- **UC-4, fixed.** Confirmed: `map.py` writes the draft notice on every
  map and adds the made-up town's sentence before it on a synthetic run;
  `839b4a3` took the whole notice off. The test now replaces the notice
  with the draft notice alone, as a real study's map has it, checks in the
  page that a notice is there and is not the made-up town's, and measures
  with it in place. The absolute limit and the checks on the two
  checkboxes and the page's width are kept.
- Evidence, with both crash layers, limit 280 px:

  | Font | 320 px | 390 px |
  | --- | --- | --- |
  | this machine's default (Noto Sans) | 262 px | 212 px |
  | DejaVu Sans, which gave the CI failure | 262 px | 250 px |

- With the `src/` of `36b8b63` both cases still fail: at 320 px "the crash
  layers are on two rows", at 390 px on the short name not being there.
- `make check` at `6c2ea29`: lint, format and mypy pass; 1257 tests pass.
- Not covered: a regression of one row elsewhere in the header that keeps
  the map within 280 px. At 320 px the margin is 18 px, less than a row,
  so a row added there fails the test.

## Handoff, loop unusual-corners-4, round 1

- Tier: Small. One test changed, no source. One round.
- Base `839b4a348a7b3e6a1478c619e54e3117d9038d57`, head `6c2ea292aef09abbd75c2eec01e19e5d644b3cf7`. For the pull request the whole change is
  `f2dbf6f..6c2ea29`.
- This loop asks whether UC-4 is closed: the phone test measures under the
  draft notice a real study's map has, keeps the absolute limit, and keeps
  the checks on the two checkboxes and the page's width.
- Evidence: the section "After loop unusual-corners-3" above.

## Reviewer verdict, loop unusual-corners-4, round 1

- Loop `unusual-corners-4`, round 1. Small tier, unchanged.
- PR target `f2dbf6f15b452bcab6e9cf27f4fa80a25898cfe8` to
  `6c2ea292aef09abbd75c2eec01e19e5d644b3cf7`. This round compared
  `839b4a348a7b3e6a1478c619e54e3117d9038d57` with the fixed head.
- **Accepted at `6c2ea292aef09abbd75c2eec01e19e5d644b3cf7`.**
  UC-4 is resolved.

### UC-4 verification

The same Chromium probe ran the committed phone test on both
revisions. The fixed test preserved the complete draft notice
that the map renderer emits for a real study and omitted the
synthetic prefix. It kept the checkbox, short label, width, and
280 px opening-position checks.

| Phone probe | Previous test `839b4a3` | Fixed test `6c2ea29` |
| --- | --- | --- |
| 320 px, default font | Passed at 208 px | Passed at 262 px |
| 390 px, DejaVu Sans | Passed at 196 px | Passed at 250 px |
| 320 px, default font, 30 px of extra header height | Passed at 238 px | Failed at 292 px |

The extra height was applied to the generated test page in the
probe. The two crash controls remained on the same row in all
cases, so the final failure came from the intended opening-position
assertion.

### Repository checks

- `uv sync --locked`, `git diff --check f2dbf6f..6c2ea29`,
  `make check` (1,257 tests, 95.92% coverage), and
  `make validation-check` (58 tests) passed in the detached target
  snapshot. The suite reported six existing fork deprecation warnings.
