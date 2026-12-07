# Review: map-layout (slice B of #122)

## Current state

- Status: ready for reviewer
- Next action: reviewer, round 2 (verify ML-1 to ML-4)
- Review target: `7391643` -> `679b7e961f43c79dd1f2d4c79cc18d77860f11c4` (round 2 changes: `0e73b13` -> `679b7e961f43c79dd1f2d4c79cc18d77860f11c4`)
- Open findings: ML-1 to ML-4, fixed in `679b7e961f43c79dd1f2d4c79cc18d77860f11c4`, to verify
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-layout-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-07T19:01Z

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
