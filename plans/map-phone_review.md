# Review: map-phone

The phone layout of the route map (#122, redesign spec section 14, "Phone — routes map").

## Current state

- Status: ready for reviewer (round 2)
- Next action: walkbike-reviewer verifies PHN-10 (loop map-phone-3, round 1)
- Review target: `2f0d78f` -> `4115163` (map-phone-3 checks `4ad5883` -> `4115163`)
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

## Reviewer verdict, loop map-phone-1, round 1

Target `2f0d78f08de6cb2fb62fb37f72cf5a761e0aac30` to
`7c59fa1cd9604ce5e83da176867746324fd1dc94` (Standard).
Changes requested.

### PHN-1 (Medium, blocking)

`src/walkbike_routes/report/map.html:127–146`, `:305` and `:540–546` size
the peek and the Layers panel without enough space for their neighboring
controls. At 568 × 320 in Chrome, the demo school's 44 px list shortcut
started at y=317, leaving 3 px visible in the collapsed sheet. Even with
Layers closed, the center of zoom-out hit the sheet. At
320 × 568 with Layers open and the sheet still collapsed, the zoom stack
ran from y=379 to y=471 and the sheet began at y=398, covering zoom-out.
Keep the advertised list and zoom actions reachable in the phone layout.

### PHN-2 (Medium, blocking)

At `src/walkbike_routes/report/map.html:115–126`, opening Layer help can
use more than the entire viewport while page scrolling is disabled. On
the demo school map at 320 × 568, open Layers and then Layer help. The
map height became zero and the last help description ended at y=689.
A touch swipe left page scroll at zero. The same swipe on `2f0d78f`
scrolled 240 px and brought the last help description into view. Give
the help content a scrollable region within the phone viewport.

### PHN-3 (Medium, blocking)

`src/walkbike_routes/report/map.html:828–834` updates the CSS peek then
returns whenever the new width stays on the phone side of the breakpoint.
It skips resizing and auto-panning an open popup around the new peek.
On the demo school map at 390 × 700, pan S1 near the bottom of the visible
map and open its popup. The popup bottom was y=497 and the peek began at
y=530. Rotate to 700 × 390. The popup stays open and in the link, but its
bottom moves to y=342 while the sheet starts at y=265, covering 77 px of
the popup. The same rotation on `2f0d78f` left the popup fully visible.

### PHN-4 (Medium, blocking)

`src/walkbike_routes/report/map.html:769–777` sets `dragged` at the end
of a drag and clears it only on the next click. A native Chrome touch
drag raised the sheet and emitted pointer-up without a click. The first
Enter on the focused handle then generated a trusted click but left the
sheet raised. The second Enter lowered it. Scope click suppression to
the drag so the next independent activation works.

### PHN-5 (Medium, blocking)

At `src/walkbike_routes/report/map.html:130–135` and `:735–743`, the
collapsed sheet clips the full panel while its hidden controls remain
in the tab order. At 390 × 700, focus the handle and press Tab twice.
The second Tab reaches Model details and scrolls the collapsed panel
347 px, removing the title and list shortcut from the peek while the
handle still reports the panel as lowered. Keep the peek’s keyboard
navigation within the controls offered in that state.

### PHN-6 (Medium, blocking)

`src/walkbike_routes/report/map.html:828–834` closes Layers before
rebuilding Layer help. The visibility test at `:866–870` then drops all
the layer definitions. Start at 1,280 × 800 with Layer help open and
Close focused, then resize to 390 × 700. The target keeps the panel and
its focus, but the topics drop from eight to four and lose Trips,
Travel time, Where routes meet traffic danger, and Barriers. `2f0d78f`
kept all eight. Pressing Enter on Close then left focus on the page body
because the opener was hidden. The base restored focus to Layer help.
Preserve the topics for available layers and a visible focus return
target when the Layers panel closes during a width change.

### Verification

- At 390 × 700, Chrome opened Filters with the guide, Copy link and
  Print, opened the Key across the foot of the map and hid the credits,
  and opened the lists from the peek. Tapping a place lowered the sheet
  and opened its popup with the matching share-link state.
- A touch swipe scrolled the phone's control row 119 px to reach Filters.
  At 1,280 × 800 the Layers panel's bounds and zoom corner matched the
  base.
- The three demo maps' data blocks matched the base byte for byte.
- `make check` passed lint and type checks. One test run terminated
  before completion. The completed rerun finished with 1,390 tests
  passing and three hitting the 60 s test timeout, the two rebuild
  comparisons and the cold-cache scoring-progress test below.
- Both serial-versus-parallel rebuild comparisons passed on the base and
  target with a 180 s diagnostic timeout. The target's six-destination
  case took 77.5 s in that run.
- The cold-cache scoring-progress test passed in isolation on both
  revisions with a 150 s diagnostic timeout. Its target run took about
  20 s.
- `git diff --check` passed for the full target.

## Loop map-phone-2

map-phone-1 reached its 60-minute limit before round 2 was sent. The user
approved a new loop.

- Loop ID and round: `map-phone-2`, round 1 of at most 3 (it verifies the
  map-phone-1 findings, using the round 2 handoff below)
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Started (UTC): 2026-12-08 03:04; expires (UTC): 2026-12-08 04:04
- Target: `7c59fa1` -> `4ae2ab1` for the fixes; the whole slice is `2f0d78f` -> `4ae2ab1`

## Handoff, round 2

- Target: `7c59fa1` -> `4ae2ab1` (the fix commit; the handoff, the guide text and
  the pictures follow it, exempt).
- Expires (UTC): 60 minutes from the round 2 prompt, as the prompt states.
- Note: herdr crashed between rounds, and `/tmp` ran out of inodes; the user
  cleared `/tmp/walkbike-review` (finished loops only) and
  `/tmp/pytest-of-geoff`. Please delete each review snapshot after its verdict.
- Fixes, one per finding (all in `src/walkbike_routes/report/map.html`):
  - PHN-1: the peek is sized to its contents after each panel draw and
    resize (`sizePeek`). It keeps the headline, the count and the row for
    the lists, and drops the notice line (`#sheet.tight`) when the map
    would otherwise keep less than 64px above it. Layers and the zoom
    buttons (now side by side) share one 44px row at the top right, so
    nothing in that row reaches the sheet. The open Layers panel hangs
    under the row. It is drawn above the sheet and the Key (as the open Key
    is) and runs at most to the map's foot. A press elsewhere closes it.
  - PHN-2: on a phone `#help` scrolls in its own box (at most 45% of the
    screen's height), so the map keeps its room.
  - PHN-3: a resize that stays on the phone side sizes the peek again, then
    `refit()`. That updates an open pop-up with Leaflet's own animated
    auto-pan held off (a cut-short glide was what left it part hidden),
    pans it clear of the peek, and repeats once 150ms later, after
    Leaflet's own resize. Phone pop-ups are also capped at the height left
    above the peek (`maxHeight`), so a turned phone can show one whole.
  - PHN-4: only a click with `detail > 0` within 500ms of a drag's end is
    passed over, so the next keyboard or later tap press always counts.
  - PHN-5: lowered, every panel child outside the peek (`h2.pt`, `.tiles`,
    `.ph`) is `inert` (`peekOnly`, run on each draw, each raise and lower,
    and each width change). Raised, nothing is.
  - PHN-6: `helped()` counts a layer's label by its own display, like those
    under More options, so a closed Layers panel no longer hides its
    topics. Closing the help sends focus to Layer help, or on a phone with
    the layers closed, to Layers (`helpOpener`).
- New and changed tests (`tests/test_map_page.py`):
  - `test_a_short_phone_screen_keeps_the_lists_and_buttons_in_reach` at
    568×320 and 320×568. It checks that the row for the lists is wholly in
    the peek, that zoom in, zoom out and Layers are hit-tested with Layers
    closed and open, that the open layers are on top and on screen, and
    that the help ends within the screen with at least 40px of map left
    (PHN-1, PHN-2).
  - `test_a_phone_turned_on_its_side_keeps_the_open_popup_clear_of_the_sheet`
    puts S1 just above the peek at 390×700, opens it, then turns to 700×390
    (PHN-3).
  - `PHONE` adds a drag with no trailing click followed by a keyboard press
    (PHN-4), and checks the keyboard reaches only `.ph` controls when
    lowered and Model details when raised (PHN-5). Layers and zoom are
    checked as one row.
  - The `RESIZE` crossing test checks that the help's topics are the same in
    every state and that closing the help leaves focus on a visible control
    (PHN-6).
- Verification: `uv run pytest tests/test_map_page.py`: 70 passed. The phone,
  short, turned and crossing tests with "DejaVu Sans" first: 12 passed. The
  turned test passed 3 of 3 in a row. `make check` on the fix tree: 1396
  passed, coverage 95.63%. With `map.html` from `7c59fa1`, the new tests failed
  (3 of 3) with the reviewer's symptoms: at 568×320, "the row for the lists is
  cut: 317,361,218,320"; at 320×568, "zoom-in is covered with the layers open";
  turned, "the sheet covers 282 px of the pop-up".
- Docs: "On a phone" says Layers is beside the zoom buttons; the phone
  picture is retaken.

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| PHN-1 | Medium | yes | map.html sheet and top-right row | fixed | `4ae2ab1`; short-screen test |
| PHN-2 | Medium | yes | map.html `#help` | fixed | `4ae2ab1`; short-screen test |
| PHN-3 | Medium | yes | map.html `onWidth`/`refit` | fixed | `4ae2ab1`; turned-phone test |
| PHN-4 | Medium | yes | map.html grip click | fixed | `4ae2ab1`; `PHONE` |
| PHN-5 | Medium | yes | map.html `peekOnly` | fixed | `4ae2ab1`; `PHONE` |
| PHN-6 | Medium | yes | map.html `helped`/`helpOpener` | fixed | `4ae2ab1`; `RESIZE` |

## Reviewer verdict, loop map-phone-2, round 1

**Changes requested.** Standard. Reviewed the fixes from
`7c59fa1cd9604ce5e83da176867746324fd1dc94` to
`4ae2ab16c365e5c7420a35edd399fce9bfcbd183`. The whole slice starts at
`2f0d78f08de6cb2fb62fb37f72cf5a761e0aac30`.

- PHN-1's short-screen list row and map buttons passed at both reported sizes.
  At 390 × 700, PHN-5's native Tab sequence reached the list shortcut, then
  skipped the clipped panel controls and left the panel at scroll position 0.
  For PHN-6, all eight help topics and the Close button's focus survived
  resizing from 1280 × 800 to 390 × 700. Enter returned focus to Layers.
- `uv sync --locked`, `make check` (1,396 tests passed, 95.63% coverage),
  and `git diff --check` passed. The same seven focused tests failed on
  the prior map template and passed on the target.
- The findings below use identical Chromium probes on both revisions
  with fresh offline maps of the made-up demo school.

### PHN-2 (Medium, blocking, still open at 568 × 320)

Layer help now scrolls with a touch swipe. At 568 × 320, open Layers,
open Layer help, then close Layers. The base help extended to y=538 and
the map had zero height. On the target the help ends at y=229 and the
map occupies y=230–320, but the collapsed sheet already starts at y=168
and covers the entire map. A hit test down its left edge finds no
reachable map surface. The help must leave usable map space.
`src/walkbike_routes/report/map.html:127`, `:129`, `:781`.

### PHN-3 (Medium, blocking, still open on shorter rotation)

At 390 × 700, pan S1 to just above the sheet and open its popup.
On the target, rotation to 700 × 390 leaves the popup fully visible.
Rotating the same starting view to 568 × 320 instead leaves the bottom
41 px of the popup behind the sheet (popup bottom y=209, sheet top
y=168). The base hid 94 px in the latter case. The 90 px minimum for
the popup content leaves it taller than the available space once the
popup frame is included. The open popup must fit above the sheet.
`src/walkbike_routes/report/map.html:332–333`, `:845–852`.

### PHN-4 (Medium, blocking, still open for a fresh pointer press)

At 390 × 700, a native touch drag raised the sheet and ended without
a click. The target accepts the subsequent Enter. In a separate run,
a new mouse pointerdown and pointerup on the handle produced a trusted
click with detail 1 about 124 ms after the touch pointerup. Both
revisions kept the sheet raised. A click from a new press must
activate the handle. The time window still consumes that click.
`src/walkbike_routes/report/map.html:786–794`.

### PHN-7 (Medium, blocking, regression in All sources)

At 390 × 700, tap All sources in the map attribution with the sheet
lowered. The base opens Sources and focuses its summary. The target
leaves focus on the attribution link while Sources is open inside an
inert section. The panel scrolls 526 px and takes the list shortcut
out of the peek. Following the attribution link must put focus on
an operable Sources summary.
`src/walkbike_routes/report/map.html:374–376`, `:773–778`.

### PHN-8 (Medium, blocking, regression on wide-to-phone resize)

At 1280 × 800, place S1 about 150 px right of the map center and open
its popup. Resize to 390 × 700. The base pans the popup inside the map
with its right edge at x=385. On the target, its right edge is at
x=518, clipping 128 px of the popup, including its close control.
`refit()` disables Leaflet's automatic pan and supplies only a
vertical adjustment. An open popup must stay operable across the
breakpoint.
`src/walkbike_routes/report/map.html:845–858`.

### PHN-9 (Medium, blocking, regression in the initial fit)

Open the demo school without a fragment at 568 × 320. The default
route line and travel-time square extend to y=106 and y=118 in map
coordinates. Both were visible above the base sheet, whose top was
at y=132 in map coordinates. The target fits the map with the initial
102 px peek estimate, then the measured 152 px peek moves the sheet
top to y=82 and obscures both features. The initial fit must use
the final peek.
`src/walkbike_routes/report/map.html:309–321`, `:751`, `:780–784`.

## Handoff, loop map-phone-2, round 2

- Target: `4ae2ab1` -> `4ad5883`. The handoff and retaken guide pictures
  follow it, and are exempt.
- Fixes (all in `src/walkbike_routes/report/map.html`):
  - PHN-2 and PHN-3: a new lowest state for the peek, `#sheet.min`: only the
    handle shows. `sizePeek` uses it while a pop-up is open that would not
    fit above the usual peek, and while the map above the peek would
    otherwise be shorter than 64px. The second case is the help open on a
    short screen. The peek comes back when the pop-up or the help closes.
    On a phone the help's height is capped (`helpRoom`) so that at least
    80px of map stays above the handle. Phone pop-up content is capped at
    the map height less the peek less 90px for the pop-up's frame and tip,
    with a minimum of 60px (it was 90px less 50px).
  - PHN-3, continued: opening a pop-up on a phone now runs `sizePeek`, then
    `popupWidth`, then `refit`. `refit` first stops any pan Leaflet has
    under way (`map.stop()`).
  - PHN-4: every new pointerdown on the handle clears the drag's mark. The
    only click passed over is the one that ends the drag's own press.
  - PHN-7: on a phone, All sources raises the sheet (which lifts `inert`)
    before it opens Sources and focuses its summary.
  - PHN-8: `refit` moves the pop-up across as well as up or down, so it
    stays inside the map with its close button reachable.
  - PHN-9: after the first draw, a phone with no link in the address fits
    the study area again, using the measured peek.
- Settled decision, flagged for the reviewer: while a pop-up that needs the
  room is open on a short phone, the row for the lists is hidden under the
  handle. The handle still raises the sheet, and closing the pop-up brings
  the peek back. The pop-up gets the room because it is what the user just
  asked for.
- Tests (`tests/test_map_page.py`):
  - The turned-phone test is parametrized over 390×700 -> 700×390,
    390×700 -> 568×320 (PHN-3), and 1280×800 -> 390×700 with S1 150px
    right of centre (PHN-8). It checks that the pop-up lies inside the map
    and clear of the sheet, and hit-tests its close button. It now turns
    off the sheet's CSS transition, as the other phone tests do: headless
    Chrome's virtual time does not run transitions.
  - The short-screen test checks the first view against the measured peek
    (PHN-9). It then opens the help, closes Layers, and requires at least
    60px of map above the sheet with at least 20 touchable map points
    (PHN-2).
  - `PHONE` checks a fresh tap just after a touch drag (PHN-4), and that
    All sources with the sheet lowered leaves focus on an operable Sources
    summary (PHN-7).
- Evidence on `4ae2ab1` (the reviewed page, with these tests):
  - The 568×320 turn fails with "the sheet covers 41 px of the pop-up", the
    reviewer's figure.
  - The wide-to-phone case fails with "the pop-up runs past the map: …518…",
    the reviewer's x=518.
  - The short screen fails with "the first view runs under the sheet:
    19,112,82", the reviewer's sheet top of 82.
  - `PHONE` fails with "a fresh tap just after a drag did nothing".
  - The PHN-2 and PHN-7 checks sit later in failing tests, so they did not
    run on `4ae2ab1`. The reviewer's round 1 reproductions stand for them.
- Verification: the phone, short, turned and crossing tests: 14 passed.
  `make check` on `4ad5883`: 1398 passed, coverage 95.63%.
- Known flake: `test_a_link_names_one_crash_mark_and_nothing_else` failed
  once ("a missing place kept a pop-up") with `4ae2ab1`'s `map.html`
  unchanged. It passed on every other run. It is not touched by this slice.

| ID | Severity | Blocking | Status | Test |
| --- | --- | --- | --- | --- |
| PHN-2 | Medium | yes | fixed | short-screen test |
| PHN-3 | Medium | yes | fixed | turned test, 568×320 |
| PHN-4 | Medium | yes | fixed | `PHONE` fresh tap |
| PHN-7 | Medium | yes | fixed | `PHONE` All sources |
| PHN-8 | Medium | yes | fixed | turned test, 1280×800 -> 390×700 |
| PHN-9 | Medium | yes | fixed | short-screen first view |

All six fixes are in `4ad5883`.

## Reviewer verdict, loop map-phone-2, round 2

**Changes requested.** Standard. Reviewed
`4ae2ab16c365e5c7420a35edd399fce9bfcbd183` to
`4ad5883e90c5022d07bcba3e9f041b75070144ff`.

- `uv sync --locked`, `make check` (1,398 tests passed, 95.63% coverage),
  and `git diff --check` passed. Eleven focused Chromium tests passed
  on the target. Five of those tests failed on the base template.
- PHN-2 and PHN-9 passed on the demo school at 568 × 320. The entire
  initial study view fits above the measured peek. With Layer help
  open and Layers closed, 79 px of map remained above the handle,
  a native touch swipe scrolled help, and closing help restored the
  list shortcut.
- PHN-3 and PHN-8 passed in the original resize scenarios. After both
  landscape turns and the 1280 × 800 to 390 × 700 breakpoint crossing,
  S1 remained in the link and the popup fit inside the map. The close
  button received a native tap on the target in all three cases.
- PHN-4 and PHN-7 passed at 390 × 700. A fresh trusted pointer click
  lowered the sheet after a native touch drag. Tapping All sources
  raised the sheet and focused the operable Sources summary.

### PHN-10 (Medium, blocking, regression after closing a popup)

Open S1 near the bottom of the visible map at 390 × 700, then turn
to 568 × 320. The target correctly shows the 28 px handle to make
room for the popup. Tap the popup's Close button. The popup disappears
and its place is cleared from the link, but the handle is still the
only part of the sheet after more than one second. The same failure
occurs after turning to 700 × 390. Running `sizePeek()` again after
the close restores the 152 px peek and its hit-testable list shortcut.

The same open–resize–close sequence on the base kept the list
shortcut available after dismissing the popup. A Chromium event trace
on the target showed that `map.hasLayer(e.popup)` was still true in
`popupclose` and the fading element measured 144 px. The layer was
gone at the 300 ms sample, but the peek was still 28 px. The handler
sizes the sheet while Leaflet is removing the layer, so the popup's
space is still reserved.

The settled interaction is to give the active popup room and restore
the peek on dismissal. Exercise that last step in the rotation test.
`src/walkbike_routes/report/map.html:329`, `:785–790`.

## Handoff, PHN-10 fix

- Fix in `4115163`: `sizePeek(closing)` leaves out the pop-up that
  `popupclose` names. Leaflet still has that pop-up on the map while the
  event runs, so it used to keep the handle-only peek.
- Test: the turned-phone test now taps the pop-up's Close button. After
  400ms it requires the row for the lists to be hit-testable again. On
  `4ad5883` it fails for both turns with "the peek stays at 28 px (was 28)
  after the pop-up closed". On the fix the phone, short, turned and crossing
  tests pass (14), and `make check` passes (1398 tests, coverage 95.63%).
- map-phone-2 used both of its Standard rounds. The user approved a new loop.

## Loop map-phone-3

- Loop ID and round: `map-phone-3`, round 1 of at most 3 (Small: it verifies
  one fix)
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Started (UTC): 2026-12-08 04:00; expires (UTC): 2026-12-08 05:00
- Target: `4ad5883` -> `4115163` (PHN-10); the whole slice is `2f0d78f` -> `4115163`

## Reviewer verdict, loop map-phone-3, round 1

**Accepted at `41151634d87ed16f3a5817d73c7e53e657fcd5a1`.** Small.
Reviewed `4ad5883e90c5022d07bcba3e9f041b75070144ff` to
`41151634d87ed16f3a5817d73c7e53e657fcd5a1`.
PHN-10 is fixed. No findings.

- The same 11 focused Chromium tests ran with both map templates.
  The base failed on both landscape turns because the peek remained
  at 28 px after the popup closed. All 11 passed on the target.
- A native touch tap on Close cleared S1 from the link on both
  revisions. On the target it also restored the 152 px peek and its
  list shortcut at 700 × 390 and 568 × 320. The independent Layer
  help probe kept the handle-only state while help was open and
  restored the list shortcut when help closed.
- `uv sync --locked`, `make check` (1,398 tests passed, 95.63%
  coverage), and `git diff --check` passed in the isolated snapshot.
