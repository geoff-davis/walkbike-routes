# Review: route-crosswalk-180

Issue #180: the walking route model (`network/broach_walk.py`) charged an
unmarked collector crossing at a junction unless the junction node itself
was tagged marked. Follow-up to #178/#179, which fixed the ranked crossings.

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer verifies round 2
- Review target: `d8bb462` -> `a86c37b` (round 2 fix: `be04a46..a86c37b`)
- Open findings: RC-01 fixed, awaiting verification
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-crosswalk-180-1`, round 1 of at most 3 (the cap
  is per loop; a further loop starts only when the user says so)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-10 01:54`

## Handoff, round 1

- Tier: Standard (route-choice logic; a refactor of the #179 lookup).
- Intended behavior and acceptance criteria:
  - The #179 lookup (accepted in `crosswalk-178-1`, including CW-01..03)
    moves unchanged in behavior from `analysis/exposure_crossings.py` to
    `network/crosswalks.py` (`NearbyCrosswalks.paint(node, pieces)`,
    `way_unmarked`, `crossed_class`). The ranked crossings call it with
    the road's legs plus every same-name motor piece, as before.
  - `WalkBroachMovements.crossed` charges "collector" when a tertiary road
    of a third name is crossed at a junction without a signal and any such
    road crossed there is not marked by `paint(v, pieces of that road)`.
    The road's pieces are its busy-highway edges by `_road` key.
    A marked crossing of it within 20 m (or the node itself tagged marked)
    removes the charge; an unmarked one, none, or one too far keeps it.
  - Arterial crossings are unchanged (no paint term).
  - The crosswalk screen still works: `WalkBroachMovements.marked` is now
    only the screen's hook (empty by default; `_Everywhere` in
    `analysis/screens.py`).
  - Crossing ways' own charge (`crossing_metres`) is unchanged.
- Changed areas: new `network/crosswalks.py`; `analysis/exposure_crossings.py`
  (uses it, local copies removed); `network/broach_walk.py`
  (`crossed`, `crosswalk`, `road_pieces`, `marked`); docs
  (`docs/assumptions.md`, `docs/routing-methods.md`, module notes).
  Consumers: route costs of every `walk/broach-2016*` preset, the crosswalk
  screen. Routes change, so studies need a full run.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `be04a46` tree | 1614 passed, coverage 95.65% | implementer |
  | `make validation-check` | `be04a46` tree | 58 passed | implementer |
  | `scripts/fails_on_base.sh origin/main tests/test_broach_walk.py::test_a_marked_crossing_beside_a_collector_junction_removes_its_crossing_cost` | `d8bb462` | fails on base, passes on tree | implementer |

- Condition inventory:

  | Condition | Test | Result |
  | --- | --- | --- |
  | nothing mapped -> charged | `test_a_marked_crossing_beside_a_collector_junction_removes_its_crossing_cost` | caught |
  | marked way 10 m away -> no charge | same | caught (fails on base) |
  | untagged way -> marked, no charge | same | caught |
  | unmarked way -> charged | same | caught |
  | marked way 30 m away -> charged | same | caught |
  | junction node tagged marked -> no charge | same, and the existing `test_a_marked_crossing_tagged_on_the_junction_node_is_not_unmarked` | caught |
  | side street's crossing beside the road -> charged | `test_a_side_streets_crossing_does_not_mark_the_collector` | caught |
  | crosswalk screen still offers crosswalks | `test_the_child_preset_gets_a_sidewalk_screen` | caught (failed before the `marked` hook was kept) |
  | #179 behavior unchanged | all `tests/test_exposure.py` junction tests | pass |

- Settled decisions (do not re-report): 20 m, any-marked-leg, way marked
  unless tagged unmarked, and the node rules are as accepted in
  `crosswalk-178-1`. A crossing with several tertiary roads is charged when
  any of them is unmarked (as before, where one node flag covered all).
- Known limitations: routes change only where a tertiary road is crossed at
  a junction; studies must be rerun to take it up.

## Review, round 1

- Loop `route-crosswalk-180-1`, round 1, Standard.
- Target `be04a469c695467d465c58019de052b18e544903`, base
  `d8bb4623b90f38119f34923d18faada7e20d3ab4`.
- `uv sync --locked`, `make check`, and `make validation-check` passed
  in the detached target snapshot. The main suite passed 1,614 tests
  with 95.65% coverage, and the validation suite passed 58 tests.
- The new collector-cost regression test passed on the target and failed
  on the base with `scripts/fails_on_base.sh`. Independent probes ran the
  same synthetic OSM inputs through ingestion, network preparation, and
  the walking movement cost on both revisions. A mapped marked crossing
  of the named collector 10 m away correctly removes 20.83 route-cost
  seconds on the target. The ranked-crossing probes from CW-01 through
  CW-03 produced the same scores and wording on both revisions.
- **Verdict for loop `route-crosswalk-180-1`, round 1, target
  `be04a469c695467d465c58019de052b18e544903` is changes required.**

### Finding

- **RC-01 (medium, blocking).** At
  `src/walkbike_routes/network/broach_walk.py:376`–`:385`,
  `:442`, and `:478`, the network-wide crossing lookup treats every
  unnamed tertiary edge as part of one road. The movement-grouping key
  is sufficient to compare legs at a node, but nearby distinct roads
  can share that key. The acceptance criterion requires the paint to
  belong to the collector the route crosses. In the probe, a second
  unnamed collector starts 14 m east and 4 m north of the junction
  and shares no nodes with the crossed collector. Its marked crossing
  lies within 20 m of the junction and at least 8 m from the crossed
  collector. With either a mapped way or a marked on-road node on
  that separate road, the base charges 20.83 route-cost seconds and
  the target charges zero. Giving the roads different names keeps the
  charge on both revisions. The same global grouping also causes
  2.88 million road-distance checks for 1,200 independent unnamed
  collector junctions in a cold lookup with no mapped crossings. Use
  the crossed unnamed road's local geometry and continuations for
  paint attribution, and add coverage where a separate unnamed road
  has the only marked crossing.

## Handoff, round 2

- Target: `d8bb462` -> `a86c37b`; fix in `be04a46..a86c37b`.
- RC-01 fixed: `WalkBroachMovements._pieces(node, road)` follows the road
  from the junction piece by piece (edges of that road key meeting at a
  node already reached), going on past a piece only while it lies within
  20 m of the junction. A separate road under the same key that shares no
  node is not reached. `road_pieces` (the network-wide grouping) is gone,
  so the lookup is local (your 2.88 million checks case).
- Test: `test_a_separate_unnamed_roads_crossing_does_not_mark_the_one_crossed`,
  your probe geometry (separate unnamed collector from 14 m east, 4 m
  north; its marked crossing within 20 m of the junction) keeps the
  charge, and the same crossing on the crossed unnamed road removes it.
- `scripts/fails_on_base.sh be04a46` on the new test: fails on `be04a46`,
  passes on the tree. `make check`: 1615 passed, coverage 95.66%;
  `make validation-check`: 58 passed.

## Review, round 2

- Loop `route-crosswalk-180-1`, round 2, Standard.
- Target `a86c37bc467297eeda19a50d9421348cc53eb4d1`. Prior reviewed target
  `be04a469c695467d465c58019de052b18e544903`.
- `uv sync --locked`, `make check`, and `make validation-check` passed
  in the detached target snapshot. The main suite passed 1,615 tests
  with 95.66% coverage, and the validation suite passed 58 tests.
- The new regression test passed on the target and failed on `be04a46`
  with `scripts/fails_on_base.sh`. The original disconnected-collector
  probes passed for both a marked way and a marked node. The cold lookup
  at 1,200 junctions made 4,800 distance checks on the target, down from
  2.88 million on `be04a46`. The valid mark on the crossed named
  collector 10 m away still removes the collector charge.
- **Verdict for loop `route-crosswalk-180-1`, round 2, target
  `a86c37bc467297eeda19a50d9421348cc53eb4d1` is changes required.**

### Findings

- **RC-01 (medium, blocking, remains open).** At
  `src/walkbike_routes/network/broach_walk.py:482`–`:497`, shared
  nodes and the unnamed class key let the search leave the actual
  collector at a nearby T-junction. In synthetic OSM data, the route
  crosses an unnamed north-south tertiary way. A separate unnamed
  tertiary way turns east from it 8 m north of the crossing node,
  and has a marked footway crossing 10 m along that branch. The
  mark is within 20 m of the junction and at least 10 m from the
  crossed collector. Both revisions incorrectly waive the 20.83
  route-cost seconds. Giving the main and side roads separate
  names retains the penalty. Use continuity of the actual road
  when following unnamed pieces through a fork. Keep the original
  disconnected-road test and add this connected side-road case.

- **RC-02 (medium, blocking).** At
  `src/walkbike_routes/network/broach_walk.py:482`–`:504`, the
  same-key traversal cannot reach a divided road's other carriageway
  across the median link, which has the intersecting street's name.
  The route model treats those carriageways as one crossing
  (`:507`–`:526`), and the agreed paint rule allows a marked
  crossing of that road within 20 m. I used two one-way tertiary
  carriageways named Main, 14 m apart, with a marked way on either
  one 10 m from its junction node. The mark meets Main within 20 m
  of both junction nodes. `be04a46` charges zero across both, and
  `a86c37b` charges 10.41 route-cost seconds on the other carriageway.
  With neither marked both revisions charge 20.83 seconds, and with
  both marked both charge zero. Include the qualifying other
  carriageway in the paint lookup when the route model recognizes
  a divided crossing, preserving the separate-road exclusions.
