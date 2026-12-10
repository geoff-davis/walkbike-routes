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
