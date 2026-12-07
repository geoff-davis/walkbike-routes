# Review: map-layout (slice B of #122)

## Current state

- Status: complete: accepted at `ecda2c9a1320b4d2d735d4d8cfbeb9fe709cfb6e` (loop `map-layout-2`, round 2)
- Next action: merge PR #127 when CI is green (the user asked)
- Review target: `7391643` -> `ecda2c9a1320b4d2d735d4d8cfbeb9fe709cfb6e`
- Open findings: none; ML-10 deferred to #126
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-layout-2`, round 2 of at most 3. The user started
  this loop after `map-layout-1` used its three rounds.
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-07T19:43Z
- Previous loop: `map-layout-1`, three rounds, ended with ML-7 and ML-8
  open; its record follows unchanged.

## Handoff, round 1

- Tier: Standard (new page layout and new behaviour in the map template; no
  guard added, removed or loosened; nothing in routing or scoring changes).
- Intended behavior and acceptance criteria. On a screen wider than 760 px:
  1. One row of controls at 1280 px and wider, in this order: destination
     menu, Walking / Cycling switch, Longest trip menu, More options, "How to
     use this map", then Copy link and Print at the right. More options opens
     under its button, over the map, and closes on a second click, a click
     elsewhere or Escape.
  2. The draft notice (`text.DRAFT`, after `text.SYNTHETIC` on the demo) is a
     badge beside the title, not a band.
  3. The layers are a panel on the map, top right, 280 px wide: only the
     layers the page has, then "Layer help".
  4. The key is open by default, bottom left, at most 250 px wide, and never
     covers the background switch, the scale bar, the credits, the zoom
     buttons or the Layers panel, in a small window too.
  5. Side panel: title, three tiles (priority places, streets, crossings),
     the figures on who can get there, one paragraph, the disclosures (The N
     destinations, Model details, How this map is made, Sources), then the
     lists. With "Where routes meet traffic danger" off, the first five
     priority places and a button that turns the layer on to list them all.
  6. Travel time is sand (`#dccfae` up to the first band, `#ece5d3` the
     second, paler after), opaque over the built-in streets, under
     everything; local streets and paths inside a band are white.
  7. One font stack everywhere, and one `@font-face` rule that links
     `/fonts/public-sans-latin.woff2`; no font data in the page.
  8. Street names never read upside down.
  9. The map takes at least 85% of the window's height at 1280 x 800.
  - A phone (760 px and narrower) keeps the arrangement it had: the script
    puts the controls back in their old order and groups there.
- Changed areas and affected producers and consumers:
  - `src/walkbike_routes/report/map.html`: styles, page markup, and the
    script (mode switch, `showMore`, `fit`, `whiten`, `upright`, `tiles`,
    `panel`, `legend`, the phone rearrangement).
  - `tests/test_map_page.py`: three new tests; older ones updated where the
    order or wording changed (`_result` and `_dump` take a window size).
  - `scripts/guide_screenshots.py` and `docs/images/guide/*.png` (demo town
    only), `docs/using-the-maps.md`, `docs/site-export.md`, `README.md`.
  - Consumers: a site that copies the page (bike-safety-ca). The notice is
    now `<span class="warn">` inside `<header>`, and the layer checkboxes
    are outside `<header>` on a wide screen. Ids are unchanged.
- Pattern inventory: every selector that assumed the layers were in the
  header (`header input[type=checkbox]` in tests and the screenshot script,
  `describe()`, the touch-note rule) now names `#layers` too.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `0e73b13eaa4ced5db555f0a3b1553551cf91d741` | 1325 passed | implementer |
  | the three new tests on the base template | `7391643` | all three fail | implementer |
  | `uv run --locked python scripts/guide_screenshots.py` | `0e73b13eaa4ced5db555f0a3b1553551cf91d741` | 18 pictures written | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | One row, in order, at 1280 and 1440 | `test_a_laptop_gets_one_row_...` | caught | fallback font (no Public Sans in the test browser) |
  | Badge beside the title, both sentences | same | caught | |
  | Map at least 85% of the window | same | caught | |
  | Layers panel lists only the page's layers | same | caught | compared with the page's data |
  | Key clears every other control | same, and `test_the_key_clears_...` at 800x600, 900x700, 1024x640 | caught | with a background switch |
  | Sand colours, opaque, white local streets inside bands, draw order | `test_travel_time_is_sand_...` | caught | |
  | `upright` for every half degree; drawn names | same | caught | |
  | Tiles, one paragraph, disclosures, top list and its button | same, on a destination's map and the joint map | caught | |
  | More options does not move the map, closes on an outside click | `test_a_wide_screen_opens_with_the_settings_closed` | caught | |
  | Phone arrangement unchanged | the existing 320 and 390 px tests | caught | |
  | Escape closes More options | none | not exercised | |
  | Bands drawn over OpenStreetMap tiles stay see-through | none | not exercised | `fillOpacity` .6 there, as before |

- Settled decisions (do not re-report):
  - Travel time is in the Layers panel (the spec's list leaves it out, but
    the page has the layer); Model agreement and Car overlap stay under More
    options.
  - Only local streets and paths turn white inside a band; busier streets
    keep their grey, as the reference picture shows.
  - A name within 5 degrees of straight up reads upward whichever way the
    street leans (up to 5 degrees past upright), so names along one street
    agree.
  - The title banner above the map is gone from the screen (the side
    panel has the title); it still prints.
  - With more than three destinations the key has one "Destination" entry;
    the side panel lists the names.
  - "Copy link to this view" is now "Copy link", "Print this view" is
    "Print", and "Longest trip counted" is "Longest trip" on its menu.
  - The danger layer's restyle, the phone redesign, the print view and the
    background switch's restyle are later slices.
- Known limitations and out of scope:
  - Below 1280 px the row of controls wraps to two rows.
  - Layer help still opens as a block under the controls, which moves the
    map down while it is open.
  - Slice A's spacing (one name per 320 px) already limits a repeated name;
    no change here.
  - bike-safety-ca must serve the font file and may need to adjust how it
    copies the page; nothing is published by this change.

## Reviewer verdict, loop map-layout-1, round 1

Target `739164359d7f495faf1ed5e85aa35c025b550231` to
`0e73b13eaa4ced5db555f0a3b1553551cf91d741` (Standard). Changes requested.

### ML-1 (Medium, blocking)

`src/walkbike_routes/report/map.html:626` picks streets whenever the run has
any priority streets and then filters out every crossing before taking the
first five. On the demo school map at 1,280 × 800, the tiles showed six
priority places, one street and five crossings. With traffic danger off,
the preview showed only the street. The All button correctly enabled the
layer. The requested preview should show five priority places from the
available streets and crossings.

### ML-2 (Medium, blocking)

`src/walkbike_routes/report/map.html:290` tests the breakpoint once and
reparents the controls only at startup. In Chrome, resizing the same map
from 1,280 to 390 px left Layers on the map, the key at the left, and Longest
trip and Print outside More options. Resizing a page loaded at 390 px to
1,280 px left Layers in the header, the key on the right, and those two
controls in More options. Loading directly at either size gave the intended
layout. Apply the arrangement when the viewport crosses 760 px as well.

### ML-3 (Medium, blocking)

`src/walkbike_routes/report/map.html:299` closes More options on a bubbling
document click. Clicking Leaflet's zoom-in button from outside the menu
left the menu open. Clicking the side panel or the Trips
checkbox closed it, and Escape closed it and returned focus to More options.
Handle outside clicks that map controls stop from bubbling.

### ML-4 (Low, blocking)

`src/walkbike_routes/report/map.html:703` starts the key closed when the map
is under 420 px high, including desktop widths. At 900 × 490, the demo map
was 310 px high and started with the key closed. Opening it showed a
scrollable key clear of the background switch, zoom, scale, credits and
Layers panel. This desktop viewport has room for the required open default.

### Verification

- Headless Chrome verified opaque travel-time shading over built-in streets
  and 0.6 opacity over a local placeholder for the tile background.
- Four private and exported map payloads matched exactly across base and
  target. `site.json` was byte-identical.
- The guide generator produced all 18 images from the committed demo fixture.
- `make check` passed all 1,325 tests, `make validation-check` passed all 58
  validation tests, and `git diff --check` passed.

## Handoff, round 2

- Target: `0e73b13` -> `679b7e961f43c79dd1f2d4c79cc18d77860f11c4`, one commit answering the four findings.
- ML-1, fixed. The preview takes the priority places of both kinds in turn
  by rank (S1, C1, S2, C2 and so on; a street first at equal rank), up to
  five. Its heading says "Top priorities", or names streets or crossings
  when the five are all one kind. On the demo school map it now shows S1,
  C1, C2, C3 and C4. Test: `test_travel_time_is_sand_...` checks
  min(5, priority places) rows, with both kinds when the run has both.
- ML-2, fixed. The page as written is the wide arrangement. `arrange()`
  puts every control back in its authored parent and order (`AUTHORED`),
  then makes the phone's arrangement if narrow. `onWidth()` runs on the
  media query's change event and on window resize, since headless Chrome
  fires neither in a resized frame and some browsers fire no change event
  there. It moves the Layers panel on or off the map, the key to its corner
  (open on a wide screen, closed on a phone), and the pop-up width, then
  redraws. The panel is held by reference (`LAYERS`), because `$("layers")`
  is null once Leaflet takes it off the page. Test: new
  `test_a_window_that_crosses_the_phone_width_rearranges_the_controls`,
  starting wide and starting narrow, 1280 to 390 to 1280 and the reverse. It
  sends the resize event a browser would, since headless Chrome does not.
- ML-3, fixed. A press caught on its way down (`pointerdown`, capture
  phase) closes More options as well as a bubbling click, so Leaflet's
  controls, which stop clicks bubbling, close it too. Test:
  `test_a_wide_screen_opens_with_the_settings_closed` presses the zoom-in
  button and a Layers checkbox.
- ML-4, fixed. The key starts open on every wide screen; `fit()` keeps it
  within the map. With the key open on a narrow map (under 590 px wide), the
  Layers panel's minimum height is now 64 px, so the two share the height.
  At 900 x 490 the controls wrap to three rows and the map is 300 px high,
  and the panel scrolls. Test: `test_the_key_clears_...` now checks the key
  starts open, and adds 900 x 490.
- Evidence: the updated tests fail on `0e73b13`'s template with "the top
  list: 1 of 6", "the layers are not on the map" / "are on the map", "the
  zoom button left the settings open" and "the key starts closed in a 900 x
  403 window", and pass on `679b7e961f43c79dd1f2d4c79cc18d77860f11c4`. `make check`: 1328 passed.
- Known limitations: the background switch keeps the collapsed setting it
  had at load when the width crosses 760 px (Leaflet sets it at creation).

## Reviewer verdict, loop map-layout-1, round 2

Target `739164359d7f495faf1ed5e85aa35c025b550231` to
`679b7e961f43c79dd1f2d4c79cc18d77860f11c4` (Standard). Changes requested.
Verified the fixes in `0e73b13eaa4ced5db555f0a3b1553551cf91d741` to
`679b7e961f43c79dd1f2d4c79cc18d77860f11c4`.

### ML-5 (Medium, blocking)

`src/walkbike_routes/report/map.html:727` calls `draw()` when the viewport
crosses 760 px. The redraw removes the layer that owns an open priority
popup, and the `popupclose` handler clears the selected place from the
share-link fragment. On the demo school map, select a 15-minute trip limit
and open S1 from the priorities list. In Chrome, resizing from 1,280 to
390 px or from 390 to 1,280 px retained the popup and `S1` in the fragment
on `0e73b13`. On `679b7e9`, both resizes cleared the popup and its fragment
entry while keeping the trip limit and traffic-danger layer selected.
Preserve the open place and its share link when the layout changes.

### ML-6 (Low, non-blocking)

At `src/walkbike_routes/report/map.html:305–306`, the pointer capture fixes
ML-3 for mouse input. With More options open, moving focus to the map's
zoom-out button and pressing Enter still leaves the menu open after zooming
out. Chrome sent a trusted click with no pointer press on both revisions.
Escape closes the menu and returns focus to its button.

### Verification

- ML-1. The preview shows S1, C1, C2, C3 and C4 from six priority places.
  The All button enables the traffic-danger layer.
- ML-2. Actual Chrome viewport changes in both directions moved Layers,
  the key, Longest trip and Print to their expected positions. The selected
  trip limit and layer survived. ML-5 covers the popup regression.
- ML-3. Clicking the zoom-in button with the mouse closes More options
  and zooms in. The previous revision left the menu open.
- ML-4. The key starts open and scrolls clear of the other map controls at
  viewport sizes of 900 × 403, 800 × 485 and 761 × 403, with the background
  switch present and every layer selected.
- `make check` passed all 1,328 tests. `make validation-check` passed all 58
  validation tests.
- `git diff --check` passed for the full target and the round 2 changes.

## Handoff, round 3

- Target: `679b7e9` -> `cf70b7d545b5dec62e2e2a5d8e9f46fb27ca569d`, one commit.
- ML-5, fixed. `onWidth()` no longer calls `draw()`: nothing drawn
  depends on the width (the layers' visibility is set on the elements and
  moves with them; the short names are CSS). It now only rearranges, sizes
  the map and calls `fit()`, so an open pop-up stays open and stays in the
  link. Test: `test_a_window_that_crosses_the_phone_width_...` opens S1
  from the list before resizing, and after each resize checks that a pop-up
  is open and the link's place part is still S1. On `679b7e9` it fails with
  "resized: the open place was lost".
- ML-6, fixed (it was non-blocking). Focus moving onto anything in the map,
  such as a zoom button reached by Tab, closes More options. Focus moving
  within the row of controls does not, so Tab can still go on to Copy link,
  Print and the menu. Test: `test_a_wide_screen_opens_with_the_settings_closed`
  focuses the zoom-out button; on `679b7e9` it fails with "focus on the zoom
  buttons left the settings open".
- `make check`:  passed.

## Reviewer verdict, loop map-layout-1, round 3

Target `739164359d7f495faf1ed5e85aa35c025b550231` to
`cf70b7d545b5dec62e2e2a5d8e9f46fb27ca569d` (Standard, final round).
Changes requested. Reviewed the fixes from
`679b7e961f43c79dd1f2d4c79cc18d77860f11c4`.

### ML-7 (Medium, blocking)

At `src/walkbike_routes/report/map.html:728–730`, `lg.setPosition()`
recreates the Key, and the resize handler leaves its body empty. On the
demo school map with traffic danger enabled, Chrome showed 16 key entries
before resizing and zero after
crossing 760 px in either direction. At 1,280 px the Key was open with
only its heading. At 390 px its body was also empty.
The same resizes on `679b7e9` retained all 16 entries. Refresh the key
when it moves so it continues to explain the map's active layers.

### ML-8 (Low, blocking)

At `src/walkbike_routes/report/map.html:727–730`, resizing moves controls
without refreshing an open Layer help. Open it at 390 px and resize to
1,280 px. Longest trip moves into the main row, but help still says
“Longest trip (under More options)”. Starting wide and resizing narrow
leaves the annotation missing when the control moves into More options.
Both directions gave the correct guidance on `679b7e9`. Keep open help
in sync with the current location of the controls.

### ML-9 (Low, non-blocking)

At `src/walkbike_routes/report/map.html:728–730`, `popupWidth()` changes
the default width without laying out the existing popup again. Open S1
at 1,280 px and resize to 320 px. Chrome measured its box spanning
−21 to 326 px, clipped at both edges. Opening S1 on a fresh 320 px page
gave 5 to 302 px on both revisions. Updating the retained popup restored
those bounds on `cf70b7d` and kept `S1` in the share link.

### Verification

- ML-5. The demo school's S1 popup and its share-link fragment survive
  1,280 to 390 px and 390 to 1,280 px, including the return trips. The
  15-minute limit and traffic-danger layer remain selected.
- ML-6. Moving keyboard focus to zoom-out closes More options, and Enter
  still zooms out. Tab from the More options button to the guide leaves
  the menu open. On `679b7e9` focusing and activating zoom-out kept it open.
- `make check` passed all 1,328 tests. `make validation-check` passed all 58
  validation tests.
- `git diff --check` passed for the full target and the round 3 changes.

## After round 3 (not reviewed)

The loop ended at round 3 with ML-7 and ML-8 blocking and ML-9 non-blocking.
Commit `6ed013d` answers all three; loop `map-layout-2` reviews it.

- ML-7 and ML-8: after a width change, `onWidth()` refills the key
  (`legend()`) and rebuilds an open Layer help (`helpBox()`).
- ML-9: an open pop-up is laid out again (`update()`) at the new default
  width.
- Test: `test_a_window_that_crosses_the_phone_width_...` opens Layer help
  and S1, then after each resize checks the key has entries, the help puts
  Longest trip where it now is, and the pop-up is no wider than the window.
  On `cf70b7d` it fails with "resized: the key is empty". The help and
  pop-up checks come after that one, so they were not seen failing there,
  and at the test's 390 px the pop-up's width does not change, so ML-9 is
  not exercised by it.

## Handoff, loop map-layout-2, round 1

- Tier: Standard.
- Target: `7391643` -> `53fd337975df01242760acc3070c4c17b99f400b`. The change since the last reviewed revision is
  `cf70b7d` -> `6ed013d` (`onWidth()` and one test); `53fd337` and this
  commit only touch this record.
- Acceptance: ML-7 to ML-9 resolved as described under "After round 3",
  with no regression of ML-1 to ML-6 or the slice's criteria.
- Evidence: `make check` at `6ed013d`, 1328 passed. The crossing test fails
  on `cf70b7d` with "resized: the key is empty".
- Verification gaps: the help and pop-up checks were not seen failing on
  `cf70b7d`, because the key check before them stops the test; the 390 px
  frame does not change the pop-up's width, so ML-9 has no test. A probe at
  1280 to 320 px, as in the round 3 repro, would cover it.

## Reviewer verdict, loop map-layout-2, round 1

Target `739164359d7f495faf1ed5e85aa35c025b550231` to
`53fd337975df01242760acc3070c4c17b99f400b` (Standard). Accepted.
Reviewed the code changes from `cf70b7d545b5dec62e2e2a5d8e9f46fb27ca569d`
to `6ed013d0f7ecbae20d78acedccc40ebb8f9b33bf`.

### Verified fixes

- ML-7. The demo school's key retains all 16 entries, including Trips and
  Where routes meet traffic danger, when resizing between 1,280 and 390 px
  in both directions. On `cf70b7d` the key body emptied on crossing the
  breakpoint.
- ML-8. Open Layer help says “Longest trip (under More options)” at 390 px
  and “Longest trip” at 1,280 px after resizing in either direction. On
  `cf70b7d` help kept the wording from the original viewport.
- ML-9. The open S1 popup fits within a 320 px viewport after resizing from
  1,280 px, with and without Layer help open. The popup spans 5–302 px on
  the target and −21–326 px on `cf70b7d`. S1 stays in the share link, and
  the trip limit and traffic-danger layer stay selected on round trips.

### ML-10 (Low, non-blocking)

At `src/walkbike_routes/report/map.html:732`, the new `helpBox()` call
replaces the open Layer help's focused Close button. In Chrome, focus the
button and resize between 1,280 and 390 px in either direction. The target
moves focus to the page body, so Enter no longer closes Layer help until
the reader focuses the button again. On `cf70b7d` the button kept focus
and Enter closed the help.

### Verification

- Chrome retained the responsive control placement and five-place preview.
  Focus on zoom-out still dismisses More options and Enter still zooms out.
- `make check` passed all 1,328 tests. `make validation-check` passed all 58
  validation tests.
- `git diff --check` passed on the full target and on the changes since
  `cf70b7d`.

## Handoff, loop map-layout-2, round 2

- Tier: Small (one CSS rule set; no guard changed).
- Target: `af7907c` -> `ecda2c9a1320b4d2d735d4d8cfbeb9fe709cfb6e`, one commit to `map.html`'s title bar.
- Why: PR #127's CI failed `test_a_laptop_gets_one_row_..._on_the_map[size0]`
  with "the notice is not beside the title" on Python 3.12 and 3.14 (run
  47898803041); 1327 other tests passed. CI's browser falls back to a wider
  font, so the demo's long notice wrapped under the title at 1280 px.
- Fix: `#titlebar` no longer wraps; the title and the badge both shrink
  (`flex:0 1 auto`, title at least 8em), so a long notice wraps inside its
  badge beside the title. A phone is unchanged (its rules set `#titlebar`
  to `display:contents`).
- Evidence: with "DejaVu Sans" put first in `--font` (a local stand-in for
  CI's font), the laptop test fails on `af7907c` at both sizes with the same
  message and passes its badge check on `ecda2c9a1320b4d2d735d4d8cfbeb9fe709cfb6e` (the only failure left is its
  font-stack check, which sees the stand-in). `make check` at `ecda2c9a1320b4d2d735d4d8cfbeb9fe709cfb6e`: 1328
  passed.

## Reviewer verdict, loop map-layout-2, round 2

Target `739164359d7f495faf1ed5e85aa35c025b550231` to
`ecda2c9a1320b4d2d735d4d8cfbeb9fe709cfb6e` (Small). Accepted.
Reviewed the title-bar change from `af7907ce3990ed7a7309c6c8bc8f0ef99967031d`.

- Local Chrome with DejaVu Sans first in the font stack reproduced “the
  notice is not beside the title” at 1,280 × 800 on `af7907c`. The target
  passed the laptop layout assertions at 1,280 × 800 and 1,440 × 900 using
  the same font. The source font stack was checked separately by the
  unmodified suite.
- At 761 px, a longer title and the demo notice wrapped beside one another
  within the viewport. Badge geometry matched across commits at 760, 390
  and 320 px.
- `make check` passed all 1,328 tests.
- `git diff --check` passed for the full target and the round 2 change.
