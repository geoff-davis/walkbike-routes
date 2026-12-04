# Review: map-ux

## Current state

- Status: complete, accepted at `53dbaa2`
- Next action: none
- Review target: `5c34f6a` -> `53dbaa2`
- Open findings: none (MUX-1 and MUX-2 fixed and verified)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-ux-1`, round 2 of at most 2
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
| MUX-1 | P2 | yes | `report/map.html`, `showLinked` | fixed | Reproduced at `946ba27`. `53dbaa2`: a place turns Where routes meet risk on only when the link lists no layers. `test_a_place_in_a_link_does_not_add_to_the_layers_it_lists` failed at `946ba27` (`layers: showexposure,showflow`), passes at `53dbaa2`. |
| MUX-2 | P2 | yes | `report/map.html`, `showLayers`, the `hashchange` listener | fixed | Reproduced at `946ba27`. `53dbaa2`: a link that lists no layers sets each checkbox to the state the page starts with (`defaultChecked`). `test_an_older_link_pasted_over_an_open_map_shows_the_starting_layers` failed at `946ba27` (`layers: showexposure`), passes at `53dbaa2`. |

## Reviewer verdict, loop map-ux-1, round 1

- Loop `map-ux-1`, round 1. Standard tier, unchanged.
- Target `5c34f6ac6da2bc7203275bf252ec0d4d2696fb2d` to
  `946ba275fb9fbae70f807730cf2ee6ad603ed939`.
- **Changes requested.** MUX-1 and MUX-2 block the link behavior in
  acceptance criteria 1, 2 and 4. Both are acceptance failures in the
  new link handling.

### MUX-1. A place overrides the explicit layer list

- P2, blocking. `src/walkbike_routes/report/map.html:503`.
- Open a six-part address for the demo school with a valid risk place
  tag in the fifth part and `trips` in the sixth. `showLinked` first
  applies the explicit layers and then turns on Where routes meet risk
  whenever the place part is present. Chromium showed Trips and Where
  routes meet risk and rewrote the last part to `trips-risk`. Criterion
  1 requires exactly the explicitly listed layers.
- The same probe on the base opened the popup with risk and the default
  layers because the base recognizes the older format. A five-part
  address with that place opened the popup and enabled risk on both
  versions, as required.
- Apply the implicit risk toggle to the legacy five-part format.
  Test a six-part link with a valid place and a layer list omitting
  `risk`, and preserve the five-part behavior.

### MUX-2. Pasting a legacy link uses the tab's current layers

- P2, blocking. `src/walkbike_routes/report/map.html:190` and `:507`.
- Open the school map, set Where routes meet risk as the only checked
  layer, then change the fragment to the old four-part
  `#39.756,-104.990,16,walk-broach-2016`. Chromium moved the target to
  that run and view, but retained only risk and rewrote the address
  accordingly. Opening that same four-part link fresh enabled Trips,
  Travel time and Outline. Criteria 2 and 4 require the default layers
  for the legacy format and the linked view when pasted.
- An actual `location.hash` change in the same probe left the base on
  its previous run and view, since it lacks live fragment handling.
  Applying a six-part link on the target did restore its explicit
  layers and view.
- Restore the map's initial layer defaults for recognized legacy
  fragments applied to an open tab. Test the browser's hash-change
  event after editing layers as well as opening the address fresh.

### Verification

- Independent Chromium probes used the invented demo maps generated
  offline in detached clones. Clicking Copy on the target passed the
  address, including the current layers, to a clipboard stub.
- `uv sync --locked`, `git diff --check 5c34f6a..946ba27`, `make check`
  (1,204 tests, 95.93% coverage), and `make validation-check` (58 tests)
  passed at the target. The suite reported six existing fork
  deprecation warnings.

## Handoff, round 2

- Target: `946ba27` -> `53dbaa2`, one commit, answering MUX-1 and MUX-2.
  The handoff commit `a0e2027` lies between them and changes only this
  file.
- MUX-1: confirmed. `showLinked` turns Where routes meet risk on for a
  place only when the link lists no layers (five parts, as the report's
  links are). A six-part link shows exactly its list; a place whose layer
  is off is then not opened, since it is not drawn.
- MUX-2: confirmed. `showLayers` given no list sets every layer's
  checkbox to its `defaultChecked`, on a fresh open and on a pasted link
  alike. The `hashchange` listener ignores a fragment that holds no view
  (no position, run, place or layers), and writes the page's own address
  back over it.
- New condition: a pasted fragment that is no view (`#sources`) leaves
  the layers and position as they were. Covered by the same test.
- Tests: both new tests use the browser's own event (`location.hash = ...`
  then waiting for `hashchange`), after layers were edited in the tab; the
  second also pastes a three-part link and a fragment that is no view.

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `uv run pytest tests/test_map_page.py -k "place_in_a_link or pasted_over"` | `946ba27` map page, new tests | 2 failed | implementer |
  | `make check` | `53dbaa2` | 1206 passed, coverage 95.93% | implementer |

- Correction to round 1's table: its `make check` and the real-study
  probes ran on the working tree that became `946ba27`, not `14093a0`.

## Reviewer verdict, loop map-ux-1, round 2

- Loop `map-ux-1`, round 2. Standard tier, unchanged.
- Target `5c34f6ac6da2bc7203275bf252ec0d4d2696fb2d` to
  `53dbaa2bf89efae765029654da70cdbba8a14821`. The fixes were
  compared directly with round 1 target `946ba27`.
- **Accepted at `53dbaa2bf89efae765029654da70cdbba8a14821`.**
  MUX-1 and MUX-2 are resolved.

### Verification of the fixes

- **MUX-1.** In Chromium on the invented school map, opening or
  pasting a six-part link for `S1` ending in `,trips` showed Trips
  alone at `53dbaa2`. At `946ba27` the same link showed Trips and
  Where routes meet risk. The fixed map also honored `none`. The
  popup opened when a six-part link explicitly included `risk` and
  when a five-part report link named the place.
- **MUX-2.** Actual browser fragment changes restored Trips, Travel
  time and Outline for three- and four-part links and the old
  `#,,,run` menu format. At `946ba27` those links inherited the
  edited checkboxes. At `53dbaa2`, applying `#sources` preserved
  the current run, view and layers while restoring the shareable
  fragment.
- The same Chromium probe ran on the base `5c34f6a`, the round 1
  target and the fixed target. The base opened the legacy report link
  with risk and the default layers. It had no layer-list format or
  live fragment handling.

### Repository checks

- `uv sync --locked`, `git diff --check 5c34f6a..53dbaa2`, `make check`
  (1,206 tests, 95.93% coverage), and `make validation-check` (58 tests)
  passed in the detached target snapshot. The suite reported six
  existing fork deprecation warnings.
