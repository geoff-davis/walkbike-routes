# Review: map-print

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `8dc7a63` -> `5a738c3`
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
