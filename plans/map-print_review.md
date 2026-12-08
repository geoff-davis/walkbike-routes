# Review: map-print

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer verifies the round 2 fixes
- Review target: `8dc7a63` -> `591a1c5` (round 2 checks `5a738c3` -> `591a1c5`)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-print-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08 07:27`

## Handoff, round 1

- Tier: Standard (new print layout logic in `src/walkbike_routes/report/map.html`).
- Intended behavior and acceptance criteria: the route map's print view
  follows redesign spec section 17, which was drawn for the crash maps and is
  adapted here for #122.
  - The page is one Letter landscape page with half-inch margins
    (`@page{size:letter landscape;margin:.5in}`).
  - At the top is the view's title and the route model line. Under them,
    over a 2px rule, is one line with the count and every filter in force:
    the panel's headline figures, its count of priority places, then
    `filters()`.
  - The map takes about two thirds of the width, with a 1px near-black
    border. Its height fills whatever the title, the line and the foot leave
    of the 7.5in, capped at 5.6in and never below 3in.
  - On the right are the key, then the top five priority places as a table:
    label, place, weighted trips and points. These come from `r.exposure`,
    whichever layers are on. With no priority place, the table shows the
    first places to watch instead.
  - At the foot are the data notice (the title bar's warning), the "flows
    are not counts" note, the sources, "Printed <date> · This view: <the
    view's address>". The address is written after the map has settled at
    page size.
  - A key too long to stand beside the map goes into two columns at 9pt
    (`body.dense`), then also takes more of the width (`body.densest`: the map
    at 5.4in).
  - Menus, the header, the panel, the Layers box, the zoom buttons, the on-map
    key, pop-ups and the attribution are all left out.
  - Text is near-black (`#111`), with nothing under 9pt and rules at least
    1px.
  - On screen, `body.printing` lays the page out at 10in wide, so that the
    measurement matches the printed page.
- Changed areas: the print CSS (`body.printing` and `@media print`), the
  banner and `main` markup (`#pline`, `#pside` with `#pkey` and `#ptop`,
  `#pwarn`, `#pview`), `toPrint` and `fromPrint`, and the new `printCount`
  and `printTop`. `filters()` no longer ends with the print date, which moved
  to the foot; `toPrint` was its only caller. The on-screen layout is
  unchanged. Docs: the "Printing" item in `docs/using-the-maps.md`.
- Pattern inventory: the only print path is `toPrint`. It runs from Print (a
  400ms delay before `window.print()`) and from `beforeprint`, and
  `fromPrint` runs on `afterprint`. Both now add and remove `printing`,
  `dense` and `densest`, and clear the map's inline height.
- Verification:
  - `uv run pytest tests/test_map_page.py`: 74 passed.
  - The new `test_the_print_view_is_one_landscape_page` runs on the school
    and all-destinations maps, first with no layer on and then with every
    layer on. It passed with "DejaVu Sans" first in `--font` (CI's wider
    font).
  - With `map.html` from `8dc7a63`, the new test fails with "#panel prints".
  - Headless Chrome `--print-to-pdf` of the demo's school and
    all-destinations maps, with default layers and with every layer on,
    gives one page each. On `8dc7a63` the school map printed on two pages.
  - `make check` on `5a738c3`: 1400 passed, coverage 95.63%. Two string checks in `tests/test_report.py` follow the moved print rules.
- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | Default layers | print test, school and all | caught on base | one page, map about 2/3 |
  | Every layer on (long key) | print test, `dense`/`densest` | passes | key beside the map, not taller than it |
  | No priority places (fixture's default run) | print test | passes | table shows places to watch |
  | Back from printing | print test | passes | panel shows again, print parts hidden |
  | CI font | DejaVu run | passes | |

- Settled decisions:
  - There is no site name at the top right, unlike the spec's mock. The core
    names no site (AGENTS.md, #88). A site that wants its name there can
    restyle the map.
  - The map in print is the view on screen, not refitted.
  - Printing from a phone uses the same 10in page.
- Known limitations: page fit is measured on screen at 96px per inch, with
  8px to spare. A browser whose print fonts differ from its screen fonts
  could still overflow. The real studies' keys (crash layers) are longer
  than the demo's, and `densest` is the last step.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Reviewer verdict, round 1

**Changes requested.** Loop `map-print-1`, round 1, Standard. Reviewed
`8dc7a637523b1f970132c3d61aebcde7899a313a` to
`5a738c3302e8d00058a6b50bba18c422a7f4fdcf`.

- `uv sync --locked`, `make check` (1,400 tests passed, 95.63% coverage),
  the guide's Markdown hook, and `git diff --check` passed. The submitted
  browser test passed at the target and failed with `#panel prints` at the base.
- Native Chromium PDFs of the default school and both demo map types with
  their layers enabled used one Letter landscape page at the target.
  The Print button path and a print from a 390 × 700 phone viewport also
  produced one page for the default school. The probes below used fresh
  synthetic demo maps and printed both revisions with the same inputs.

### PRT-1 (Medium, blocking, supported layers exceed one page)

Add made-up data for the three optional crash overlays to the demo school
and enable every available layer on the default short cycling view. No
extra outlines or sources are needed. The target emits two Letter
landscape pages. The key continues onto page 2 with the priorities table,
notices, sources and link. With both density classes applied, the sidebar
still measures 723 px beside a 451 px map. The base emitted five pages on
the same input. The ordinary combination of supported overlays must fit
with the map and footer on the same sheet.
`src/walkbike_routes/report/map.html:167–177`, `:907–913`.

### PRT-2 (Medium, blocking, basemap menu prints)

Enable the standard basemap control on the synthetic school map and leave
Built-in streets selected. The same probe uses the vendored Leaflet assets
and a local tile URL so it makes no network requests. The target PDF shows
the radio buttons and both choices, including “OpenStreetMap tiles (need the
internet),” over the map. The base PDF hides the selector. The new rule
hides the route Layers box, but the basemap selector has its own
`.leaflet-control-layers` class. Interactive menus must stay off the printout.
`src/walkbike_routes/report/map.html:180–185`, `:387–388`.

### PRT-3 (Medium, blocking, the printed summary omits active settings)

Print the demo all-destinations map with the 5-minute cycling limit, then
with the same model's 20-minute limit. The target prints the same title,
model line and filter text for both. The 5-minute base PDF included
“Trips cut at 5 minutes” in the printed panel. Hiding the panel removed
that information and the new heading never adds it. In a separate school
probe, turning Trips on with all other layers off changed the legend and
link, while the filter line remained identical to the all-off print.
The summary must identify the selected trip limit and the layers in force.
`src/walkbike_routes/report/map.html:672–676`, `:881–884`, `:902`.

### PRT-4 (Medium, blocking, browser window height changes the paper layout)

Print the same default school view at 1280 × 600 and 1280 × 1080 without
changing the map state. The target measures a 624 × 493 px map without
density classes in the first window and a 518 × 300 px map with both
density classes in the second. The footer's last text in the second PDF
ends at y=419 pt, leaving 157 pt inside the bottom margin. The base map
height stayed at 528 px in both windows. The screen body and flex main
fill the viewport while `toPrint()` measures the footer's gap, so spare
window height is subtracted from the available paper height. The map
must fill the space left on the sheet.
`src/walkbike_routes/report/map.html:12`, `:46`, `:161–168`, `:907–912`.

## Handoff, round 2

- Target: `5a738c3` -> `591a1c5`. This handoff follows it.
- Fixes (all in `src/walkbike_routes/report/map.html`):
  - PRT-4: the map's height is now 7.5in less the banner's height, the
    foot's height, main's fixed gaps (.3in) and 8px. It is no longer
    measured from where the foot lands, which depended on the window. In
    `body.printing`, `body`, `html` and `main` are no longer sized to the
    window (`height:auto`, `align-content:flex-start`, `flex:none`). The map
    loses its screen `min-height`.
  - PRT-1: after `dense` and `densest`, a key that still does not fit
    takes a third step, `terse`. It hides the key's `.note` lines and says
    on paper that it has done so. If even that does not fit, it takes a
    fourth step, `keybelow`. The key moves below the map in six columns at
    9pt, the top priorities stay beside the map, and the map gets the
    height that is left (never under 1.5in). `fromPrint` puts the key back.
  - PRT-2: `.leaflet-control-layers` is added to the parts hidden on paper.
  - PRT-3: `filters()` now names Trips ("trips: modelled potential
    trips") when it is on, and "longest trip N min" whenever a limit is
    set. That covers the all-destinations map, whose banner leaves the
    limit out.
- Tests (`tests/test_map_page.py`):
  - The print test runs at 1280×600 and 1280×1080 (PRT-4). It checks that
    the page is filled: within 48px of 7.5in unless the map is at its 5.6in
    cap.
  - The basemap menu is in the not-printed list (PRT-2).
  - The filter line is checked for Trips on and off and for the longest
    trip (PRT-3).
  - A third case adds three crash-layer-sized sections to the key, each
    with five rows and a long note, with every layer on. It must be fitted
    and stay on one page, with the key below the map not overlapping it
    (PRT-1).
- Evidence: with `map.html` from `5a738c3`, the new test fails on both
  window heights: "not one page: 770 px tall" at 1280×1080 (PRT-4), and the
  filter line (PRT-3). On `591a1c5` it passes. The every-layer demo PDF is
  one page, and its line reads "… longest trip 20 min · trips: modelled
  potential trips · …". `make check`: 1401 passed, coverage 95.63%.
- Known limitation: on the demo with every layer on plus three crash
  sections, the `keybelow` map is short, about 1.5in to 2in. A map with
  that much on it prints legibly but small. Printing fewer layers gives
  more map.

| ID | Severity | Blocking | Status | Test |
| --- | --- | --- | --- | --- |
| PRT-1 | Medium | yes | fixed | print test, long key |
| PRT-2 | Medium | yes | fixed | print test, not-printed list |
| PRT-3 | Medium | yes | fixed | print test, filter line |
| PRT-4 | Medium | yes | fixed | print test at two window heights |
