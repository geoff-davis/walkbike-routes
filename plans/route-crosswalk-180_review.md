# Review: route-crosswalk-180

Issue #180: the walking route model (`network/broach_walk.py`) charged an
unmarked collector crossing at a junction unless the junction node itself
was tagged marked. Follow-up to #178/#179, which fixed the ranked crossings.

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews loop 2 round 1
- Review target: `d8bb462` -> `e26e778` (loop 2 change: `392f78d..e26e778`)
- Open findings: RC-01, RC-03 addressed by a new approach; loop 1 closed at round 3 without acceptance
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

## Handoff, round 3

- Target: `d8bb462` -> `392f78d`; fix in `a86c37b..392f78d`.
- RC-01 (connected side branch) fixed: past the junction the road is
  followed straight on only. `_follow` continues from a piece's far end onto
  the one piece of the same key within `STRAIGHT_ON_DEG` (45) of straight
  ahead, the most nearly straight; a branch turning off is not taken. Legs
  at the junction node itself are all taken, as `roads_through`/`roads_at`
  already treat them as the road crossed there.
- RC-02 fixed: the search also starts from the far end of each short link
  (`median_links`, up to 60 m) at the junction that belongs to another
  street and meets the same road key there, so a divided road's other
  carriageway is included. Contact is still measured from the junction
  node (20 m). A short piece of the road itself is not a median link: that
  was how the side branch was reached in a first draft of this fix.
- Tests: `test_a_side_branch_of_the_same_unnamed_class_does_not_mark_the_road_crossed`
  (your probe: unnamed T 8 m north, marked crossing 10 m along the branch;
  charge kept) and
  `test_a_marked_crossing_of_a_divided_roads_other_carriageway_counts`
  (your probe: carriageways 14 m apart, marked crossing on the east one 10 m
  north; both halves free). The round 1 disconnected-road test is kept.
- `scripts/fails_on_base.sh a86c37b` on both: fail on `a86c37b`, pass on the
  tree. `make check`: 1617 passed, coverage 95.64%; `make validation-check`:
  58 passed.

## Review, round 3

- Loop `route-crosswalk-180-1`, round 3, Standard.
- Target `392f78d1c02d746771d7c42a3446ff049a0d1dce`. Prior reviewed target
  `a86c37bc467297eeda19a50d9421348cc53eb4d1`.
- `uv sync --locked`, `make check`, and `make validation-check` passed
  in the detached target snapshot. The main suite passed 1,617 tests
  with 95.63% coverage, and the validation suite passed 58 tests.
- Both new tests passed on the target and failed on `a86c37b` with
  `scripts/fails_on_base.sh`. Independent probes ran identical synthetic
  Overpass inputs through ingestion, preparation, and the walking
  movement model on both revisions.
- The disconnected-collector controls still pass. The original unnamed
  T-branch probe now retains the 20.83 route-cost seconds. RC-02's
  divided-road probe now charges zero with a mark on either carriageway
  and 20.83 route-cost seconds with neither marked.
- **Verdict for loop `route-crosswalk-180-1`, round 3, target
  `392f78d1c02d746771d7c42a3446ff049a0d1dce` is changes required.**

### Findings

- **RC-01 (medium, blocking, remains open).** At
  `src/walkbike_routes/network/broach_walk.py:478`–`:480` and
  `:525`–`:536`, any short link to the same unnamed-class key can
  supply a median start, including an off-route connector to a separate
  collector. In the probe, the route
  walks straight along Elm across an unnamed two-way tertiary road.
  A short residential connector goes from that junction to a separate
  unnamed two-way tertiary road 14 m east. Only that separate road
  has a marked crossing, 10 m north of Elm. The route stays on Elm.
  The model's own
  `_one_carriageway` returns false on both revisions. The prior
  revision charges the full 20.83 route-cost seconds, and the target
  charges zero. Giving the second road its own name or removing the
  connector preserves the charge. Require evidence of a divided-road
  relationship before taking paint from across a short link. Keep the
  successful named divided-road case.

- **RC-03 (medium, blocking).** At
  `src/walkbike_routes/network/broach_walk.py:548`–`:557`, the 45°
  cutoff also rejects a continuation identified by the same OSM way.
  The acceptance criterion allows a marked crossing of the same road
  within 20 m. In the probe, the collector bends 90° at a residential
  junction 8 m north, with a marked crossing 10 m along the bend.
  The importer splits the collector at the residential junction and
  preserves the same `source_network_id` on each piece. A route across
  the collector at the original junction pays zero on the prior
  revision and 20.83 route-cost seconds on the target, for both a named
  and an unnamed collector. Follow established way continuity at bends
  and use the heading rule to resolve ambiguous continuations.

## Loop 2

The user started loop `route-crosswalk-180-2` with a simpler approach.

- Loop ID and round: `route-crosswalk-180-2`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-10 02:17`

## Handoff, loop 2 round 1

- Target: `d8bb462` -> `e26e778`; change since loop 1's last target: `392f78d..e26e778`.
- Approach: `WalkBroachMovements._pieces(node, road)` no longer walks the
  network. A **named** road is every piece with that name
  (`named_pieces`); `NearbyCrosswalks` keeps those within 20 m, as the
  ranked crossings already do by name. An **unnamed** road ("unnamed
  <class>" key) is its legs at the junction plus every other piece of the
  same OpenStreetMap way (`source_network_id`, falling back to
  `osm_way_id`; `prepare.physical_edges` keeps only the former). The
  median-link start and the 45 degree straight-on rule are removed.
- Expected results on the loop 1 probes: RC-01 disconnected road, side
  branch, and off-route connector: charge kept (unnamed, other ways). RC-02
  named divided road: both halves free (same name). RC-03 bend of the same
  way, named or unnamed: free.
- Known limitation (accepted by the user): an **unnamed** divided road's
  other carriageway is a separate way, so its crosswalk does not count;
  such a crossing is charged, as on `main` today. Same-name separate roads
  near one junction would share paint, as in the ranked crossings.
- Tests added: `test_a_marked_crossing_round_a_bend_of_the_same_road_counts`
  (named and unnamed) and
  `test_a_connector_to_a_separate_unnamed_road_lends_no_crosswalk`; all
  loop 1 tests kept. `scripts/fails_on_base.sh 392f78d` on the new tests:
  fail on `392f78d`, pass on the tree. `make check`: 1620 passed, coverage
  95.66%; `make validation-check`: 58 passed.

## Review, loop route-crosswalk-180-2, round 1

- Loop `route-crosswalk-180-2`, round 1, Standard.
- Target `e26e7781164fc3e03b0de0299919d01c85593ecc`. Prior reviewed target
  `392f78d1c02d746771d7c42a3446ff049a0d1dce`.
- `uv sync --locked`, `make check`, and `make validation-check` passed
  in the detached target snapshot. The main suite passed 1,620 tests
  with 95.66% coverage, and the validation suite passed 58 tests.
- All three new regression cases passed on the target and failed on
  `392f78d` with `scripts/fails_on_base.sh`. Independent probes ran
  identical synthetic Overpass inputs through OSM ingestion, network
  preparation, and the walking movement model on both revisions.
- RC-01's disconnected road, unnamed T-branch, and off-route connector
  each retain the 20.83 route-cost seconds on the target. RC-03's bend
  now waives the charge with or without a road name. The RC-02 control
  named Main still charges zero across its two carriageways when either
  has a marked crossing.
- **Verdict for loop `route-crosswalk-180-2`, round 1, target
  `e26e7781164fc3e03b0de0299919d01c85593ecc` is changes required.**

### Finding

- **RC-04 (medium, blocking).** At
  `src/walkbike_routes/network/broach_walk.py:448`–`:449` and
  `:496`–`:500`, the textual prefixes used for generated road keys
  also match genuine street names. The handoff requires every named
  road to use its same-name pieces for paint. I changed the named
  divided-road control from Main to Edge Road, keeping both one-way
  carriageways 14 m apart and the marked crossing within 20 m of both
  junction nodes. OSM ingestion supplies the name `edge road`.
  `392f78d` charges zero across both carriageways, and `e26e778`
  charges 10.41 route-cost seconds on the carriageway opposite the
  marked crossing. The target passes the otherwise identical Main
  control. Carry the distinction between an actual name and a fallback
  key explicitly when selecting pieces. Add a named divided-road case
  with a name beginning with "edge" and a space.

## Handoff, loop 2 round 2

- Target: `d8bb462` -> `6730beb`; change since round 1: `c1dc5dd..6730beb`.
- RC-04 fix: `named_pieces` takes an edge only when the row has a map name
  (`beside_name` or `name`), not by the key's prefix; `_pieces` uses the
  named path when the road is in `named_pieces`. A real name such as "Edge
  Road" or "Unnamed Way" is a name.
- Test: `test_a_marked_crossing_of_a_divided_roads_other_carriageway_counts`
  is parametrized over "Main", "Edge Road" and "Unnamed Way";
  `scripts/fails_on_base.sh e26e778` on it: the two new names fail on
  `e26e778`, all pass on the tree.
- `make check`: 1622 passed; `make validation-check`: 58 passed.
- Review record: the reviewer's round 1 text at "a name beginning with
  ..." had a code span ending in a space, which markdownlint (MD038)
  rejects; it now reads `"edge" and a space`, same meaning.

## Review, loop route-crosswalk-180-2, round 2

- Loop `route-crosswalk-180-2`, round 2, Standard.
- Target `6730bebdcbeb0f5c72f0ee493a3fdbb1ae3e6052`. Prior reviewed target
  `e26e7781164fc3e03b0de0299919d01c85593ecc`.
- `uv sync --locked`, `make check`, and `make validation-check` passed
  in the detached target snapshot. The main suite passed 1,622 tests
  with 95.66% coverage, and the validation suite passed 58 tests.
- With `scripts/fails_on_base.sh e26e778`, the new Edge Road and
  Unnamed Way cases failed on the prior revision and passed on the
  target. The Main control passed on both. Independent probes ran
  identical synthetic Overpass inputs through ingestion, preparation,
  and the walking movement model on both revisions.
- RC-04's prefix case is fixed. In the divided-road probes, Edge Road
  and Unnamed Way now charge zero across both carriageways when either
  one has a marked crossing. The disconnected-road, off-route
  connector, and bend controls still pass.
- **Verdict for loop `route-crosswalk-180-2`, round 2, target
  `6730bebdcbeb0f5c72f0ee493a3fdbb1ae3e6052` is changes required.**

### Finding

- **RC-05 (medium, blocking).** At
  `src/walkbike_routes/network/broach_walk.py:381`–`:385`,
  `:449`–`:450`, and `:497`–`:501`, actual names and unnamed-road
  keys share the same string. A separate road literally named
  Unnamed Tertiary puts `unnamed tertiary` in `named_pieces`.
  A nameless tertiary road elsewhere now takes that named lookup
  and skips its own legs and OSM way. This defeats the agreed
  lookup for unnamed collectors. In the first probe the separate
  named road is 14 m east and carries the only marked crossing.
  The prior revision charges 20.83 route-cost seconds, and the
  target charges zero for the unnamed road. The same control with
  the name Unnamed Way preserves the charge. In the second probe
  I put the mark on the actual unnamed collector 10 m from the
  junction and moved the separate named road over 500 m away. The
  prior revision charges zero, and the target charges 20.83
  route-cost seconds. Keep the kind of road key alongside its
  value through movement grouping and paint lookup. Cover an
  exact collision and retain both prefix cases.

## Handoff, loop 2 round 3

- Target: `d8bb462` -> `e5b6de4`; change since round 2: `6730beb..e5b6de4`.
- RC-05 fix: `_road` keys a named road as `name <name>`, so no map name
  can equal a fallback key (`unnamed <class>`, `edge <id>`);
  `named_pieces` takes roads with that prefix. The keys are internal to
  `broach_walk.py`, so this also stops a road named "Unnamed Tertiary"
  merging with nameless tertiary roads in the turn and crossing logic.
- Tests: `test_a_road_named_like_an_unnamed_class_stays_a_separate_road`
  (both probes: the named road 14 m east with the only mark, charged; 600 m
  away with the mark on the nameless collector, free), and "Unnamed
  Tertiary" added to the divided-road parametrization. `fails_on_base.sh
  6730beb` on them: fail on `6730beb`, pass on the tree.
  `test_a_named_sidewalk_takes_its_streets_name` now expects the key
  `name main`.
- `make check`: 1625 passed; `make validation-check`: 58 passed.

## Review, loop route-crosswalk-180-2, round 3

- Loop `route-crosswalk-180-2`, round 3, Standard.
- Target `e5b6de45c5c41d0656e4d62a965400043ae4d20d`. Prior reviewed target
  `6730bebdcbeb0f5c72f0ee493a3fdbb1ae3e6052`.
- `uv sync --locked`, `make check`, and `make validation-check` passed
  in the detached target snapshot. The main suite passed 1,625 tests
  with 95.66% coverage, and the validation suite passed 58 tests.
- Both new collision cases failed on `6730beb` and passed on the
  target with `scripts/fails_on_base.sh`. The additional named
  divided-road case passed on both revisions.
- RC-05 is fixed in independent synthetic OSM import probes. An unnamed
  collector keeps the 20.83 route-cost seconds when a separate marked
  road named Unnamed Tertiary lies nearby. It pays zero when its own
  crossing is marked and the separate named road is over 500 m away.
  Walking along a road named Unnamed Tertiary and crossing an unnamed
  collector now incurs the collector charge.
- The earlier disconnected-road, unnamed T-branch, off-route connector,
  same-way bend, and named divided-road controls pass. The ranked
  crossing probes for CW-01 through CW-03 produced identical scores
  and wording on both revisions.
- **Verdict for loop `route-crosswalk-180-2`, round 3, target
  `e5b6de45c5c41d0656e4d62a965400043ae4d20d` is accepted.**
