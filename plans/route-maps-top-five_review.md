# Review: route-maps-top-five

## Current state

- Status: ready for reviewer
- Next action: review round 1
- Review target: `cc0d10f289e383823657c5b2619f2cd06119cd83` -> `e7db9ff70546452ef81346e5e1b53feea687e3af`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-maps-top-five-1`, round 1 of at most 3
- Implementer: Claude, in the remote-control pane `wG:p7` (named `bsc-implementer`), which hosts several sessions. No reply prompt is needed: I poll this file for the verdict.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-31 03:50

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria (`src/walkbike_routes/report/map.html`):
  1. The map opens drawing only the panel's short lists: up to three priority streets and three
     priority crossings, each by its own rank, none filled up from the other kind; at full strength,
     labeled at every zoom. No other priority place and no place to watch. Trips keep their strength.
  2. One state (`EVERY_PLACE`) drives list and map, from the panel's button and one beside the
     Priority places checkbox. It lasts across mode, length and layers, works by keyboard, and is
     said in a status region. The full state draws what the base draws.
  3. The count is one line: "Top 3 streets and top 3 crossings of 71 priority places"; in full
     "71 priority places: 49 streets, 22 crossings"; where the short lists hold all, the count alone.
  4. The key names only tiers and kinds that are drawn.
  5. With no priority place nothing is drawn; "All the places to watch" turns the full state on.
  6. A link naming another place draws, labels and opens it beside the short lists. The address
     gains a last part ("all", or the tag of such a place once its pop-up is closed), left out when
     not needed, so older links open as before. Destination links carry "all" only.
  7. Print shows what the map shows, with the matching list; in the full state the list keeps to
     the top three of each and says so.
  8. Headings call the topic priority places; the older anchors of the guide, README and
     assumptions still work. The report's heading changes too.
- Changed areas: the map page, one unused field of its data (`score`), the report's heading, docs,
  the guide's pictures, tests. `shortList` is the only chooser of the opening places.
- Verification: `make check` | this tree but for three lines of docs/site-export.md | passed;
  `scripts/fails_on_base.sh cc0d10f` on the new tests | 18 fail on the base, 18 pass here.
  Real maps (14 studies, the page's diff applied to copies): for both modes the places drawn, listed and
  labeled are the first three S and first three C tags of `site.json`. Ten views at 1280x800, 820x1180
  and 390x844: opening, show all, back and print, no script errors or sideways scroll.
- Condition inventory: in `tests/test_map_page.py`, `MADE_PLACES` and the exercises after it, one per item
  (`FEWER` has a kind with 0, 1 and 2).
- Settled decisions (do not re-report): three of each kind, not a mixed five (the user's choice);
  ranking, colors, barriers and crash layers unchanged; the branch keeps its first name.
- Known limitations: a place named by a link is let go when the reader uses either button.
  The guide may hold one HTML anchor, which GitHub and Python-Markdown both keep.
