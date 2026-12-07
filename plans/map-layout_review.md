# Review: map-layout (slice B of #122)

## Current state

- Status: ready for reviewer
- Next action: reviewer, round 1
- Review target: `7391643` -> `0e73b13eaa4ced5db555f0a3b1553551cf91d741`
- Open findings: none yet
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-layout-1`, round 1 of at most 3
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
