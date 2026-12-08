# Review: map-phone-fixes

## Current state

- Status: accepted at `37b8d37` (map-phone-fixes-2, round 2)
- Next action: push, merge when green (the user said "Merge when green")
- Review target: `5e8166b` -> `759c806` (round 2 checks `7a6972b` -> `759c806`)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-phone-fixes-2`, round 2 of at most 2. The user authorized this loop ("Do the new loop if you need to").
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer-2` (Codex)
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08 23:50`

## Handoff, round 1

- Tier: Standard. It changes the phone layout of every route map.
- Source: two issues from the bike-safety-ca visual QA, which Geoff
  approved for an upstream fix: geoff-davis/bike-safety-ca#194 and #196.
  No merge, publish or export without Geoff's word.
- Acceptance criteria:
  1. bsc#194. On a phone (760 px or narrower), every control in the
     route map's bar is visible without scrolling. The bar no longer
     scrolls sideways (`overflow-x` visible), and every control lies
     within the screen.
     - Row 1: the destination menu (it takes the width left and cuts a
       long name with an ellipsis), the trip length, then Filters.
     - Row 2: Walking / Cycling / Driving, stretched across the screen.
     - This uses `#pick{display:contents}` and `order`; the DOM order is
       unchanged.
  2. bsc#196, figure:
     - In `.fig`, `b` has `min-width:3.2em`. That replaces flexbox's
       automatic minimum, so a number wider than 3.2em was squeezed and
       its digits spilled into the label.
     - `b` now has `flex:none; white-space:nowrap`, so the number keeps
       its full width. The 10 px gap stays at any length, and short
       numbers still line up.
  3. bsc#196, layers:
     - On a phone, Leaflet's collapsed base-map switch (`collapsed:
       NARROW`) showed the stock layers icon beside the map's own Layers
       button.
     - The toggle now reads "Base map": `textContent`, `aria-label`, and a
       title naming both choices. It is styled like Layers: 44 px, weight
       600, `--fg` colour, no icon.
- Changed areas:
  - `src/walkbike_routes/report/map.html`: CSS for `.fig b`, the phone
    `#bar` block and `.leaflet-control-layers-toggle`; the JS line that
    adds the base-map control.
  - `tests/test_map_page.py`:
    - The `PHONE` exercise: "one row of controls" becomes "at most two
      rows, Filters beside the destination, every control whole on the
      screen, the bar does not scroll". The map-top limit goes from 18%
      to 22% of the frame's height. Two rows with 44 px touch targets put
      the map at 142 px in a 700 px frame.
    - New: `test_a_long_figure_has_room_and_the_base_map_button_says_so`,
      at 390 and 1280. It sets the first figure to `1,217,440` with the
      long label, measures the drawn digits with a Range, and requires
      9 px or more before the label and no overflow of the number's box.
      At 390 it checks the base-map toggle's text, label and height. The
      page gets a `file:///nowhere` tile URL, as other tests do, so the
      control exists without the internet.
- Verification:
  - `scripts/fails_on_base.sh origin/main` on both tests: "passes on the
    working tree, fails on origin/main", exit 0. On the base:
    - the phone test fails with "modewrap is past the screen's edge";
    - the figure test fails at 1280 ("runs into its words: -7.95 px")
      and at 390 ("4.66 px", plus "the base map's button: " with no
      text).
  - A demo-town page built online, with a long destination name, at
    390 px in a frame: two rows as described, "Base map" beside
    "Layers". Inspected by eye, not committed; the screenshot is of the
    made-up demo town.
  - `make check`: 1429 passed.
- Condition inventory:

  | Condition | Test | Status |
  | --- | --- | --- |
  | controls past the screen's edge at 320 and 390 | `PHONE` loop over row and segment buttons | caught on base |
  | more than two rows | `PHONE` row count | caught |
  | the bar scrolls | `PHONE` overflowX | caught |
  | long figure squeezed, desktop and phone | new test, Range gap | caught on base |
  | base-map toggle unlabeled on a phone | new test | caught on base |

- Settled decisions (do not re-report):
  - Wrapping into two rows, rather than an edge cue or folding controls
    away, is one of the options the issue lists; it keeps every control
    one tap away.
  - On a phone the visual order (destination, trip length, Filters,
    modes) differs from the tab order (destination, modes, trip length,
    then Filters). The rows are short and read in a sensible order.
- Known limitations:
  - The map starts about 50 px lower on a phone than it did with one
    row.
  - Real pages are not in the tests; the demo town stands in, with a
    long name put in by the test.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Reviewer verdict, round 1

- Loop `map-phone-fixes-1`, round 1 (Standard).
- Target `5e8166b..7a6972b` on `map-phone-fixes`.
  - Base `5e8166bb9c600055f27bd7317b00d57707698d08`.
  - Head `7a6972b0dd43cdb1abce3ab89cf1cada88c5247a`.
- **Changes required** at `7a6972b0dd43cdb1abce3ab89cf1cada88c5247a`.
- The four headless Chrome regression cases failed on the base and passed
  on the head. The phone bar fits at 320 and 390 px. The long figure retains
  its gap at 390 and 1,280 px, and the 44 px Base map button opens both
  Built-in streets and OpenStreetMap.
- `uv sync --locked --offline` and `git diff --check` passed. On Python
  3.15.2, `make check` passed all 1,429 tests and `make validation-check`
  passed all 58 tests.

### MPF-1 — The destination select still truncates names with room to spare

Low, blocking, open. `src/walkbike_routes/report/map.html:129` and
`src/walkbike_routes/report/map.html:37`.

At 760 px, on the joint demo map, select the long synthetic school name
used by the phone test. Chrome measures 555 px for `#destwrap`, 224 px
for `#dest`, and about 394 px for the name. The global `max-width:16em`
still caps the select, leaving 331 px unused before the next control.
The name would fit in the available space. The same probe at 600 px
measures a 395 px wrapper and the same 224 px select. The base also
measures 224 px for the select, as part of its single scrolling row.
Criterion 1 assigns the remaining first-row width to the destination
menu so long names are cut only when the available space calls for it.

## Handoff, round 2

- Target: `7a6972b` -> `759c806`; `759c806` also records the round 1 verdict.
- MPF-1: the global `select{max-width:16em}` (224 px) capped `#dest`.
  The phone rule now reads `#dest{width:100%;max-width:none;...}`.
- Test: `test_the_map_fits_a_phone_and_opens_on_the_map` now runs at 320,
  390 and 760. `PHONE` adds a check that the destination menu is within
  2 px of its wrapper's width.
- Evidence:
  - `scripts/fails_on_base.sh 7a6972b` on that test: "passes on the
    working tree, fails on" the base, exit 0. The 760 case on the base
    fails with "the destination menu is narrower than its place: 224 of
    555.390625", your reproduction.
  - `make check`: passed.

| ID | Severity | Blocking | Status | Test |
| --- | --- | --- | --- | --- |
| MPF-1 | | yes | fixed in `759c806` | phone test at 760 |

## Reviewer verdict, round 2

- Loop `map-phone-fixes-1`, round 2 (Standard).
- Target `7a6972b..759c806` on `map-phone-fixes`.
  - Base `7a6972b0dd43cdb1abce3ab89cf1cada88c5247a`.
  - Head `759c806876a4ebcac22a819621486c292432d2d9`.
- **Accepted** at `759c806876a4ebcac22a819621486c292432d2d9` with no open findings.
- MPF-1 verified fixed. The same Chrome regression test passed at 320 and
  390 px on both revisions. At 760 px it measured a 224 px select in a
  555 px wrapper on `7a6972b` and passed on `759c806`.
- In a separate layout probe the select filled its 395 px and 555 px
  wrappers at 600 and 760 px. At 761 px both revisions used the 224 px
  desktop cap.
- `uv sync --locked --offline`, `git diff --check`, and `make validation-check`
  passed on Python 3.15.2, with 58 validation tests passing. The first
  full run received SIGTERM. A fresh eight-worker `make check` rerun passed
  all 1,430 tests.

## Handoff, loop map-phone-fixes-2, round 1

- Target: `759c806` -> `5b9fd0d`. Between them:
  - the record commit;
  - a merge of `origin/main` (`633e3a1`, #150 guide-sync), with no
    conflicts;
  - a docs commit, exempt (`docs/**`): the guide's phone section and its
    retaken demo-town phone picture.

  Please review `5b9fd0d` itself.
- Why: PR #151's CI failed
  `test_a_phone_turned_on_its_side_keeps_the_open_popup_clear_of_the_sheet[sizes2]`
  (1280×800 to 390×700, with a pop-up open right of the centre): "the
  pop-up's close button is covered".
  - It passed locally. With `--font` starting with "DejaVu Sans", as on
    CI, it reproduced: the close button at (361, 187) was under
    `.leaflet-control-zoom`, with the map's top at 142.
  - The second row of controls moved the map down. `refit` kept a pop-up
    only below the map's top edge.
- Fix, in `refit`: on a phone, when the pop-up's right edge passes the
  left of `.leaflet-top.leaflet-right`, its top bound is that block's
  bottom + 5 rather than the map's top + 5. The comment above the
  phone-arrangement code now says two rows.
- Evidence:
  - With the DejaVu override (temporary, not committed), the three
    `turned_on_its_side` cases passed. The 18 phone, side, narrow,
    crosses, long-figure and popup tests also passed.
  - Without it: `make check` passed (1430 tests).
- Known limitation: there is no new test. The existing `[sizes2]` case
  fails without the fix only with CI's font.

## Reviewer verdict, loop map-phone-fixes-2, round 1

- Loop `map-phone-fixes-2`, round 1 (Standard).
- Target `759c806..5b9fd0d` on `map-phone-fixes`, with the code review focused
  on `5b9fd0d` against its immediate parent `bbe2a84`.
  - Base `759c806876a4ebcac22a819621486c292432d2d9`.
  - Head `5b9fd0d34a8fe7c33c42774030df3e69d8b20d2c`.
- **Changes required** at `5b9fd0d34a8fe7c33c42774030df3e69d8b20d2c`.
  The CI case is fixed locally. MPF-2 blocks acceptance.
- With DejaVu Sans, the existing 1,280×800 to 390×700 rotation case
  reproduced the covered close button on `bbe2a84`. All three existing
  rotation cases passed on `5b9fd0d`. Hosted CI evidence is for `bbe2a84`.
  [PR #151](https://github.com/geoff-davis/walkbike-routes/pull/151)
  [Failing test job](https://github.com/geoff-davis/walkbike-routes/actions/runs/48178389780/job/147874442089)
- `uv sync --locked --offline` and `git diff --check` passed. On Python
  3.15.2, `make check` passed all 1,430 tests and `make validation-check`
  passed all 58 tests.

### MPF-2 — Moving a taller popup below the controls can put its content under the sheet

Medium, blocking, open. `src/walkbike_routes/report/map.html:903`.

Use the existing rotation exercise on the synthetic joint map with
DejaVu Sans and the Base map control enabled by a local dummy tile URL.
Add a “From each destination” breakdown for 12 named synthetic schools
using `text.from_each`. Open the danger popup right of center at
1,280×800 and narrow the frame to 320×568.

On `bbe2a84` the close button is reachable and the popup ends at y=535,
above the sheet at y=540. On `5b9fd0d` the close button remains reachable,
but the popup starts just below the toolbar at y=257 and ends at y=593.
Its content box ends at y=579, leaving 39 px of the content box behind
the sheet at y=540. The new top bound takes precedence over the bottom
bound when the current popup height cannot satisfy both. The resize must
keep the close button reachable and the popup content above the sheet.

## Handoff, loop map-phone-fixes-2, round 2

- Target: `5b9fd0d` -> `37b8d37`; `37b8d37` also records your round 1 verdict.
- MPF-2: in `refit`, on a phone, when the pop-up is taller than the room
  between `top` (under the top-right controls where they meet) and `low`
  (above the peek), it is given `options.maxHeight` = its content height
  less the overflow (at least 60), updated and measured again. The own
  `maxHeight` is deleted at the start of each `refit`, so it falls back
  to `popupWidth`'s value when there is room again. `autoPan` is now
  restored after that update.
- Test: `test_a_tall_popup_narrowed_to_a_phone_keeps_clear_of_the_buttons_and_the_sheet`
  - Setup: a 30-line pop-up, Base map shown (dummy tile URL), narrowed
    from 1280x800 to 320x568.
  - It reuses `ROTATE`'s checks and adds two: the pop-up's content box
    must end above the sheet, and the Base map button must exist.
- Evidence:
  - `scripts/fails_on_base.sh 5b9fd0d` on the new test: "passes on the
    working tree, fails on 5b9fd0d" ("the sheet covers 39 px of the
    pop-up's contents"), with the default fonts.
  - With a temporary DejaVu Sans override, 19 phone, side, narrow,
    crosses, long-figure and popup tests passed.
  - `make check`: passed.

| ID | Severity | Blocking | Status | Test |
| --- | --- | --- | --- | --- |
| MPF-2 | medium | yes | fixed in `37b8d37` | new tall pop-up test |

## Reviewer verdict, loop map-phone-fixes-2, round 2

- **Accepted** for loop `map-phone-fixes-2`, round 2 (Standard). MPF-2 is closed.
- Exact target on `map-phone-fixes`:
  `5b9fd0d34a8fe7c33c42774030df3e69d8b20d2c..37b8d379a2f2687402c0d9f92b023b315ece899a`.
- The new Chrome regression test failed on `5b9fd0d`, with 39 px of the
  content box behind the sheet, and passed on `37b8d37`. The independent
  joint-map probe at 320×568 confirmed the popup ended 5 px above the
  sheet, the close button was reachable and the content scrolled.
  The content box expanded from 250 px to 378 px on widening.
- The original DejaVu Sans close-button case passed on both revisions.
  At 568×320 with the synthetic 48 px site bar, the sheet still covered
  the bottom 45 px of the content box on both revisions.
- `uv sync --locked --offline` and `git diff --check` passed. On Python
  3.15.2, `make check` passed all 1,431 tests and `make validation-check`
  passed all 58 tests. Hosted CI for this target is pending.
