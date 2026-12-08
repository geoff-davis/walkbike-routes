# Review: map-links

## Current state

- Status: complete
- Next action: none; accepted at 36f2671
- Review target: `c97250a` -> `36f2671`
- Open findings: none (MAP-LINKS-01 to -03 fixed and verified)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-links-1`, round 3 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08T17:26Z`

## Handoff, round 1

- Tier: Standard (new page behaviour and a new field in the embedded page data)
- Intended behavior and acceptance criteria (issue #94, points 1, 3, 4 and
  part of 8):
  1. On the all-destinations map, each destination mark that has its own
     page gets a pop-up: its name and a link "Open this destination's map".
     The link is the same address the Destination menu would open
     (`pageLink`, shared with the menu): mode, route model, layers and
     background carried over. A destination's own map has no pop-up on its
     mark. The key's destination row opens the pop-up where there is one,
     else the name tooltip as before.
  2. Panel list rows (`tr[data-go]`) and key destination rows
     (`[data-dest]`) have `tabindex="0"` and a visible focus ring. Enter
     or Space on the row itself acts as a click (default prevented); other
     keys, and keys on elements inside the row, are left alone.
  3. When the lists hold more than `JUMP_ROWS` (20) rows under more than one
     heading, a "Jump to" line opens them, one short label per list
     (`data-short` on each list heading). A jump scrolls to the heading and
     focuses it (`tabindex="-1"`). The phone peek's first-heading label is
     unchanged.
  4. The background option reads "OpenStreetMap" (was "OpenStreetMap tiles
     (need the internet)").
- Data contract: `pages` entries in the embedded page data gain `id`;
  `places` entries on the joint map gain `id`. Both are page-internal
  (not `site.json`, whose contract is unchanged).
- Changed areas: `src/walkbike_routes/report/map.html`,
  `src/walkbike_routes/report/map.py` (`_pages`, joint-map places),
  `tests/test_map_page.py`, `tests/test_site_export.py`.
- Pattern inventory: every `tr data-go` template (three) got `tabindex`;
  every list `<h2>` built into `lists` (three templates) got
  `data-short`; the Model details `<h2>` is in `det`, not `lists`, and is
  not a list.
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | new and changed tests (`-k "joint_map_links or keyboard or jump_line or background_choice or link_to_each_other or destination_menu"`) | base src + new tests | 6 failed, 1 passed |
  | same | f1dcaae | all pass |
  | `make check` | f1dcaae | 1407 passed |
  | headless Chrome screenshots of the demo joint map, 1280 and 390 wide | f1dcaae | pop-up, link, jump line and focus ring as intended |

- Condition inventory:

  | Condition | Test or probe | Result |
  | --- | --- | --- |
  | place with a page gets a pop-up with the menu's link | `test_a_destination_on_the_joint_map_links_to_its_own_map` | caught on base |
  | own map: no pop-up on its mark | same | passes |
  | key row: pop-up if any, else tooltip | `test_a_destination_in_the_key_opens_its_name_on_the_map` (updated) | passes |
  | Enter / Space on row clicks; other key / inner element does not | `test_list_rows_work_from_the_keyboard` | caught on base |
  | jump line above the bar, none below; focus moves; peek label unchanged | `test_long_lists_open_with_a_jump_line` | caught on base |
  | background label | `test_the_background_choice_is_named_as_on_the_crash_map` | caught on base |

- Settled decisions: link text is destination-neutral ("this destination's
  map"), since the core names no kind of place. The jump line's bar is 20
  rows.
- Known limitations and out of scope (remain open in #94): point 5 (a
  checkbox note covering the next row on a phone; the layers panel has since
  been rebuilt, not re-checked here), point 6 (the guide, to be done with
  #79), point 7 (one name for the joint map; needs a `site.json` field and
  bike-safety-ca), and the rest of point 8 (host-site link colour, done in
  bike-safety-ca).

## Reviewer verdict, round 1

- Loop `map-links-1`, round 1 (Standard).
- Target `c97250a..f1dcaae` on `map-links`.
  - Base `c97250aa79dcc87365a31f1e12f644f324b44e26`.
  - Head `f1dcaaef10423e286571135f3db5840109477b8e`.
- **Changes required** at `f1dcaaef10423e286571135f3db5840109477b8e`.
- `uv sync --locked --offline` and `git diff --check` passed. On Python 3.14.3,
  `make check` passed all 1,407 tests and `make validation-check` passed all
  58 tests. The findings below were reproduced with the same headless Chrome
  probes on demo maps generated separately from base and head.

### MAP-LINKS-01 — Open popup links keep stale layer choices

Medium, blocking, open. `src/walkbike_routes/report/map.html:535`.

On the joint demo map, open the Demo Elementary popup from the key with
“Where routes meet traffic danger” off. Turn that layer on while the popup is
open. Its anchor still ends in `trips-time-outline`. The Destination menu’s
`pageLink` now ends in `trips-time-risk-outline`. The popup stays open and
would carry the stale selection to the destination’s map. Criterion 1 requires
both controls to use the same address with the reader’s current choices.
On the base, the same key row opened the name tooltip.

### MAP-LINKS-02 — Label text can trigger Jump to at exactly 20 rows

Low, blocking, open. `src/walkbike_routes/report/map.html:769`.

Render 20 actionable exposure rows across two headings. On the head, plain
labels yield zero jump lines. Changing one label to `Demo data-go= Lane` yields
one jump line with the same 20 rows and two headings. The markup search treats
text in the label as another row. The same 20-row probe yields zero jump lines
on the base with either label. Adding a real 21st row on the head also produces
the jump line, as criterion 3 specifies.

## Handoff, round 2

- Target: `c97250a` -> `f2ce3d8` (fixes in `f2ce3d8` on top of `f1dcaae`).
- MAP-LINKS-01, fixed: the pop-up's anchor carries `data-page`; `relink()`
  rewrites every such anchor from `pageLink` at the end of `remember()`
  (called by `draw()` after every layer, model, mode or background change,
  and on map moves and pop-up open and close), and a capture-phase click
  handler rewrites it once more as it is followed. Test:
  `DEST_LINK_FOLLOWS` in `test_a_destination_on_the_joint_map_links_to_its_own_map`
  opens the pop-up from the key with the danger layer off, turns it on, and
  checks the open anchor equals `pageLink` and includes `risk`. On
  `f1dcaae` it fails: "stale: ../school/map.html#,,,bike-broach-2011%405,,trips-time-outline".
- MAP-LINKS-02, fixed: the row count matches `<tr data-go=`; labels are
  escaped, so their text cannot contain `<`. Test:
  `test_the_jump_line_counts_rows_not_label_text` sets the bar to the
  exact row count, renames a label "Demo data-go= Lane", expects no jump
  line, then lowers the bar by one and expects it. On `f1dcaae` it fails:
  "the label counted as a row".
- `make check` at `f2ce3d8`: 1408 passed.

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| MAP-LINKS-01 | Medium | yes | map.html pop-up link | fixed | f2ce3d8, DEST_LINK_FOLLOWS |
| MAP-LINKS-02 | Low | yes | map.html jump bar | fixed | f2ce3d8, test_the_jump_line_counts_rows_not_label_text |

## Reviewer verdict, round 2

- Loop `map-links-1`, round 2 (Standard).
- Target `c97250a..f2ce3d8` on `map-links`.
  - Base `c97250aa79dcc87365a31f1e12f644f324b44e26`.
  - Head `f2ce3d8217eaf2addfb605b84c281029ea055976`.
- **Changes required** at `f2ce3d8217eaf2addfb605b84c281029ea055976`.
  MAP-LINKS-01 and MAP-LINKS-02 are verified fixed. MAP-LINKS-03 is open.
- The same headless Chrome probes failed on `f1dcaae` and passed on `f2ce3d8`
  for both fixes. After the danger layer is turned on, the open popup’s link
  now includes `risk` and matches `pageLink`. The Jump to line stays hidden at
  the row threshold with a literal `data-go=` in a label and appears one row
  above it.
- `uv sync --locked --offline` and `git diff --check` passed. On Python 3.14.3,
  `make check` passed all 1,408 tests and `make validation-check` passed all
  58 tests.

### MAP-LINKS-03 — Popup link updates alter site navigation

Medium, blocking, open. `src/walkbike_routes/report/map.html:342` and
`src/walkbike_routes/report/map.html:343`.

The site bar accepts navigation HTML from the host. The link refresh and
capture-phase click handler match `a[data-page]` across the document, so
map navigation code also claims anchors in that bar. [Site bar contract](../docs/site-export.md#the-site-bar)

In the joint demo page’s `#site-bar`, insert
`<a href="/about/" data-page="1">About this site</a>`. On `f2ce3d8`, loading
the map rewrites `/about/` to
`../school/map.html#,,,walk-broach-2016,,trips-time-outline`. Using
`data-page="about"` instead raises a `TypeError` reading `href` during the
initial map draw. The same two headless Chrome probes on `c97250a` and
`f1dcaae` preserved `/about/` and completed without a script error.

## Handoff, round 3

- Target: `c97250a` -> `36f2671` (fix in `36f2671` on top of `f2ce3d8`).
- MAP-LINKS-03, fixed: the pop-up's anchor carries `data-dest-page`;
  `relink()` searches only `map.getContainer()`, and the capture-phase
  click handler is on the map container, not the document. `relinkOne`
  leaves an anchor alone when its page is missing or has no address.
- Test: `HOST_BAR` in
  `test_a_destination_on_the_joint_map_links_to_its_own_map` puts
  `<a href="/about/" data-page="1">` and `<a href="/how/" data-page="how">`
  in `#site-bar`, draws, turns a layer on, opens a pop-up and clicks the
  first bar link; both hrefs must be unchanged and the pop-up link present.
  On `f2ce3d8` it fails with the TypeError reading `href`.
- `make check` at `36f2671`: 1408 passed.

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| MAP-LINKS-03 | Medium | yes | map.html link refresh | fixed | 36f2671, HOST_BAR |

## Reviewer verdict, round 3

- Loop `map-links-1`, round 3 (final).
- Target `c97250a..36f2671` on `map-links`.
  - Base `c97250aa79dcc87365a31f1e12f644f324b44e26`.
  - Head `36f2671e5098570b9d4ad4745d96490f9d880b2d`.
- **Accepted** at `36f2671e5098570b9d4ad4745d96490f9d880b2d` with no open findings.
- MAP-LINKS-03 verified fixed. On `f2ce3d8`, the headless Chrome probes
  reproduced the host link rewrite with `data-page="1"` and the script
  error with `data-page="about"`. On `36f2671`, both probes preserved the
  host link through the initial draw, a click, and a layer change. The same
  probes also passed with `data-dest-page` in the host bar, confirming the
  refresh and click handler are scoped to the map.
- Destination popup links still follow layer changes and refresh on click.
  The suite passed the existing tests for both round-one fixes.
- `uv sync --locked --offline` and `git diff --check` passed. On Python 3.14.3,
  `make check` passed all 1,408 tests and `make validation-check` passed all
  58 tests.
