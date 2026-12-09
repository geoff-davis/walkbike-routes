# Review: focus-place

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer-2 reviews round 1
- Review target: `bbde026` -> `f2f34e2`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `focus-place-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 19:03`

## Handoff, round 1

- Tier: Standard (new page behaviour)
- Issue: #167.
- Intended behavior and acceptance criteria:
  1. While a pop-up is open on a traffic-danger place (opened from its line, circle, name tag, a list row or a link), every other place on that layer fades: its line, circle, white casing and name tag drop to a quarter of their opacity and fill opacity. The chosen place keeps its style and is brought to the front.
  2. A barrier's pop-up does the same within the barriers layer only. A pop-up on anything else (a street, a home square, a crash mark) fades nothing.
  3. A zoom, which redraws the name tags, keeps the fade.
  4. Closing the pop-up, or opening another place's, restores every faded line and circle to exactly the style it had.
  5. Nothing else changes: links, lists, `site.json`, other layers.
- Changed areas: `src/walkbike_routes/report/map.html` only (the casing now carries its place's `key`; new `FOCUS`, `fade`, `focusOn`, popup handlers; `badges()` reapplies the fade). Test in `tests/test_map_page.py`.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `scripts/fails_on_base.sh origin/main tests/test_map_page.py::test_an_open_place_fades_the_other_places_until_it_closes` | f2f34e2 tests on bbde026 code | fails on base, passes on the working tree | implementer |
  | `make check` | f2f34e2 | 1506 passed, coverage 95.64% | implementer |
  | Headless screenshot of the demo town with S1's pop-up open | f2f34e2 | the other places and tags faded, S1 at full strength | implementer |

- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | Open on a place: others fade, chosen does not | new test, "open" | caught on base | |
  | Zoom while open keeps the fade (tags redrawn) | new test, "after a zoom" | caught | |
  | Close restores lines and circles exactly, tags whole | new test, end | caught | |
  | Barrier pop-up fades within the barriers layer | not exercised | | same `fade` path with the other group |
  | Pop-up on a non-place (street, crash mark) fades nothing | not exercised | | `focusOn` needs `PLACE[k]` |

- Settled decisions (do not re-report): fade to 25%, not hide; the fade lives only as long as the pop-up; no new control or link state.
- Known limitations and out of scope: a pop-up opened from a name tag still closes on zoom (the tags are redrawn), as before this change; the fade goes with it.
