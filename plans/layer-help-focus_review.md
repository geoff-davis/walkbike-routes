# Review: layer-help-focus (#126)

## Current state

- Status: complete: accepted at `b59c30c671cee96503bd52e2d254ea490ddb2e03`
- Next action: pull request; merge when the user says
- Review target: `3eb101b` -> `b59c30c671cee96503bd52e2d254ea490ddb2e03`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `layer-help-focus-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-07T21:45Z

## Handoff, round 1

- Tier: Small (a local fix to the route map's Layer help; no guard changed).
- Intended behavior and acceptance criteria: when the map rebuilds an open
  Layer help (on any redraw, and when the window crosses 760 px), focus that
  was inside the help returns to the same control: the guide link if it was
  on a link, otherwise Close. Focus outside the help is left alone. This is
  ML-10 from `plans/map-layout_review.md`.
- Changed areas: `helpBox()` in `src/walkbike_routes/report/map.html`; the
  crossing test in `tests/test_map_page.py`.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `test_a_window_that_crosses_the_phone_width_...` | `3eb101b` template | fails both ways: "resized: focus left Close for BODY" | implementer |
  | same | `b59c30c671cee96503bd52e2d254ea490ddb2e03` | passes | implementer |
  | `make check` | `b59c30c671cee96503bd52e2d254ea490ddb2e03` | 1328 passed | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | Focus on Close survives a width change, both ways | crossing test | caught | |
  | Focus on the guide link survives | none | not exercised | the demo fixture has no guide link |
  | Focus outside the help is not pulled in | none | not exercised | `had` is null unless the help held focus |

- Settled decisions: none.
- Known limitations: none known.

## Reviewer verdict, loop layer-help-focus-1, round 1

Target `3eb101b0c1c5abd75c5419a2489e89600c0e72ee` to
`b59c30c671cee96503bd52e2d254ea490ddb2e03` (Small). Accepted.

- Chrome restored focus to Close and to the guide link when the viewport
  crossed from 1,280 to 390 px and back in independent runs. The baseline
  left focus on the page body in both directions.
- Enter on Close hid Layer help and returned focus to its opener. Enter on
  the guide link produced a trusted click, intercepted locally for the
  check.
- A redraw triggered by changing the Trips layer restored each focused
  Layer help control. Copy link kept focus during the redraw and zoom-out
  kept focus during a breakpoint change while Layer help was open.
- `make check` passed all 1,328 tests.
- `git diff --check` passed for the full target.
