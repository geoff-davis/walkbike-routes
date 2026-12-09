# Review: mv-caltrain

Issue #170, follow-up to PR #174: the Mountain View Transit Center study is
replaced by a Mountain View Caltrain study.

## Current state

- Status: complete, accepted at `29edb9e`
- Next action: none
- Review target: `e3e3701` -> `29edb9e`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `mv-caltrain-1`, round 1 of at most 3 (the cap is per
  loop; a further loop, `mv-caltrain-2`, starts only when the user says so)
- Implementer (the reviewer replies here): `walkbike-implementer-3` (Claude),
  pane `wG:p6`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 21:54`

## Handoff, round 1

- Tier: Small. Study configs only; no code, guard or contract changes.
- Intended behavior and acceptance criteria:
  - The user decided on 2026-12-09 to replace the Transit Center study
    (`config/mountain_view_transit.yaml`, PR #174, never run) with a
    Caltrain study of every Caltrain station in Mountain View, plus the
    neighbouring stations that serve its edges.
  - `config/mountain_view_transit.yaml` is removed.
  - New `config/mountain_view_caltrain.yaml`, four destinations: San
    Antonio and Mountain View (the city's two stations), Sunnyvale (east
    side) and California Avenue in Palo Alto (northwest side), like Daly City
    and Bayshore in `config/sf_stations.yaml`. Each: category `station`,
    purpose `work`, `min_age: 16`, `nearest: caltrain`, located at its
    OpenStreetMap `railway=station` node (ids in the comments, read from
    Overpass on 2026-12-09, `network=Caltrain`), no access points, as the SF
    Caltrain stations have none.
  - Settings copy `config/sf_stations.yaml`: walk 20, bike 15, bands 5, 10
    and 15, a 10-minute switch, the map opening on walk at 20, the same
    presets, residents, `site: {publish: true, city: Mountain View,
    crash_layers: true}`.
  - `config/mountain_view_downtown.yaml`: the header's pointer to the
    removed file now names `mountain_view_caltrain.yaml`. Nothing else
    changes.
- Changed areas: the three configs only. No other committed file names
  `mountain_view_transit` apart from the review record
  `plans/mv-transit_review.md`.
- Pattern inventory: not a class-level fix.
- Verification:

  | Command | Revision | Result | Skips | Run by |
  | --- | --- | --- | --- | --- |
  | `make check` | `29edb9e` tree | 1601 passed, coverage 95.63% | none | implementer |
  | `config.load` on the Caltrain file, with and without its local file | `29edb9e` | 4 destinations, all work, 16+, `nearest: caltrain`, no access points; walk 20 bike 15; bands (5, 10, 15); map walk at 20 | none | implementer |

- Settled decisions (do not re-report):
  - The four stations and the replacement of the Transit Center study (the
    user). VTA light rail and the bus bays drop out with it.
  - Station points, not entrances, as for the SF Caltrain stations.
- Known limitations and out of scope:
  - The study is run after this merges. The downtown study is running now
    from `main`.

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

- Loop: `mv-caltrain-1`, round 1.
- Target: `e3e370146c78f1b1c31f7d4e7ac39d4cb72234a5` ->
  `29edb9eba3e534c30257de58c8080c4483569381`.
- Tier: Small.
- Verdict: **accepted at `29edb9eba3e534c30257de58c8080c4483569381`**.
- Findings: none.
- `uv sync --locked --offline`, `git diff --check`, four focused tests for
  config loading and nearest-destination assignment, and `make check`
  (1,601 tests passed, 95.63% coverage) passed in the detached clone.
- The Caltrain config matched the handoff for the four station destinations,
  nearest group, age and work curves, routing presets, time limits, map
  defaults, and site settings. The OpenStreetMap API confirmed all four
  node names, coordinates, and Caltrain station tags.
- A comparison with the base confirmed that the downtown edit is confined
  to the header reference. The Transit Center config was removed, and the
  only remaining tracked reference is in its previous review record.
- The Caltrain config loaded with and without a synthetic local overlay.
  The private overlay check comes from the implementer's handoff. The live
  study run is outside this review.
