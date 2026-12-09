# Review: map-desktop-open

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `60da51a` -> the commit that adds this file (its parent,
  `858a997`, holds the change)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-desktop-open-1`, round 1 of at most 3 (the cap is
  per loop; a further loop, `map-desktop-open-2`, starts only when the user
  says so)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 06:34`

## Handoff, round 1

- Tier: Standard (changed layout and keyboard behaviour on the route map)
- Source: geoff-davis/bike-safety-ca#223, filed from the 2026-12-08 site
  review. The user asked for it to be fixed here.
- Intended behavior and acceptance criteria:
  - At desktop width (over 760 px) the route map opens with the Layers panel
    closed behind a Layers button, and the base-map choice collapsed to its
    Base map button, as on phones.
  - The Key stays open at desktop width: the redesign spec says "Key open
    by default, bottom left" (section 7). Phones keep it closed, as before.
  - The two buttons share one row at the top right (Base map, then Layers);
    the open panel hangs under the row, right-aligned with it.
  - The Layers button opens and closes the panel. A press elsewhere or
    Escape closes it, on every screen (before, only on phones). Escape with
    Layer help open closes the help only; the next Escape closes the panel.
  - In a small window the open Key keeps below the open panel and never
    covers it, the base-map button, the scale, credits or zoom buttons.
  - The trips key's unlabelled middle step is gone: Few, then Many.
- Changed areas: `src/walkbike_routes/report/map.html` (CSS for the
  top-right row and the button, base-map control `collapsed:true`, outside
  press and Escape handlers, `helpOpener`, `fit()`'s key room, the trips
  key); `tests/test_map_page.py` (`LAYOUT`, `SMALL_WINDOW`, `HELP` and the
  resize test's `wide` check).
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `scripts/fails_on_base.sh 60da51a` on the laptop, resize, small-window and help tests | working tree vs `60da51a` | 9 passed on the working tree; on `60da51a` 4 fail: the laptop test (both sizes, "the layers start open") and the resize test (both starts, "no Layers button, or the layers open") | implementer |
  | `pytest -n 8 tests/test_map_page.py tests/test_report.py` | `858a997` | 140 passed | implementer |
  | `make check` | `858a997` | 1,485 passed; 347 lines missed | implementer |
  | Headless screenshots of the demo school map at 1280 x 800 (closed and open) and a probe at 900 x 490 | `858a997` | Layers and Base map side by side, panel under them; at 900 x 490 the Key (top 300) clears the open panel (bottom 285) | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | Layers closed at desktop start | `LAYOUT` | caught on base | |
  | Base map collapsed at start | `LAYOUT` | not exercised on base (the laptop test uses tiles, so the control exists; the earlier assertion fails first) | |
  | Button opens panel; panel under the button | `LAYOUT` | new | |
  | Escape closes the panel, focus to the button | `LAYOUT` | new | |
  | Escape with help open leaves the panel open | `HELP` | new | before, on phones, one Escape closed both |
  | Key clears the open panel in a small window | `SMALL_WINDOW` (900 x 490 failed before the `fit()` change) | caught during development | |
  | Crossing 760 px keeps the panel closed | resize test `wide` | caught on base | |

- Settled decisions (do not re-report): the Key stays open at desktop width
  (spec section 7). A press on the map closes the panel at every width, like
  More options.
- Known limitations and out of scope: bsc#219 and bsc#222 (priority names)
  are a separate slice. Not exported or published.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Reviewer verdict, round 1

Loop `map-desktop-open-1`, round 1, Standard. Reviewed
`60da51a00889e93ad1b47086e296434f1d02732a` →
`ae017ba85343c6194eeaefc231f92af54e068b7a`.
**Accepted at `ae017ba85343c6194eeaefc231f92af54e068b7a`.**

- The baseline and target Chromium probe confirmed that the two
  desktop controls now start collapsed, with Base map before Layers.
  The Key starts open on desktop and closed at phone widths. The
  trip legend has exactly two swatches, Few and Many. These changes
  address the opening and legend behavior in
  [issue #223](https://github.com/geoff-davis/bike-safety-ca/issues/223).
- On the target, opening Layers places its panel under the right
  edge of the control row, including Zoom on phones. Outside
  pointer presses close it. With Layer help open, the first Escape
  closes help and returns focus to Layer help. The second closes
  Layers and returns focus to the Layers button. These checks passed
  at both desktop sizes and the phone width tested.
- A separate geometry probe found no overlap between the open Key
  and the other controls at twelve desktop window sizes, down to
  a requested 761 by 390 pixels. The six selected laptop and
  small-window test cases passed.
- `git diff --check`, `uv sync --locked`, and `make check` passed.
  The full suite passed 1,485 tests with 95.64% coverage and 347
  lines missed.
