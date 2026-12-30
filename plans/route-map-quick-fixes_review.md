# Review: route-map-quick-fixes

## Current state

- Status: accepted at `b97ebb951ee50580ba5b66209c461f2de7dd584f` in round 2
- Next action: pull request; the user says when to merge
- Review target: `56c39d464f48a7b37f0a6b3817e8dab1cec2bc42` -> `b97ebb951ee50580ba5b66209c461f2de7dd584f`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-map-quick-fixes-1`, round 2 of at most 3
- Implementer: a Claude session without a Herdr pane; it polls this file, so
  write the verdict here and send no prompt
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-30 21:36`

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria:
  1. `#showexposure` starts checked. A link that names layers shows exactly
     those; one that names none shows the opening layers.
  2. The layer has one name on the map, "Priority places": checkbox, key,
     panel, print view, Layer help, guide. The link token `risk`, the guide's
     heading anchor, the method page and the report's headings are unchanged.
  3. Every shipped config opens at its full limit, in both modes.
  4. A view with no priority places says so, and offers the next longer limit
     of the same mode and route model that has some. A view whose lists were
     never made (another route model, driving) never claims none. The new
     `judged` field on each run says which.
  5. The panel order: tiles, one line, priority places (first five, or all on
     request; the choice lasts through mode, limit and layer changes), figures
     and caveats, barriers, crash link, then the folds. No caveat is lost.
  6. Driving, Model agreement and Car overlap each have a visible line; the
     last two are tied to their checkbox with `aria-describedby`.
  7. A phone's lowered sheet still shows the headline, notice and a row naming
     the first list; everything else in it stays inert.
- Changed areas: `report/map.html`, `report/map.py` (`_exposure`),
  `config/*.yaml`, the guide, README, `docs/adapting.md`.
- Verification: `make check` at the head's files: 1987 passed. New tests
  fail on the base (`scripts/fails_on_base.sh`): 8 of 8 in
  `test_map_page.py`, and 12 of 16 cases of the config test (the other
  four configs already opened at the full limit).
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | layer starts on; named layers win | `test_priority_places_start_on_and_a_link_to_one_opens_it` | caught | |
  | few or all; the choice lasts; folds back | `test_the_panel_opens_with_a_few_priority_places_and_keeps_the_readers_choice` | caught | desktop and phone |
  | none here; longer has some; none longer; never made | `test_a_view_with_no_priority_places_says_so_and_offers_longer_trips` | caught | |
  | `judged` | `test_only_the_main_route_models_lists_are_marked_as_made` | caught | |
  | opening limit is the full one | `test_a_shipped_study_opens_each_map_on_its_full_limit` | caught | |

- Settled decisions (do not re-report): the layer starting on reverses an
  earlier choice, on purpose. (Round 1's text also kept the alternating short
  list; round 2 replaces that, see below.)
- Known limitations and out of scope: a finished run's page takes its opening
  limit from the run's saved settings, so changing a config alone does not
  move it. Barriers wording, crash layers and the Draft label are not here.

## Review, loop route-map-quick-fixes-1, round 1

- Reviewer: `walkbike-reviewer`
- Target reviewed: `56c39d464f48a7b37f0a6b3817e8dab1cec2bc42` -> `b6c3e2718432c9df9f216f7ed8fd1d43519fe528`
- Checks run in the detached clone: `uv sync --locked`, `git diff --check` over
  the slice and `make check TEST_WORKERS=3` passed (1,987 tests, 95.99%
  coverage). I also tested the demo in Chrome at phone sizes, including
  changes between walking, biking and driving with the sheet lowered.
- Evidence reused: the handoff's condition inventory for the acceptance cases.
- Verification limits: synthetic demo maps and Chrome phone emulation.
  The shipped config changes were checked through the config tests.
- Verdict: changes required

### RMQF-01 — Medium, blocking. Filters clips Print on a landscape phone

`src/walkbike_routes/report/map.html:121-122,137,152,253-255`. Open the
school map from the `compared` fixture in `tests/test_map_page.py` with
Walking selected. At 568 × 320, open Filters so both Model agreement and
Car overlap show. The two new descriptions push Print below the bottom
of the screen. This regresses access to a control while adding the visible
explanations in criterion 6.

I ran the same touch probe against both templates with the same demo
inputs. The base showed the full 44 px Print button at y=275–319. The
target put it at y=314–358, leaving only 6 px visible. A hit test at its
center returned no element. Swiping up inside Filters and scrolling the
wheel there left both scroll offsets at zero. At 640 × 360 Print also
moved from y=302–346 on the base to y=341–385 on the target.

The phone page has scrolling disabled and `#more` has no height limit
or scroll area. Fit Filters to the space below the header and allow its
contents to scroll, keeping the touch targets and both descriptions.
Test that a reader on a 568 × 320 screen can bring the whole Print button
into reach and press it with both comparisons available.

## Finding ledger, round 1

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| RMQF-01 | Medium | Yes | `map.html` phone Filters | open | Chrome touch probe above, 568 × 320 and 640 × 360 |

## Handoff, round 2

- Target: `56c39d464f48a7b37f0a6b3817e8dab1cec2bc42` -> `b97ebb951ee50580ba5b66209c461f2de7dd584f`; the one new
  commit since round 1 is `b97ebb9`.
- RMQF-01, fixed. Confirmed first: at 568 × 320 the box ran past the screen.
  `moreRoom()` ends the box 8 px above the bottom of the window, and it
  scrolls; it is sized again when the window or the header changes. The box
  also no longer wraps into a second column, which the limited height would
  have caused. Test:
  `test_everything_under_filters_can_be_reached_on_a_short_screen`, at
  568 × 320, 640 × 360, 320 × 568 and a wide window 300 px high. It scrolls
  the box from script and hit-tests its last control; it does not swipe.
- New in this round, a change of requirement: the short list and the print
  view's list now follow `site.json`'s merged order (by unrounded score,
  streets first on a tie), so the map and a site's page name the same first
  places. Each listed place carries `score`. A page whose places have none
  alternates streets and crossings as before. Test:
  `test_the_first_places_are_those_of_site_json_in_its_order`.
- Evidence: `make check` at the target's files: 1992 passed. All five new
  cases fail on `b6c3e27` (`scripts/fails_on_base.sh`).

## Finding ledger, round 2

| ID | Status | Fix commit | Test |
| --- | --- | --- | --- |
| RMQF-01 | fixed, to be verified | `b97ebb9` | `test_everything_under_filters_can_be_reached_on_a_short_screen` |

## Review, loop route-map-quick-fixes-1, round 2

- Reviewer: `walkbike-reviewer`
- Target reviewed: `56c39d464f48a7b37f0a6b3817e8dab1cec2bc42` -> `b97ebb951ee50580ba5b66209c461f2de7dd584f`
- **RMQF-01 closed.** I repeated the Chrome touch probe on the base,
  round 1 and this target with the same demo school and both comparisons
  visible. At 568 × 320, round 1 left only 6 px of Print visible. On this
  target, a swipe scrolled Filters 69 px and brought the entire 44 px button
  into view at y=245–289. At 640 × 360 it scrolled 94 px and showed Print
  at y=247–291. A tap at the center reached Print at both sizes, as on the
  base. The wheel also scrolled Filters. I verified the last item remained
  reachable after rotating with Filters open and at 1280 × 300.
- The demo's combined Walking and Biking lists matched the first five
  entries for each mode from `site_export.priority` in both the panel and
  print view. A separate probe with equal scores and two scores one
  floating-point step apart preserved street-first ties and the finer
  ordering. Removing scores restored the previous alternating order.
- Checks passed in the detached clone: `uv sync --locked`, `git diff --check`
  over the slice and `make check TEST_WORKERS=3` (1,992 tests passed,
  95.99% coverage).
- Verification limits: synthetic maps in Chrome touch emulation. The tap
  probe intercepted the Print click before the system dialog.
- No open findings.
- Verdict: accepted
