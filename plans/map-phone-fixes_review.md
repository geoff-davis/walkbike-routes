# Review: map-phone-fixes

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `5e8166b` -> `7a6972b`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-phone-fixes-1`, round 1 of at most 2
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08 23:12`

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
