# Review: map-ux

## Current state

- Status: ready for reviewer
- Next action: reviewer, round 1
- Review target: `5c34f6a` -> `946ba27`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-ux-1`, round 1 of at most 2
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 19:30

## Handoff, round 1

- Tier: Standard. The map page's address gains a part (a contract other
  pages and sites use), and its controls are regrouped.
- Base: `5c34f6a` is `origin/main`. Two commits: `14093a0` (the map
  page, `src/walkbike_routes/report/map.html`, and its tests) and
  `946ba27` (the guide, its pictures, the script that takes them, the
  README and `docs/site-export.md`; exempt by path except the script).
- Intended behavior and acceptance criteria (issues #92 and #93):
  1. A map's address holds, in order: latitude, longitude, zoom, run id,
     a place, and the layers that are on, joined by hyphens (`none` for
     none). Opening it shows that run (mode, route model, time limit),
     position, zoom and exactly those layers. The page keeps its address
     in step with the view.
  2. Older addresses still open: three parts (position), four (with a
     run), five (with a place, which turns Where routes meet risk on and
     opens the place), and `#,,,<run>`, which the Destination menu used
     to send. They keep the layers a map starts with.
  3. The Destination menu opens the next map on the same run and the same
     layers. A map without that run shows the same mode at the same time
     limit, else the same mode. A layer the next map lacks keeps the
     choice, with its checkbox hidden, and stays in the address.
  4. **Copy link to this view** copies the page's address. A link pasted
     over an open map (a `hashchange`) shows its view.
  5. At 320 and 390 px wide: nothing is wider than the screen, even with a
     long destination name, every layer on and everything open; the key,
     More options and the choice of background start closed; the map
     starts within the top 40% of the screen; Where routes meet risk,
     Barriers and Trips are in view at first.
  6. On a wide screen every setting is shown at first, and More options
     puts the route model, time limit, Model agreement, Car overlap, Crash
     forecast, the outline and Print away.
  7. Trips are called modelled potential trips, not counts, in the key,
     the panel and the checkbox's note. More options says in words what a
     route model is and which is in use.
- Changed areas and affected producers and consumers: the one template
  every map is built from, so the run folder's maps and the site export's
  maps. Consumers of the address: the report's links to places
  (`report/tables.py`, unchanged, five parts) and a site that copies the
  maps (`docs/site-export.md` now says to keep what follows the `#`).
  The data block is unchanged; `#site-bar` is unchanged.
- Pattern inventory: every reader of the address now goes through
  `linked()`; every writer (`remember()`, the Destination menu) through
  `layersOn()`. Layer names in the address are in one table,
  `LAYER_BOX`.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `14093a0` tree | 1204 passed, coverage 95.93% | implementer |
  | `uv run pytest tests/test_map_page.py` | `946ba27` | 28 passed | implementer |
  | the same test file against the base's `src/` | `5c34f6a` | 5 failed (the menu's layers, the link, the phone at 320 and 390, the wide screen), 23 passed; the four older-link cases pass on both | implementer |
  | `scripts/guide_screenshots.py` | `946ba27` | 18 pictures; the places and figures the guide quotes are unchanged | implementer |
  | a real several-school study's site export, in a 320 and a 390 px frame, walking and cycling, with risk, barriers and recorded crashes on; the menu's address opened on another school and on the all-destinations map; a copied link and a four-part link opened fresh | `14093a0` tree | no overflow; the layers carried; hidden layers kept; the old link opened with the starting layers | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | six-part address restores run, view, layers | `test_a_link_opens_the_same_run_position_and_layers` | caught (fails on base) | |
  | every layer off writes `none` | same test | caught | |
  | `hashchange` shows a pasted link | same test | caught | dispatched by hand |
  | a run the map lacks: same mode and limit, same mode, or no change | same test, `showRun` | caught | |
  | three- and four-part addresses, `#,,,run`, and a non-view fragment | `test_an_older_link_still_opens_its_view` | passes on base and head | compatibility |
  | five-part address (a place) | `test_fix_first_starts_off_unless_a_link_names_one_of_its_places` | passes on base and head | |
  | the menu carries layers, including one the next map lacks | `test_the_destination_menu_opens_another_page_on_the_same_mode` | caught | |
  | phone: closed at first, map near the top, nothing past the edge | `test_the_map_fits_a_phone_and_opens_on_the_map` (320, 390) | caught | in a frame: headless Chrome's window is at least 500 px wide |
  | wide: settings open at first, the button closes them | `test_a_wide_screen_opens_with_every_setting_shown` | caught | |
  | the clipboard is refused | none | not exercised | headless Chrome has no clipboard; the fallback copies from a field, then tells the reader to copy the address |
  | a list row on a phone moves the map without animation and brings it into view | none | not exercised by a test | checked by screenshot |

- Settled decisions (do not re-report): one PR for both issues; More
  options starts open on a wide screen and closed on a phone; Time limit
  is under More options; the layer labels are unchanged, and the address
  calls the crash forecast layer `corners`, so that the naming discussed
  in #79 and #88 can change labels without breaking links.
- Known limitations and out of scope: the host site's own check (its bar,
  its guide, its retargeted menu) is for that site's repository; a map
  reopened from its own link can sit about a metre off, from rounding, as
  before; at 320 px a popup can lie partly under the zoom buttons.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
