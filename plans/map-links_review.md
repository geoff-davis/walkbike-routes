# Review: map-links

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer-2 reviews round 1
- Review target: `c97250a` -> `f1dcaae`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-links-1`, round 1 of at most 3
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
