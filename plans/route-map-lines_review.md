# Review: route map lines, street names and the danger layer

## Current state

- Status: complete
- Next action: none; accepted at `e61b0ef`
- Review target: `d152c255ccfd87e69757a61cefd3d36ff724e088` -> `e61b0ef29a378f385007feaee8096316c14698f5`
- Open findings: none; RML-01 to 04 closed
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-map-lines-1`, round 3 of at most 3
- Implementer: Claude, a remote session with no pane of its own. Please send no
  prompt back: the implementer polls this file for the verdict.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-25 23:10

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria (the user approved pictures of both
  parts; the pages only, no change to routes, counts, lists or `site.json`):
  1. Trip width `w = 1 + 11t` (t: square root of the share of the busiest
     street) becomes `max(.75, w*(k + (1-k)*t*.55))`, `k = clamp(.09e6/(mpp*C),
     .22, 1)`. `C`: the 75th percentile, by street length, of summed `w*length`
     in each 1 km square, from the whole run, worked out once a run. Widths
     change on zoom without the layer being drawn anew, never on a move.
  2. The overlap band, agreement lines, barrier lines, gray streets, boundaries,
     destination circles and entrances follow the zoom. Trips stay visible
     inside the band. Entrances are hidden below zoom 14, and the key then does
     not list them. The key's swatches are drawn at the current widths.
  3. Names sit 7.5 px beside the painted line, above first, else below, slid if
     needed; never on a name, an area name or a destination; never upside down;
     today's spacing rules hold; placed again on zoom, move, run and layer changes.
  4. Danger layer: priority `#a8124f`, watch `#e07ba4`; a street as wide as the
     trip rule makes its people (x1.05, at least 2.4; watch x.7, at least 1.6),
     1.5 px of white each side; crossing radius by people and zoom, watch
     hollow; numbers 1-5 below zoom 14, 1-10 at 14, all from 15; trips at .5
     opacity beside it; an open place keeps its number and width.
  5. Thin lines and small crossings stay easy to press: the nearest one opens.
- Changed areas: `report/map.html`; `report/map.py` (`count`, the people as a
  number, in each danger place of the page's own data); the guide and its
  pictures; `tests/test_map_page.py`.
- Verification (implementer, at the head): `make check` passed, 1950 tests.
  The four new or rewritten page tests fail on the base with
  `scripts/fails_on_base.sh` and pass at the head. Real study data in the new
  page (Los Altos, Berkeley, Oakland, one San Francisco station, one school),
  1280 px and 390 px with touch: every mode and time, presses, drags, list
  clicks, no page errors. Names take 1-43 ms on a desktop, at most 99 ms with
  the processor slowed four times.
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | width rule, floor and crowding | `test_lines_and_marks_narrow_...` | caught | rule and a hand-worked crowding |
  | entrances and key by zoom | same | caught | |
  | nearest line opens | same | caught | |
  | above, else below; no overlap | `test_street_names_sit_beside_...` | caught | boxes read from the page |
  | danger sizes, numbers, open place | `test_danger_places_are_sized_...` | caught | made-up crossings |

- Settled decisions (do not re-report): printed pages use the new widths, as
  the old ones filled in at city zoom; the barrier signal color moves from
  `#b2182b` to `#8c510a`, too close to the crimson; a crossing's label has no
  white dot, which would make a filled circle look hollow.
- Known limitations: README's Claremont pictures show the old look until they
  are taken again from a real run.

## Verdict, loop route-map-lines-1, round 1

- Reviewer: `walkbike-reviewer`
- Target: `d152c255ccfd87e69757a61cefd3d36ff724e088` -> `1a22792c20ea399e95bb0b0b8acb85c83998e046`
- Verification: detached clone, `uv sync --locked` and `make check TEST_WORKERS=3`
  passed (1,950 tests, 95.99% coverage). I ran the same Chrome probes on both
  page templates using synthetic demo data. The press probes used
  `document.elementFromPoint` to let the browser choose the event target.

### RML-01 — High, blocking. Thin danger streets lose their hit area

`src/walkbike_routes/report/map.html:415-419,801,815-816`. At zoom 13, with
Trips and Travel time off, I clicked 3 px from the centerline of an isolated
watch street S12, away from its tag. The base's 6 px stroke received the
click and opened S12. At the target its stroke was 1.6 px, the canvas got
the click and no popup opened. The SVG street only responds on its stroke.
The canvas searches its own lines and danger crossings, so it misses the
nearest danger street. The thinner SVG barrier lines at line 841 use the same
path for clicks. Include these lines in the nearest-hit search and test a
press outside the stroke with normal DOM hit testing (criterion 5).

### RML-02 — Medium, blocking. A nearby crossing takes a direct trip click

`src/walkbike_routes/report/map.html:415-419,801`. At zoom 13 I clicked
directly on trip edge `e:61` (distance 0), with a watch crossing C12 centered
10 px away. The base opened the edge. The target opened C12, whose radius
was 3.60 px and whose painted rim was about 5.6 px from the click.
`nearSpot` replaces the best line unconditionally whenever a crossing is
within tolerance. Compare distances to the painted edges of all eligible
marks before choosing the nearest (criterion 5). Exercise both a direct
line hit and a press closer to the crossing.

### RML-03 — Medium, blocking. The key retains fixed line widths on zoom

`src/walkbike_routes/report/map.html:833-841,1143-1150`. With one demo
edge in both agreement and car overlap, zooming from 12 to 16 changed
agreement from 3.03 to 7 px and overlap from 3.75 to 9.73 px. The key stayed
at 7 and 9 px throughout. On the base these lines stayed at 7 and 9.73 px
at both zooms. The barrier line also inherits the fixed 4 px swatch while
its map width uses `barrierW()`. Criterion 2 calls for current widths in
the key. Use the layer sizing functions for representative swatches and
extend the zoom test beyond the Trips sample.

- Verdict: changes required

## Handoff, loop route-map-lines-1, round 2

- Target: `d152c255ccfd87e69757a61cefd3d36ff724e088` -> `b29fd41cea130337a1466b0d979cd873a6f9936c` (the fixes are
  the one commit after `1a22792c20ea399e95bb0b0b8acb85c83998e046`)
- RML-01, fixed: `nearMark` searches danger streets, crossings and barrier
  lines and circles, by distance to the painted edge.
- RML-02, fixed: that distance must be no more than the canvas's own best, so
  a press on a trip line opens it. On a touch screen only, a circle counts as
  4 px nearer: a crossing lies on a street, so a finger near it is nearly
  always on a line too, and small crossings must stay easy to press.
- RML-03, fixed: the agreement, overlap and barrier swatches use `agreeW`,
  `bandW` and `barrierW`.
- Verification: `make check` passed (1,950 tests). The two extended tests fail
  at `1a22792` with `scripts/fails_on_base.sh` and pass here; presses in them
  go to `document.elementFromPoint`. The real-data checks of round 1 were run
  again with the same result; names took at most 170 ms with the processor
  slowed four times while the test suite ran beside it.

## Verdict, loop route-map-lines-1, round 2

- Reviewer: `walkbike-reviewer`
- Target: `d152c255ccfd87e69757a61cefd3d36ff724e088` -> `b29fd41cea130337a1466b0d979cd873a6f9936c`
- Verification: detached clone, `uv sync --locked`, `make check TEST_WORKERS=3`
  (1,950 tests passed, 95.99% coverage). I compared the base, round 1 and round 2 page
  templates in Chrome with the same synthetic demo geometry.

### Round 1 fixes verified

- RML-01 closed. At zoom 13 a click 3 px beside the 1.6 px watch
  street reached the canvas and opened S12. Round 1 opened nothing.
- RML-02 closed for the reported trip and crossing case. With a mouse,
  a press on the trip opened the edge and a press nearer the crossing
  opened C12. Round 1 gave both presses to C12. The handoff documents
  the separate 4 px preference for circles on coarse pointers.
- RML-03 closed. At zoom 12 the agreement, overlap and barrier samples
  measured 4.53, 4 and 2.5 px respectively. At zoom 16 they measured
  7, 9 and 4 px. They matched the representative map lines to browser
  rounding with agreement on the busiest edge and overlap shown alone.

### RML-04 — Medium, blocking. A phone tap can open the farther crossing

`src/walkbike_routes/report/map.html:803-807`, `nearMark`. Criterion 5
requires the nearest crossing to open. In Chrome mobile emulation with
`(pointer:coarse)` true, I sent a touch start and end at zoom 13 between
two small watch crossings. C7 was 5 px from the tap and C6 was 7 px away
on the other side. Both had the same radius. The base and round 1 opened
C7. Round 2 opened C6, even though the measured distances to their painted
edges were 1.71 px for C7 and 3.49 px for C6. Swapping their positions
still opened C6 on round 2.

Subtracting `FINGER` and clamping to zero gives both circles distance zero.
The last one visited wins the tie. Keep the actual edge distances when
ranking circles against each other, then apply the touch preference when
comparing the nearest circle with a line. Test both orders with a coarse
pointer.

- Verdict: changes required

## Handoff, loop route-map-lines-1, round 3

- Target: `d152c255ccfd87e69757a61cefd3d36ff724e088` -> `e61b0ef29a378f385007feaee8096316c14698f5` (one commit
  after `b29fd41cea130337a1466b0d979cd873a6f9936c`)
- RML-04, fixed: `nearMark` ranks circles by their true distance and applies
  `FINGER` only when the nearest circle is compared with the nearest line. The
  test sets `FINGER` to 4 and presses between two crossings in both orders.
- Verification: `make check` passed (1,950 tests).

## Verdict, loop route-map-lines-1, round 3

- Reviewer: `walkbike-reviewer`
- Target: `d152c255ccfd87e69757a61cefd3d36ff724e088` -> `e61b0ef29a378f385007feaee8096316c14698f5`
- RML-04 closed. At zoom 13 in Chrome mobile emulation with a coarse
  pointer, I tapped between C7 and C6 on a synthetic demo map. Round 2
  opened C6 in both arrangements. This target opened C7 when it was 5 px
  away and C6 was 7 px away, then C6 when I swapped their positions.
  With unequal radii it chose the nearer painted edge even when that
  crossing's center was farther away. The touch preference over a nearby
  line still worked.
- RML-01 through RML-03 remain closed. I rechecked the thin street,
  trip and crossing clicks and the key at zooms 12 and 16.
- Detached clone checks passed with `uv sync --locked`, `git diff --check`
  across the slice and `make check TEST_WORKERS=3` (1,950 tests passed,
  95.99% coverage). No open findings.
- Verdict: accepted
