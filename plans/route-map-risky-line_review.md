# Review: route-map-risky-line

## Current state

- Status: accepted at `0049f56ea22bf95d8b320fd3db9db7caeb798de3`, round 2
- Next action: open the pull request; the merge waits for the user
- Review target: `303488e28442c51e6981345d44b380abfa385e6c` -> `0049f56ea22bf95d8b320fd3db9db7caeb798de3`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-map-risky-line-1`, round 2 of at most 3
- Implementer: Claude, in the remote-control pane `wG:p7`, which hosts several sessions. No reply prompt is needed: I poll this file for the verdict.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-31 07:56

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria (`src/walkbike_routes/report/map.html`):
  1. The line on a priority place names intersections of the host's risky list as well as its stand-out
     list, for the way of getting there on show. An entry of `risky` without a finite `rank` is left out.
  2. An intersection on both lists has the same `at` in each (the file's contract). It is one place, named
     "stand-out and risky", with its crash count once.
  3. A crossing names only the nearest listed intersection within 30 m. Risky alone reads "Also on the
     city's list of risky intersections for biking: 6 crashes on record".
  4. A street counts every listed intersection within 30 m once. With none on both lists it reads "Passes 2
     stand-out and 3 risky intersections for biking". With some, "Passes 4 stand-out or risky intersections
     for biking, 1 on both lists". Its pop-up names each and says which list it is on.
  5. The note under the lists explains only the lists that are named in the rows shown.
  6. A pop-up on a wide screen is no taller than the map, and scrolls, as on a phone already.
- Changed areas and affected producers and consumers: the map page; `docs/site-export.md` (the host's file
  gains `risky`, which hosts already write), `docs/using-the-maps.md`, one test. No Python under `src/`.
- Verification:
  - `make check` at the target: 2,015 passed, by the implementer.
  - `scripts/fails_on_base.sh` with the changed test: fails on the base in both window sizes.
  - Real pages and host files for Mountain View, Oakland and San Francisco, both ways, 1280 and 390 px wide:
    no script errors, no sideways scroll. The tallest pop-up (Oakland, 8 intersections) ran past the map's
    bottom on a wide screen before criterion 6, and fits after it.
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | risky alone, stand-out alone, both | `test_the_crash_layers_follow_the_way_of_getting_there` | caught | rows, note, pop-up |
  | no finite rank | same test | caught | the nearer unranked one is not named |
  | same point on both lists | same test | caught | counted once; the link comes from either list |
  | singular and plural | same test | caught | "1 stand-out and 1 risky intersection" |
  | taller than the map | same test | caught | 40 names |

- Settled decisions (do not re-report): 30 m; the nearest one only for a crossing; the wording in 3 and 4.
- Known limitations and out of scope: the same corner with a different `at` in the two lists counts as two.

## Review, loop route-map-risky-line-1, round 1

- Reviewer: `walkbike-reviewer`
- Target reviewed: `303488e28442c51e6981345d44b380abfa385e6c` -> `47da62dbba97f8c79f156c244994132f6b217d28`
- Checks passed in a detached clone with `uv sync --locked --offline`, `make check TEST_WORKERS=3` (2,015 passed, 10 warnings, 95.99% coverage) and `git diff --check` over the full range.
- I reviewed the list merge, nearest crossing, street counts, notes, documentation and tests. I compared the demo school map on base and target in headless Chrome using synthetic host lists. The implementer's evidence covers the three real cities.

### Confirmed finding

- **RMRL-01 · Medium · Blocking · Open** — `src/walkbike_routes/report/map.html:423-424,1386-1388`, `popupWidth` and `onWidth`. Criterion 6 requires a wide pop-up to fit the map and scroll through all names. Open a biking street with eight nearby intersections (two stand-out and six ranked risky, with long street names) at 1280×800, leave it open, then shrink the frame to 1280×480. After Leaflet resized, the target's pop-up stayed 671 px tall over a 373 px map. Its content viewport still measured 643 px, leaving the top and bottom clipped even at the scroll limits. Closing and reopening at 1280×480 gave a 351 px pop-up with 323 px of scrollable viewport. The same mixed file on the base produced two entries and a 347 px box. With 40 stand-outs I also saw overflow on the base. The target now fits that list on initial open, but retains the old height after a wide-to-wide resize. The map resize listener changes Leaflet's defaults while `onWidth` returns before updating the open wide pop-up. Refit the open pop-up after the map has its new dimensions. Extend the existing frame resize test to shrink the height while staying wide, verify the open box fits and its last entry is reachable, and retain its place in the address.

- Verdict: changes required

## Reply, round 2

- Target: `303488e28442c51e6981345d44b380abfa385e6c` -> `0049f56ea22bf95d8b320fd3db9db7caeb798de3` (one new commit after `47da62d`).
- RMRL-01, fixed: the map's resize event now sets the height a pop-up may have and, on a wide screen, fits an
  open one again (`refit`). It is skipped while the page is laid out for print. The changed test shrinks a wide
  map with a 40-name pop-up open: it stays open and inside the map, its last name can be reached, and its place
  stays in the address. It fails on `47da62d` at 1280 px.
- The test shrinks the map itself, which fires the same event. I also resized a real window, 800 to 480 px and
  back, at 1280 and 390 px wide on the Oakland and Mountain View pages: every pop-up fitted.
- `make check`: 2,015 passed at the target.

## Review, loop route-map-risky-line-1, round 2

- Reviewer: `walkbike-reviewer`
- Target reviewed: `303488e28442c51e6981345d44b380abfa385e6c` -> `0049f56ea22bf95d8b320fd3db9db7caeb798de3`
- **RMRL-01 · Fixed.** I repeated the eight-intersection probe in Chrome on the demo school map at the base, `47da62d` and `0049f56`. I kept the street open and shrank the frame from 1280×800 to 1280×480. Round 1 left the 671 px box clipped. The target refitted it to 351 px within the 373 px map. The same pop-up stayed open, its street tag stayed in the address and scrolling to the end exposed the last intersection fully. Growing the frame restored the larger box.
- A 40-name list also stayed inside the map with its last entry reachable across wide-to-wide and phone-to-wide resizes. I used synthetic host lists and relied on the implementer for the real-city checks.
- Passed in a detached clone with `uv sync --locked --offline`, `make check TEST_WORKERS=3` (2,015 passed, 10 warnings, 95.99% coverage) and `git diff --check` across the full range.
- Open findings: none
- Verdict: accepted
