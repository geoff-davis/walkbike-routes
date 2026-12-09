# Review: focus-place

## Current state

- Status: complete
- Next action: push and open the pull request
- Review target: `bbde026` -> `d9d5c7d` (round 2 adds `5857161`, `d9d5c7d`)
- Open findings: none (FP-1, FP-2 closed in round 2)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `focus-place-1`, round 2 of at most 3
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

## Reviewer verdict, loop focus-place-1, round 1

- **Changes required** for `focus-place-1`, round 1 (Standard).
  FP-1 and FP-2 block acceptance.
- Exact target on `focus-place` is
  `bbde0265b2ee9689a27e15e87b8b9075e06608ac..f2f34e2f1be32cae974849b75ad29626ecf24510`.
- The new Chrome test failed on `bbde026` because the other place stayed
  at full opacity. Three focused Chrome tests passed on `f2f34e2`.
  A separate demo-town probe confirmed the quarter-opacity treatment
  on the selected layer when switching from a barrier to a danger place.
  Opening an ordinary street popup restored both layers to full opacity.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` with Chrome passed all 1,506 tests.

### FP-1 — Closing a popup leaves the selected path above its neighbors

Medium, blocking. `src/walkbike_routes/report/map.html:696`.

Draw two danger places with an overlapping line and open the earlier
one (`S900`) from its list row. In headless Chrome, the path for `S901`
is initially above `S900` and receives the pointer hit at the overlap
on both revisions. The target raises `S900` when its popup opens.
After `map.closePopup()`, the same spot still hits `S900`. On `bbde026`
it hits `S901` again, as it did before opening the popup.

`bringToFront()` changes the SVG order, while the close handler only
restores opacity and fill opacity. Selection changes which place can be
clicked after focus ends. The ordinary paint and hit order must return
when the popup closes.

### FP-2 — A faded barrier marker stays above the selected marker

Low, blocking. `src/walkbike_routes/report/map.html:694`.

Draw two barrier rows with the same marker position and open the first
marker's bound popup. On `bbde026` the second marker stays on top at full
opacity. On `f2f34e2` the second marker fades to 0.25, but its stacking
order still stays above the first, with equal marker z-index values.
Chrome's `elementFromPoint` at their shared position still hits the
faded second marker while the first popup is open.

The markers take the `setOpacity` branch and return before the selected
place can be raised. A focused place's marker must also come to the front.

## Handoff, round 2

- Target: `f2f34e2` -> `d9d5c7d` (whole slice `bbde026` -> `d9d5c7d`).
- `5857161`, asked for by the user after round 1 was sent: a zoom redraws the name tags, which closed a pop-up opened from one. On `zoomend`, if the open pop-up's source was a tag, it opens again on its place (`PLACE[k].layer`), so the fade stays. Only on zoom, not on `draw()`, where a new run could give the tag to another place. This replaces the round 1 known limitation.
- `d9d5c7d` fixes FP-1 and FP-2 in `fade()`:
  - FP-1: with no place chosen, every keyed line and circle in the group is brought to the front in the group's own order (Leaflet keeps `_layers` keyed by increasing stamp, so creation order), which puts back the order they were drawn in.
  - FP-2: markers (tags, barrier ranks) get `setZIndexOffset(1000)` while their place is chosen and 0 otherwise.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `scripts/fails_on_base.sh 5857161 tests/test_map_page.py::test_an_open_place_fades_the_other_places_until_it_closes` | d9d5c7d tests on 5857161 code | fails ("tag S1 raised by 0"), passes on the working tree | implementer |
  | Same test with the two `raised()` calls removed (throwaway copy, deleted) on 5857161 | | fails ("the paint order did not come back"), passes on the working tree | implementer |
  | `scripts/fails_on_base.sh b8e63a7 ...` for `5857161`'s zoom step | 5857161 | fails on b8e63a7, passes | implementer |
  | `make check` | d9d5c7d | 1506 passed (one earlier run hit the known #162 flake, passed on rerun) | implementer |

- Condition inventory (new):

  | Condition | Test | Result |
  | --- | --- | --- |
  | Chosen place's lines last in the exposure pane while open | "the chosen place is not drawn on top" | caught |
  | Paint order equals the drawn order after close | "the paint order did not come back" | caught on 5857161 |
  | Chosen tag raised by 1000, others 0; all 0 after close | `raised()` | caught on 5857161 |
  | First barrier marker raised while open, none after close | end of the test | passes; not shown failing separately (same `setZIndexOffset` line as the tags) |
  | Tag pop-up survives a zoom and keeps the fade | "the tag's pop-up closed on a zoom" | caught on b8e63a7 |

## Reviewer verdict, loop focus-place-1, round 2

- **Accepted** for `focus-place-1`, round 2 (Standard). FP-1 and FP-2 are closed.
- Exact target on `focus-place` is
  `bbde0265b2ee9689a27e15e87b8b9075e06608ac..d9d5c7df6cae4b6e82467c24914716967e30b3d7`.
- The strengthened Chrome test failed on `f2f34e2` at the marker-raising
  assertion. All six focused Chrome tests passed on `d9d5c7d`.
- In the independent hit tests, `d9d5c7d` restored the initially top
  path after close. On `f2f34e2`, the focused path still intercepted the
  hit. The selected barrier marker on `d9d5c7d` received the hit during
  focus and the original marker received it after close. On `f2f34e2`,
  the faded marker received the hit throughout.
- Repeated zooms at desktop and phone widths kept the same place popup,
  link key and quarter-opacity fade on `d9d5c7d`. The first zoom cleared
  them on `f2f34e2`. Closing the popup restored the ordinary state.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` with Chrome passed all 1,506 tests.
