# Review: mv-downtown

Issue #170: a Mountain View downtown study, Castro Street and the Transit
Center.

## Current state

- Status: complete, accepted at `795316f`
- Next action: none
- Review target: `016b5e3` -> `795316f`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `mv-downtown-1`, round 1 of at most 3 (the cap is per
  loop; a further loop, `mv-downtown-2`, starts only when the user says so)
- Implementer (the reviewer replies here): `walkbike-implementer-3` (Claude),
  pane `wG:p6`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 20:36`

## Handoff, round 1

- Tier: Small. One new study config; no code, guard or contract changes.
- Intended behavior and acceptance criteria:
  - `config/mountain_view_downtown.yaml` reads (`config.load`), with and
    without its local file, and is picked up by
    `tests/test_config.py::test_every_example_config_reads`.
  - Two destinations, as the user decided on 2026-12-09:
    - `downtown`: category `downtown`, purpose everyday (the default), entered
      at every Castro Street cross street from W Evelyn Avenue to High School
      Way: Evelyn, Villa, Dana, California, Mercy, Church, Yosemite, High
      School Way (8 points). Fairmont Avenue is south of High School Way and
      left out.
    - `transit-center`: set up like `config/sf_stations.yaml`: category
      `station`, purpose `work`, `min_age: 16`, entered at the Caltrain
      station, VTA light rail station and bus bay points.
  - Every point is an OpenStreetMap node, read from Overpass on 2026-12-09,
    with its node id in the comment. The reviewer can check a point at
    `https://www.openstreetmap.org/node/<id>`.
  - Settings copy `config/los_altos_downtown.yaml`, which issue #170 names as
    the model: walk and bike capped at 15 minutes, bands 5 and 10, a
    10-minute switch, the map opening on bike at 10 minutes, the same presets,
    residents as demand, `site: {publish: true, city: Mountain View,
    crash_layers: true}`.
- Changed areas: `config/mountain_view_downtown.yaml` only. Its local file
  (VTA bikeways, crash forecast, recorded crashes, as for the Mountain View
  schools study, without the attendance outlines) is git-ignored and not part
  of the review.
- Pattern inventory: not a class-level fix.
- Verification:

  | Command | Revision | Result | Skips | Run by |
  | --- | --- | --- | --- | --- |
  | `make check` | `795316f` tree | 1506 passed, coverage 95.64% | none | implementer |
  | `pytest tests/test_config.py -k mountain_view_downtown` | `795316f` | 1 passed | none | implementer |
  | `config.load` with `local=True` and `False`: ids, category, purpose, min_age, demand, decay curves | `795316f` | downtown everyday, no age limit, 8 points, `walk-everyday`/`bike-everyday`; transit-center work, 16+, 3 points, `walk-work`/`bike-work` | none | implementer |

- Condition inventory: not required for Small.
- Settled decisions (do not re-report):
  - Two destinations and the Castro cross streets above (the user).
  - The Transit Center uses the work curves and ages 16 and over, as the SF
    stations do; there is no train-trip curve yet.
  - The Los Altos downtown time limits (15 minutes) rather than the SF
    stations' 20-minute walk.
  - Where Castro or the cross street is split in two (Mercy, California),
    one of the intersection's nodes stands for it; access points are snapped
    to the network anyway.
- Known limitations and out of scope:
  - The run and the site export come after the merge, from the main
    checkout; adding the study to bike-safety-ca's `site/cities.yaml` is the
    user's call.
  - Caltrain platform access is entered at the station node only, as the SF
    Caltrain stations are; OpenStreetMap maps no Caltrain entrances here.

## Review, round 1

- Target reviewed:
- Checks run by the reviewer:
- Evidence reused from the implementer:
- Verification gaps:
- Verdict: accepted | changes required

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

Status is one of: open, fixed, deliberately unchanged, deferred, withdrawn.
Each non-blocking finding names its recommended home. A deferred finding
names its issue number; it is not deferred until it has one.

## Reviewer verdict, round 1

- Loop: `mv-downtown-1`, round 1.
- Target: `016b5e3381d1b86d44f577ecfe5ce9e8d8acde4d` ->
  `795316f0c4e384b210fc739993f444df5106d8f0`.
- Tier: Small.
- Verdict: **accepted at `795316f0c4e384b210fc739993f444df5106d8f0`**.
- Findings: none.
- `uv sync --locked --offline`, `make check` (1,506 tests passed,
  95.64% coverage), the focused example-config test, and `git diff --check`
  passed(?:, [0-9]+ warnings?)? in the detached review clone.
- Both config load modes passed(?:, [0-9]+ warnings?)? in the public snapshot. Independent assertions
  checked the two destinations, their purposes, ages, access-point counts and
  decay curves, the Los Altos routing and map defaults, resident demand, and
  the Mountain View site settings.
- The OpenStreetMap API confirmed all eleven coordinates to the precision in
  the config, the named streets at the eight Castro Street intersections, and
  the Caltrain, VTA light rail, and bus station node tags.
- The private-overlay result comes from the implementer's handoff. The live
  study run and site export are outside this review.
