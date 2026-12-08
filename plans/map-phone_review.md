# Review: map-phone

The phone layout of the route map (#122, redesign spec section 14, "Phone — routes map").

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `2f0d78f` -> `7c59fa1`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-phone-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-08 03:00

## Handoff, round 1

- Tier: Standard (new layout logic and new controls in `report/map.html`).
- Intended behavior and acceptance criteria. Below 761px (the page's existing
  phone width), the route map:
  1. Puts its own header on one line (the title, cut with an ellipsis), then
     **one row of controls** that scrolls sideways: the destination, the
     Walking/Cycling switch, Longest trip (its label hidden), then **Filters**.
     Filters is the wide screen's More options plus the guide link, Copy link
     and Print, opening across the screen under the header.
  2. Has the **map fill the rest of the screen**, with no page scroll.
  3. Has **Layers then zoom (44px) at the top right**. The layers panel is
     behind a Layers button, opening down to the sheet's peek, and closes on
     a second tap, a press elsewhere or Escape.
  4. Has the **Key as a button at the bottom left**, just above the sheet,
     which opens as a sheet across the foot of the screen, over the panel.
     The scale bar and credits are hidden while it is open.
  5. Makes the **side panel a bottom sheet**. The peek is
     `min(170px, 32% of the height)`. It holds the panel's title, the
     three figures in one line ("6 priority places: 1 street, 5
     crossings"), the draft notice in one line (moved there from the
     header), and a row naming the first list. That row, or the handle (a
     tap, a drag, or the keyboard, since it is a button with
     aria-expanded), raises the sheet. The row also scrolls to the lists.
     A place chosen in a list lowers the sheet.
  6. Keeps the initial fit, a place's fit and pop-up auto-pan clear of the peek.
  7. Lets a window that crosses 760px either way rearrange itself (#127
     behaviour). An open pop-up stays open and in the link, and the key,
     the help and focus in the help are kept.
  8. Changes the wide layout only in that the layers panel now sits inside a
     wrapper (`.lbox`) with a hidden Layers button. Its position and look are
     unchanged.
- Changed areas: `src/walkbike_routes/report/map.html` (styles, header
  markup, `#sheet`/`#grip` around `#panel`, `arrange()`, `showMore()`,
  `outside`, Layers control, `fit()`, `panel()` peek and `#lists` wrapper,
  the list-row click, the sheet handlers, the legend, `onWidth()`, `helpBox()`
  label). Tests: `tests/test_map_page.py`, plus one assertion each in
  `test_crash_forecast.py` and `test_recorded_crashes.py`, because the
  layer names lost their `full`/`short` spans. Docs: `docs/using-the-maps.md`
  "On a phone", `docs/site-export.md` and the guide pictures (regenerated
  from the demo town). No page data and nothing in `map.py`.
- Pattern inventory:
  - `$("layers")` stays on the map at every width, so the `lc.remove()`/`addTo`
    pair in `onWidth` and the phone's re-ordering of the layers are removed.
  - Every former `NARROW` branch was reviewed: `arrange`, `showMore`,
    `outside`, the Escape handler, the legend's position and open state, the
    list-row click, `popupWidth`, the basemap control (still collapsed on a
    phone, unchanged) and `fit`.
  - The short layer names (`.short`, `.full`, `.brk`) are removed from the
    markup, the CSS and three tests.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `uv run pytest tests/test_map_page.py` | 7c59fa1 | 67 passed | implementer |
  | the same with `"DejaVu Sans"` first in `--font` (CI's font) | 7c59fa1 | phone and width tests pass; the only failures are the two that assert the font name | implementer |
  | `make check` | 7c59fa1 | 1393 passed, coverage 95.63% | implementer |
  | `uv run pytest tests/test_crash_forecast.py tests/test_recorded_crashes.py tests/test_report.py` | 7c59fa1 | 104 passed | implementer |
  | `make lint`, `make typecheck`, commit hooks | 7c59fa1 | pass | implementer |
  | new phone tests on the base page (`map.html` from 2f0d78f) | 2f0d78f | all 6 fail (no Layers button, no sheet) | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | one row of controls; Filters holds Copy link and Print | `PHONE` | caught on base | 320 and 390 wide, long school name |
  | map from under the header to the foot | `PHONE` | caught on base | |
  | 44px controls (dest, Filters, Layers, zoom, Key, list row) | `PHONE` | caught (zoom was 30px before a fix) | |
  | Layers and zoom top right, Key bottom left above the sheet, credits clear | `PHONE` | caught on base | |
  | peek height, notice in one line and not in the header, row in the peek | `PHONE` | caught (a long title pushed the row out, before a fix) | |
  | Filters and Layers close on a press on the map | `PHONE` | caught on base | |
  | key opens across the foot, over the sheet (elementFromPoint) | `PHONE` | caught (the open style once lagged the toggle event) | |
  | no element past the edge except inside the scrolling row | `PHONE` | caught (hidden labels made the page 426px wide at 320, before a fix) | |
  | row raises the sheet at the lists; a place lowers it and opens its pop-up | `PHONE` | caught on base | only where the page has lists |
  | handle: tap up, tap down, drag up, drag down | `PHONE` | caught on base | synthetic pointer events |
  | help opens under the controls, covers none | `PHONE` | kept from the old test | |
  | every layer in full, one to a row, within the map above the sheet | `test_a_phone_names_every_layer_in_full` | caught on base | both crash layers on |
  | crossing the width either way: layers, key, Filters, zoom, sheet | `RESIZE` `wide`/`narrow` | caught on base | |

- Settled decisions (do not re-report):
  - The phone layout starts at the page's existing 760px breakpoint, not the
    spec's "about 480px". The page already treats 760px and below as a
    phone, and a third arrangement for 481–760px would double the layout
    and test matrix. A tablet in portrait gets the bottom sheet, as map apps do.
  - The spec's 52px map header (a back arrow, the title with the city
    under it, a menu button holding the site nav) belongs to the site's bar
    (`#site-bar`, filled by bike-safety-ca), not to this page. The page keeps
    its own one-line title.
  - The basemap switch stays Leaflet's collapsed control on a phone (as before).
  - The open key is styled with `:has(details[open])`. That works in Chrome
    105+, Safari 15.4+ and Firefox 121+. On an older browser the key opens
    in place, as on a wide screen.
  - The sheet's height animates (0.2s), but not under `prefers-reduced-motion`.
    The tests set `transition:none`, because headless Chrome's virtual time
    does not run transitions.
- Known limitations and out of scope:
  - The phone's home and city pages (the rest of section 14) belong to
    bike-safety-ca.
  - With Layers open and the sheet raised, the sheet covers the top-right
    controls (it is drawn above them). Lowering the sheet shows them again.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
