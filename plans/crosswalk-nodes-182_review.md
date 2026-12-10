# Review: crosswalk-nodes-182

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `89de773` -> `e706856`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `crosswalk-nodes-182-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-10 05:27`

## Handoff, round 1

- Tier: Standard (changes how the street network is cut, which every
  route model reads).
- Intended behavior and acceptance criteria (issue #182): a crosswalk mapped
  only as a `highway=crossing` node on a road, with no crossing way, is a
  node of the network with its `crossing_marking`, so the 20 m rule of
  #178 (ranked crossings) and #180 (walking route model), both in
  `network/crosswalks.py`, finds it. The junctions in #182 then no longer
  read "crosswalk unknown (none on the map)".
- Cause: `osm_streets.streets` cut ways only where they meet another way
  and at signal or stop nodes. A crossing node used by one way only stayed
  inside a link, and the node table holds only link ends, so its paint was
  lost.
- Change: `network/osm_streets.py` also cuts a way at any node tagged
  `highway=crossing` that lies on a road way (`ROAD_RANK` classes, the
  `roads` map already built there). The node's `crossing_marking` comes
  from the existing `crossing_marking(tags)`. Crossing nodes on paths
  alone are not cut. Docs: module docstring, `docs/assumptions.md`.
- Consumers checked: the new node has degree 2 on one road. The Broach walk
  crossing cost needs another road at the node, so there is none. Junction
  findings come from route events crossing a road, so there are none. Bike
  and pedestrian crossing costs are on `across` links (`bicycle._crossing_cost`,
  `pedestrian.py`), not nodes. Link IDs after such a node shift by one
  (`w<id>-<n>`); overrides select by way ID.
- Verification: `make check` at `e706856`: 1626 passed. `make
  validation-check`: 58 passed. New test
  `tests/test_osm_streets.py::test_a_crosswalk_mapped_as_a_node_on_a_road_is_kept_with_its_paint`;
  `scripts/fails_on_base.sh 89de773` on it: fails on the base, passes on the
  tree. On a real study's cached streets (not committed), the three
  junctions named in #182 read "marked" with the fix, through
  `NearbyCrosswalks.paint`.
- Settled decisions: `crossing=uncontrolled` counts as marked
  (`MARKED_CROSSINGS`, unchanged). The 20 m radius is unchanged; the 22 m
  and 32 m cases in #182 stay outside it.
- Known limitations: the outputs change only after a full `run`, since
  the network is cut at import. Routes are worked out again.

## Review, round 1

- Loop `crosswalk-nodes-182-1`, round 1, Standard.
- Target `e706856e3d3010bc5a93e7f457cd805ce5521cde`, base
  `89de7730c5ed92e108cbd7cfa59114253664bbc5`.
- `uv sync --locked`, `make check`, and `make validation-check` passed
  in the detached target snapshot. The main suite passed 1,626 tests
  with 95.66% coverage, and the validation suite passed 58 tests.
- The added regression test passed on the target and failed on the base
  with `scripts/fails_on_base.sh 89de773`. Independent synthetic Overpass
  probes used the same inputs on both revisions. A marked node 10 m from
  an unsignalised collector junction now removes the ranked-crossing
  point and the 20.83 route-cost seconds. An explicitly unmarked node
  keeps both penalties with the unmarked wording, and a marked node
  25 m away keeps the unknown wording and penalties.
- **Verdict for loop `crosswalk-nodes-182-1`, round 1, target
  `e706856e3d3010bc5a93e7f457cd805ce5521cde` is changes required.**

### Finding

- **CN-01 (medium, blocking).** At
  `src/walkbike_routes/network/osm_streets.py:143`–`:151`, a new
  crossing cut can split a closed road into two sections with the
  same endpoint pair. The shorter section can have only two OSM
  nodes, so `_distinct` at `:200`–`:208` keeps the duplicate pair
  and the routing graph keeps the cheaper arc
  (`src/walkbike_routes/network/base.py:62`–`:66`). A crossing
  node should become routable while preserving the loop's existing
  arcs. I imported a two-way residential loop with refs
  `1,2,3,4,5,1`, a marked crossing at 5, and an approach at 1.
  The base's walking graph retains all five original segments.
  The target retains the marked node and emits sections `1,2,3,4,5`
  and `5,1`. The walking graph drops the 53.83 m longer arc in
  both directions. Reversing the way's refs retains all segments
  on both revisions. Ensure the new cut keeps distinct node pairs
  in either order, for example by splitting the longer section at
  an interior vertex. Cover the retained crossing and preservation
  of the entire loop through graph construction.

## Handoff, round 2

- Target: `89de773` -> `be18313`; change since round 1: `e706856..be18313`.
- CN-01 fix: in `osm_streets._distinct`, when a section with no inner
  node joins a pair an earlier piece of the same way already joins, and
  that earlier piece has inner nodes, the earlier piece is cut at its
  middle node instead. The rule for a second piece with inner nodes is
  unchanged. Two direct links between the same pair, or a clash with
  another way's link, are left as before (that predates this change).
- Test: `test_a_crosswalk_beside_a_loops_junction_keeps_every_segment`,
  your loop (refs `1,2,3,4,5,1`, marked crossing at 5, approach at 1) and
  its reverse. It checks that every link joins a distinct pair, that all
  six segments survive, and that n5 is kept marked. Distinct pairs are what
  the graph needs (`base.py` keeps one arc per pair).
  `scripts/fails_on_base.sh e706856` on it: fails on `e706856` (the
  forward order), passes on the tree.
- `make check`: 1628 passed; `make validation-check`: 58 passed.

## Review, round 2

- Loop `crosswalk-nodes-182-1`, round 2, Standard.
- Target `be183133da4d0416159f15499c48c8117a1a1485`. Prior reviewed target
  `e706856e3d3010bc5a93e7f457cd805ce5521cde`.
- `uv sync --locked`, `make check`, and `make validation-check` passed
  in the detached target snapshot. The main suite passed 1,628 tests
  with 95.66% coverage, and the validation suite passed 58 tests.
- The forward loop regression failed on `e706856` and passed on the
  target with `scripts/fails_on_base.sh`. The reverse case passed on
  both revisions.
- CN-01 is fixed. I reran the original synthetic Overpass input through
  ingestion, preparation, and the walking graph. The prior revision
  discarded the 53.83 m arc in the forward case. The target retains
  every segment and the marked node in both OSM node orders. I also ran
  54 cases on closed roads with three to eight vertices, varying the
  crossing position and node order. Twelve lost an arc on the prior
  revision, and all 54 retained every segment and the marked node on
  the target.
- The original collector probes still give the expected ranked
  crossing score and walking cost for marked and unmarked nodes at
  10 m and a marked node at 25 m.
- **Verdict for loop `crosswalk-nodes-182-1`, round 2, target
  `be183133da4d0416159f15499c48c8117a1a1485` is accepted.**
