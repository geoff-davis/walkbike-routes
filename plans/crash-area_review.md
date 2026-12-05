# Review: crash-area

## Current state

- Status: complete
- Next action: none (accepted at 5a18854)
- Review target: `45259ab` -> `5a18854`
- Open findings: none
- Decisions needed from the user: none (the user chose this behavior)

## Loop

- Loop ID and round: `crash-area-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-05T19:20Z`

## Handoff, round 1

- Tier: Standard (changed logic: which recorded crashes a run keeps).
- Intended behavior and acceptance criteria:
  - The recorded-crash layer used to keep every bike crash inside the bounding
    box of the study's streets. Those streets reach a time limit past every
    destination, so a school study of one city drew neighbouring cities'
    crashes, several times the city's own. The user decided the layer should
    show the crashes in or near the study's areas.
  - New `__main__.crash_area(study, crs, extent)`: when every destination has
    an area (`study.served_area`: a limiting outline or `serves`), the union
    of those areas buffered by `CRASH_MARGIN_M` (500 m), intersected with the
    streets' extent. Otherwise (no destinations, or any destination counting
    every home in reach), the extent, as before.
  - `build` passes that shape to `layers.recorded_crashes`. The crash forecast
    layer still uses the extent.
  - The run's log line now says "in the area drawn" rather than "within the
    streets".
- Changed areas: `src/walkbike_routes/__main__.py`, `src/walkbike_routes/layers.py`
  (log text only), `tests/test_recorded_crashes.py`, `docs/using-the-maps.md`.
- Pattern inventory: `layers.recorded_crashes` is called only from `build`.
  `crash_forecast` is deliberately left on the extent (below).
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `uv run pytest tests/test_recorded_crashes.py` | `5a18854` | 17 passed | implementer |
  | `make check` | `5a18854` | 1,260 passed, coverage 95.93% | implementer |
  | the new test | `45259ab` | fails: `crash_area` does not exist | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | Every destination has an area | `test_recorded_crashes_are_drawn_only_near_the_destinations_own_areas` | caught | inside kept, 400 m out kept, 1,000 m out (still on the streets) left out |
  | Never past the streets | same test, `near.within(streets)` | caught | |
  | A destination without an area | same test | caught | returns the extent unchanged |
  | `build` uses `crash_area` | same test, monkeypatched to a far-off box | caught | the layer file is not written |
  | No destinations at all | none | not exercised | returns the extent |

- Settled decisions (do not re-report):
  - 500 m margin: it keeps crashes just across a boundary on streets the
    routes use, without drawing distant neighbours.
  - The demo town refuses outlines, so the test builds the study with
    `dataclasses.replace` and calls `crash_area` and `recorded_crashes`
    directly, plus one `build` with `crash_area` monkeypatched.
  - The forecast layer is unchanged: its file comes already cut to the place
    its author studied.
  - Changing the drawn area does not change the routes, so a rerun keeps them.
- Known limitations and out of scope: a study where only some destinations
  have areas draws every crash on its streets, as before.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Reviewer verdict, loop crash-area-1, round 1

**Accepted at `5a188545ee9e4c7ac0d392f02fae48842a5b297a`.** Standard
review of `45259abda0418cdb3f70190131696807c3d80c98` ->
`5a188545ee9e4c7ac0d392f02fae48842a5b297a`.

I ran the same synthetic study through `build` at both revisions,
substituting the demo town for the downloaded layers. One destination had
a limiting outline selected from a file with two features. The other had
a disjoint `serves` area. The target kept crashes within both areas and
499 m beyond the western boundary. It dropped one 501 m beyond that
boundary and one in the gap between the two buffers. Both revisions
excluded the point outside the street extent. The maps used the filtered
recorded layer, and the forecast kept all six points inside the extent
at both revisions.

A separate build with one display-only outline, and a network-flow build
with no destinations, both retained the full extent for recorded crashes.
Building the target over the base run refreshed the recorded-crash layer
and kept both route files with their original checksums.

### Verification

- `tests/test_recorded_crashes.py` passed on both revisions (16 base,
  17 target).
- `uv sync --locked` and `make check` passed (1,260 tests, 95.93% coverage).
- `git diff --check` and `make validation-check` passed (58 validation
  tests).
