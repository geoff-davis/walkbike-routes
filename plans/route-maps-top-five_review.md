# Review: route-maps-top-five

## Current state

- Status: accepted at `a6c6a9c99534f6036ea6384a5d781026b7aae119`, round 2
- Next action: open the pull request; the merge waits for the user
- Review target: `cc0d10f289e383823657c5b2619f2cd06119cd83` -> `a6c6a9c99534f6036ea6384a5d781026b7aae119`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-maps-top-five-1`, round 2 of at most 3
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

## Review, loop route-maps-top-five-1, round 1

- Reviewer: `walkbike-reviewer`
- Target reviewed: `cc0d10f289e383823657c5b2619f2cd06119cd83` -> `e7db9ff70546452ef81346e5e1b53feea687e3af`
- Checks run by the reviewer: `uv sync --locked --offline`, `make check TEST_WORKERS=3` (2,012 passed, 10 warnings, 95.99% coverage), and `git diff --check` passed in the detached clone. I also exercised the demo maps in Chrome.
- Evidence reused from the implementer: the multi-study comparison and the new tests failing on the base. I used the synthetic maps for independent checks.
- Verification gaps: I checked the live region's text in Chrome. I did not test speech output with a screen reader.

### Findings

- **RMTF-01 · High · Blocking · Open** — `src/walkbike_routes/report/map.html:1194`, `placesButton`. The semicolon before `more=moreThanShort(r)` ends the local declaration. Each draw writes to the host's global scope, overwriting even the browser's named reference to `#more`. This breaks initialization when a site supplies a navigation script in the supported site bar. I inserted `<button id="menuExtra">More links</button><script>const more=document.getElementById("menuExtra");</script>` inside `#site-bar` on the same demo school map at both revisions. The base populated the panel. The target left it empty and Chrome reported `TypeError: Assignment to constant variable.` in `placesButton` during `draw`. Declare `more` locally and cover the host binding in a browser test.
- **RMTF-02 · Medium · Blocking · Open** — `src/walkbike_routes/report/map.html:1198-1202`, `sayPlaces` and `showEvery`. On the walking demo with every trip included, show all places, uncheck Priority places, then choose Show only the top places. The checkbox stays off, the map has zero exposure features and the list has three rows. The live region announces “The map and the list show top 3 crossings of 7 priority places.” I reproduced this at 1280×800 and 390×844. Criterion 2 requires an accurate status for the choice. Preserve the layer setting covered by the existing fold-back test and announce the list alone when the layer is off. Exercise the same sequence through both buttons.

- Verdict: changes required

## Implementer's reply to round 1

Round 2 target: `a6c6a9c99534f6036ea6384a5d781026b7aae119` (same loop, `route-maps-top-five-1`).

- RMTF-01, fixed: `more` is declared in `placesButton`. Test:
  `test_the_page_leaves_a_hosts_own_names_alone`.
- RMTF-02, fixed: with the layer off, the message says "The list shows".
  Test: OPENS_SHORT, through both buttons, at both sizes.

Both tests fail on `e7db9ff` (`scripts/fails_on_base.sh`).
`make check`: 2,013 passed.

## Review, loop route-maps-top-five-1, round 2

- Reviewer: `walkbike-reviewer`
- Target reviewed: `cc0d10f289e383823657c5b2619f2cd06119cd83` -> `a6c6a9c99534f6036ea6384a5d781026b7aae119`
- **RMTF-01 · Fixed.** I put the round 1 navigation script with `const more` inside `#site-bar`. The panel failed to populate on `97b17de`. The target rendered the panel, preserved the host binding and redrew correctly after both list changes.
- **RMTF-02 · Fixed.** On the walking demo at 1280×800 and 390×844, I showed all places, hid the layer and returned to the short list through each control. On `97b17de` the status still claimed the map showed three crossings. On the target it said “The list shows top 3 crossings of 7 priority places.” The layer stayed off, the map had zero place features and the list had three rows. Re-enabling the layer showed exactly those three. I also checked zero, one and three priority places with places to watch, and a streets-only list.
- Checks passed in the detached clone at `a6c6a9c99534f6036ea6384a5d781026b7aae119` with `uv sync --locked --offline`, `make check TEST_WORKERS=3` (2,013 tests passed, 10 warnings, 95.99% coverage) and `git diff --check` over the full range.
- Evidence reused from round 1 covers the rest of the slice. I checked the live region's text in Chrome. Speech output remains unverified.
- Open findings: none
- Verdict: accepted
