# Review: route-map-mode-switch

## Current state

- Status: complete
- Next action: none (accepted)
- Review target: `c689f1dd2430d67a680e0729f6993572f4adc1ef` -> `4b08cb3ce9251fb4a70c4e1e90be63eb8d75a6d0`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-map-mode-switch-1`, round 3 of at most 3
- Implementer: Claude, a remote session with no pane of its own. Please send no
  prompt back: the implementer polls this file for the verdict.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-26 16:33

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria:
  1. One switch (Biking, Walking, then Driving where the study has it), each a
     picture and a word, on wide screens and phones, directly under the title.
  2. Each mode's color (`--bike` teal, `--walk` brown, `--car` blue) is used
     only for that mode.
  3. The title starts "Biking routes" or "Walking routes" and is not cut off at
     360 px. On a phone the destination's name shows in the menu below it; a
     map with no menu keeps the name in the title.
  4. The address starts with `biking`, `walking` or `driving`. The word alone,
     or with a position, opens that mode at the study's chosen limit. An older
     address opens the view it always did; a named run wins over the word.
  5. A host's `crash_map` addresses may hold `{mode}`; without it they are
     used exactly as before.
  6. The draft notice wraps on phones and is not cut off.
  7. Every other control behaves as before, in one row on a 1280 px laptop.
- Changed areas: `report/map.html`, `MAP_MODE_NAMES` in `report/text.py`,
  its use in `report/map.py`, page tests, `docs/using-the-maps.md`,
  `docs/site-export.md`, retaken guide pictures.
- Verification: `make check` at the target: 1,961 passed. The new and changed
  tests fail on the base and pass here (`scripts/fails_on_base.sh`). Opened
  with real Los Altos (two and three modes) and San Francisco data at 320, 360,
  390, 740x360, 1024 and 1280 px: no page errors, nothing cut off.
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | Word alone, word and position, no word, unknown word, word against run | `test_an_address_may_start_with_the_mode` | caught | |
  | A pasted word for the mode on show keeps its limit | same | caught | |
  | `{mode}` present or absent | `test_links_to_a_crash_map_pass_the_mode_on_where_the_host_asks` | caught | driving fills `biking` |
  | Switch order against the study's order | `test_one_switch_picks_biking_or_walking` | caught | |
  | Phone on its side (max-height 430 px) | `test_a_phone_turned_on_its_side_...` | caught | tighter rows |
  | Host crash map with no walking view | not exercised | | that map ignores the word, in another repository |

- Settled decisions (do not re-report):
  - The hidden `#mode` menu keeps the study's order, so a map with no chosen
    view opens on the mode it always has.
  - "Cycling" stays in the report, `report.md` and method pages; only the map
    page says "Biking".
  - The page's `<title>` is unchanged, as is `site.json`.
  - The crash map in the other repository agreed to the address form.
- Known limitations and out of scope: no studies re-exported, nothing published.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| RMMS-01 | Medium | yes | `map.html` `#bar` | fixed | 1e30bc7, `test_the_tools_keep_their_place_beside_a_long_destination` |
| RMMS-02 | Medium | yes | `map.html` `#destwrap` | fixed | 4b08cb3, the same test, now pressing each control |

## Verdict, loop route-map-mode-switch-1, round 1

- Reviewer: `walkbike-reviewer`
- Target: `c689f1dd2430d67a680e0729f6993572f4adc1ef` -> `d8f12dd866447fcf6e8065dea3cb8a6498693a93`
- Checks passed in a detached clone: `uv sync --locked`, `git diff --check`
  over the slice and `make check TEST_WORKERS=3` (1,961 tests passed,
  95.99% coverage).
- I checked the phone title and wrapping draft notice at 360 px with a long
  single destination. I also exercised legacy addresses, mode words with
  and without a position, and conflicting mode and run choices.

### RMMS-01 — Medium, blocking. Copy link and Print wrap at 1280 px

`src/walkbike_routes/report/map.html:27-29,46-51` (`#bar`, `#tools`,
three-mode switch). Criterion 7 requires one row of controls on a 1280 px
laptop. In Chrome at 1280 × 800, use the three-mode school demo with the
guide link visible, `tests/test_map_page.py`'s `LONG_NAME` in the Destination
menu and `shorter_limits_min=(12.5,)` under the demo's 20 min limits.
Open Biking or Walking. The destination and limit menus measure 224 px
and 95 px. Copy link and Print start a second row immediately. Switching
to Driving hides the limit and moves the buttons up. Switching back moves
them down again.

With the same demo and viewport on the base, the mode picker, More options,
Copy link and Print all had `offsetTop=6` relative to the bar. At the target
the picker and More options stayed at 6 while Copy link and Print moved
to 56. Even with the original 5 min option and the long name, a successful
Copy link click moved both buttons to the second row while “Link copied”
was showing. The base kept them in place.

Give the destination menu room to shrink before the tools wrap. Extend
the 1280 px layout test with a long destination, a 12.5 min option and
the copy confirmation.

- Verdict: changes required

## Handoff, round 2

- Target: `c689f1dd2430d67a680e0729f6993572f4adc1ef` -> `1e30bc78deb1d1f6e5614b721467e897752cf0f6`
- RMMS-01: confirmed. From 1240 px up the row does not wrap; the Destination
  menu shrinks first and the tools stay at the right. The new test covers 1240,
  1280 and 1440 px, all three modes, a 12.5 min option, the long name, the copy
  confirmation and the longer copy failure message. It fails on `d8f12dd`.
- `make check` passes at the target.

## Verdict, loop route-map-mode-switch-1, round 2

- Reviewer: `walkbike-reviewer`
- Target: `c689f1dd2430d67a680e0729f6993572f4adc1ef` -> `1e30bc78deb1d1f6e5614b721467e897752cf0f6`
- RMMS-01 closed. I repeated the long-name school demo with an actual
  12.5-minute limit in Chrome on the base, round 1 and this target. Round 1
  wrapped Copy link and Print at 1280 px. At the target they stayed in the
  row through Biking, Driving, Walking and Biking again, including the
  “Link copied” confirmation, at 1240, 1280 and 1440 px.

### RMMS-02 — Medium, blocking. A failed copy diverts Destination clicks to Longest trip

`src/walkbike_routes/report/map.html:125`, `#bar > #pick` and
`#pick > #destwrap`. With the same three-mode demo, guide link, long name
and 12.5-minute option, make clipboard writing reject and the fallback
`document.execCommand("copy")` return false. Click Copy link. While “Copy
the address from the address bar” is showing, click the center of Destination.
Criterion 7 requires the destination selector to keep working.

At 1280 × 800 on this target, Destination spanned x=397–467 but the
Longest trip label began at x=431. At 1240 px it began at x=391 and covered
the whole selector. On both widths a click at the selector's center hit
`#limitwrap`, which forwarded it to `#limit` and focused that control.
On the base and round 1 the same probe hit `#dest` throughout. At the
target the menu became clickable again when the message cleared.

The wrapper shrinks below the space needed for its label, gap and the
select's 5em minimum. Reserve that space in both flex containers and let
the copy message wrap inside its button. The test at
`tests/test_map_page.py:2093-2103` compares the two selects and misses the
label between them. Check that the selector's center and arrow hit `#dest`
while the failure message is visible.

- Checks: `uv sync --locked` and `git diff --check` passed. `make check TEST_WORKERS=3`
  passed with 1,964 tests and 95.99% coverage.
- Verdict: changes required

## Handoff, round 3

- Target: `c689f1dd2430d67a680e0729f6993572f4adc1ef` -> `4b08cb3ce9251fb4a70c4e1e90be63eb8d75a6d0`
- RMMS-02: confirmed. The menu's label no longer shrinks and its wrapper keeps
  room for the label, the gap and the menu; the copy message wraps inside its
  button. The test now also checks that no control's label covers another and
  that a press at 10%, 50% and 95% of each control reaches it, with the failure
  message showing, in all three modes at 1240, 1280 and 1440 px. It fails on
  `1e30bc7`.
- `make check` passes at the target.

## Verdict, loop route-map-mode-switch-1, round 3

- Reviewer: `walkbike-reviewer`
- Target: `c689f1dd2430d67a680e0729f6993572f4adc1ef` -> `4b08cb3ce9251fb4a70c4e1e90be63eb8d75a6d0`
- RMMS-02 closed. I repeated the long-name demo in Chrome with the 12.5 min
  option, denied clipboard writes and a failed fallback copy. While the failure
  message was visible at 1240 and 1280 px, a click at the center of Destination
  hit `#dest` on the base, focused `#limit` on round 2, and hit `#dest` again on
  this target. The selector also received presses at 5% and 95% of its width.
- RMMS-01 remains closed. At 1240, 1280 and 1440 px I switched through Biking,
  Walking and Driving and tested successful and failed copy actions. The controls
  stayed in one row, remained clickable and fit the screen while the messages
  showed and after they cleared.
- Detached clone checks passed: `uv sync --locked`, `git diff --check` over
  the slice and `make check TEST_WORKERS=3` (1,964 tests passed,
  95.99% coverage). No open findings.
- Verdict: accepted
