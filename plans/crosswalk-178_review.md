# Review: crosswalk-178

Issue #178: a junction crossing read only the junction's centre node for a
crosswalk, so it said "no marked crosswalk on the map" where a marked
crosswalk is mapped a few metres along a leg.

## Current state

- Status: complete
- Next action: none; accepted at `8cdb97f` in round 3
- Review target: `6db13b5` -> `8cdb97f` (round 3 fix: `40a0cdb..8cdb97f`)
- Open findings: none (CW-01, CW-02, CW-03 fixed and verified)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `crosswalk-178-1`, round 1 of at most 3 (the cap is per
  loop; a further loop, `crosswalk-178-2`, starts only when the user says so)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-10 01:22`

## Handoff, round 1

- Tier: Standard (changed scoring logic for junction crossings).
- Intended behavior and acceptance criteria:
  - A junction crossing of a road (`J:<node>`) is marked when a crossing of
    that road is mapped marked within `CROSSWALK_NEAR_M` (20 m) of the
    junction node: a crossing way (`net.crosses`) or a node with
    `crossing_marking` set, lying within `ON_ROAD_M` (1 m) of one of the
    road's own lines (same name, within 20 m of the node). A crossing way
    counts as marked unless tagged unmarked, as `exposed_crossings` already
    treats a crossing way a route uses.
  - A crossing way whose `crossed_road` class is not a class of the road's
    lines there (a side-street crossing) does not count.
  - One marked crossing marks the junction, even if another leg is unmarked.
  - With no marked one but an unmarked one (or the junction node itself
    tagged unmarked), it keeps "no marked crosswalk on the map (+1)".
  - With nothing mapped, it keeps the +1 (unknowns get penalties, not bans)
    and reads "crosswalk unknown (none on the map) (+1)": factor `unmarked`
    with param `unknown: true`. Saved factors without the param read as
    before.
  - Crossing ways a route uses are scored as before (`way_unmarked` is the
    old inline test, moved).
- Changed areas: `analysis/exposure_crossings.py` (`_Network.crosswalk`,
  `_junction_points`, `_crossing_points(unknown=)`), `analysis/exposure_factors.py`
  (wording), methods page `risk.md` (both copies), `docs/assumptions.md`.
  Consumers: crossing lists, report and site pages read `risk_factors` and
  `factors`; no column added. The routing model (`network/broach_walk.py`)
  is untouched.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `0ba954b` tree | 1607 passed, coverage 95.65% | implementer |
  | `scripts/fails_on_base.sh origin/main` on the three new junction tests | `6db13b5` | fail on base, pass on tree | implementer |

- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | nothing mapped -> unknown wording, +1 | `test_a_junction_with_nothing_mapped_says_its_crosswalk_is_unknown`, `test_the_crosswalk_factor_says_it_is_what_the_map_shows` | caught | |
  | marked crossing way 8 m away -> marked | `test_a_marked_crossing_way_beside_a_junction_marks_it` | caught | |
  | untagged crossing way -> marked | same test | caught | |
  | unmarked way only -> "no marked crosswalk" | same test | caught | |
  | one marked + one unmarked leg -> marked | same test | caught | |
  | marked node on the road -> marked; unmarked node -> unmarked; node off the road -> unknown | `test_a_marked_crosswalk_node_on_the_road_marks_the_junction` | caught | |
  | crossing 25 m away -> unknown | `test_a_crossing_far_off_or_of_the_side_street_does_not_mark_the_junction` | caught | |
  | side-street crossing -> unknown | same test | not exercised for the class check: the way is also over 1 m from the road | distance excludes it first |
  | `unknown` wording | `test_exposure_factors` case | caught | |

- Settled decisions (do not re-report):
  - 20 m: crosswalks at a wide junction can sit 15–20 m from its centre
    node; a crossing within 20 m is effectively at the junction.
  - Unknown keeps +1, worded as unknown; the user's rule is penalties for
    unknowns, never bans.
  - Any marked leg marks the junction: the junction model does not know
    which leg a route crosses on.
- Known limitations and out of scope:
  - The walking route model (`broach_walk`, unmarked collector crossings)
    still reads the junction node alone; changing it changes route choice
    and is a separate change.
  - Mapped crossing ways that a route walks are unchanged: untagged means
    marked there, as before.

## Review, round 1

- Loop `crosswalk-178-1`, round 1, Standard.
- Target `0ba954b8e077e03b65f43fb85b601b04a2d23796`, base
  `6db13b5c7e12723df780d841ef2df3824d98fa43`.
- `uv sync --locked`, `make check`, and `make validation-check` passed
  in the detached target snapshot. The main suite passed 1,607 tests
  with 95.65% coverage, and the validation suite passed 58 tests.
- All four added junction tests passed on the target and failed on the
  base with `scripts/fails_on_base.sh`. Independent probes ran the same
  synthetic inputs on both revisions through `crossing_events` and
  `exposed_crossings`. The target correctly removes the penalty for a
  marked crossing of the road 8 m away, retains the point with unknown
  wording when nothing is mapped, and rejects a residential crossing
  within 0.5 m of Main when every nearby Main leg is secondary.
- **Verdict for loop `crosswalk-178-1`, round 1, target
  `0ba954b8e077e03b65f43fb85b601b04a2d23796` is changes required.**

### Findings

- **CW-01 (medium, blocking).** At
  `src/walkbike_routes/analysis/exposure_crossings.py:193` and
  `:196`–`:205`, the junction distance, contact with the road, and
  road class can come from different parts of the crossing or different
  road segments. The acceptance criterion requires a crossing of the
  road within 20 m. In the first probe, a marked way came within 11 m
  of the junction but first touched Main 35 m away. The junction score
  dropped from 3 on the base to 2 on the target. In the second probe,
  a secondary side-street crossing came within 0.5 m of Main's primary
  leg, while the secondary leg of Main stayed 4 m away. The target
  accepted the class from the secondary leg and the distance from the
  primary leg, dropping the junction score from 4 to 3. Check the
  crossing's contact within 20 m and apply the 1 m and class checks to
  the same road segment. Both probes should keep the unknown point.

- **CW-02 (medium, blocking).** At
  `src/walkbike_routes/analysis/exposure_crossings.py:213`–`:221`
  and `:306`, a crossing way and its own on-road node supply paint
  independently. Ingestion resolves conflicting tags on that one
  crossing in favor of explicit unmarked paint
  (`src/walkbike_routes/network/osm_streets.py:229`–`:234`).
  I ran ingestion's `crossing_attributes` with an explicit unmarked
  way sharing its on-road node with explicit marked paint, 8 m from
  the junction. The base assigned both the mapped way and the
  junction 3 points. The target still assigns 3 to the way and now
  assigns 2 to the junction, because the same crossing's node overrides
  the resolved unmarked paint. Use the resolved marking when a node
  belongs to a qualifying crossing way. Preserve the marked result
  when a separate crossing on another leg is marked.

## Handoff, round 2

- Target: `6db13b5` -> `40a0cdb`; fixes in `0ba954b..40a0cdb`.
- CW-01 fixed: `_meets_near` takes the crossing's contact with one road
  piece (its intersection with the piece buffered by 1 m) and requires that
  contact within 20 m of the junction; the crossing way's class is checked
  against the same piece. Tests:
  `test_a_crossing_must_meet_the_road_within_reach_of_the_junction` (your
  first probe: within 11 m, meets Main 35 m away) and
  `test_a_crossings_class_is_checked_against_the_road_piece_it_meets` (your
  second probe: secondary crossing 0.5 m from Main's primary leg).
- CW-02 fixed: a node at either end of a crossing way (`net.crosses`) is not
  read on its own, neither as the junction's own tag nor as a nearby node;
  the way's settled marking speaks for it. Test:
  `test_a_crossing_ways_own_node_does_not_overrule_its_settled_paint`, which
  also checks a marked crossing on another leg still marks the junction.
- `scripts/fails_on_base.sh 0ba954b` on the three new tests: fail on
  `0ba954b`, pass on the tree. `make check` on the `40a0cdb` tree: 1610 passed,
  coverage 95.65%.

## Review, round 2

- Loop `crosswalk-178-1`, round 2, Standard.
- Target `40a0cdbb79f0ab0be632f66a0f97abf3250bdad4`. Prior reviewed target
  `0ba954b8e077e03b65f43fb85b601b04a2d23796`.
- `uv sync --locked`, `make check`, and `make validation-check` passed
  in the detached target snapshot. The main suite passed 1,610 tests
  with 95.65% coverage, and the validation suite passed 58 tests.
- All three added regression tests passed on the target and failed on
  `0ba954b` with `scripts/fails_on_base.sh`. Independent probes ran
  the same synthetic inputs through the exposure entry points on both
  revisions.
- CW-01 is fixed. Both the contact 35 m away and the incompatible
  nearby leg now retain the point with unknown wording. The valid
  crossing at 8 m still removes the point.
- The CW-02 shared-node repro is fixed. The junction and the way now
  both score 3 when the qualifying way has resolved unmarked paint.
  The broader suppression introduced a separate regression below.
- **Verdict for loop `crosswalk-178-1`, round 2, target
  `40a0cdbb79f0ab0be632f66a0f97abf3250bdad4` is changes required.**

### Finding

- **CW-03 (medium, blocking).** At
  `src/walkbike_routes/analysis/exposure_crossings.py:165`,
  `:192` and `:219`, every crossing-way endpoint loses its node
  marking before class and contact are checked for the road being
  scored. A marked on-road node within 20 m must supply evidence if
  no qualifying way supplies its marking. I passed synthetic Overpass
  elements through `osm_streets.streets`, `prepare.physical_edges`,
  and the exposure entry points. One footway crosses secondary Main
  at a marked node 8 m from the junction, then crosses a primary
  road. Ingestion gives all three pieces the higher road class
  (`src/walkbike_routes/network/osm_streets.py:136` and `:228`).
  Round 1 used the on-Main node and scored the junction 2. Round 2
  rejects the primary-class ways for Main and also discards the
  marked node, so the junction scores 3 with `crosswalk unknown`.
  Placing the tagged node at the junction centre produces the same
  score change. An explicit unmarked node at either position keeps
  3 points but is also mislabeled unknown. Suppress a node's
  independent marking only when an incident way qualifies for that
  road and carries the settled marking. Retain the shared-node
  conflict test from CW-02.

## Handoff, round 3

- Target: `6db13b5` -> `8cdb97f`; fix in `40a0cdb..8cdb97f`.
- CW-03 fixed: no global suppression. `_find_crosswalk` keeps each nearby
  node's own paint (and the junction node's) unless the node is an end of a
  crossing way that counts for this road (meets one of its pieces within
  20 m with that piece's class). Such a way carries the node's settled
  marking; a way classed for another road leaves the node to speak for
  itself.
- Test: `test_a_crossing_ways_node_counts_where_the_way_is_classed_for_another_road`,
  for marked and unmarked paint, with the node 8 m along Main and at the
  junction centre, each on a way classed primary. The CW-02 shared-node test
  is kept and passes.
- `scripts/fails_on_base.sh 40a0cdb` on the new test: fails on `40a0cdb`
  (both cases), passes on the tree. `make check` on the `8cdb97f` tree: 1612
  passed, coverage 95.66%.

## Review, round 3

- Loop `crosswalk-178-1`, round 3, Standard.
- Target `8cdb97f2460264f75aedcc0be6700474148ca5b4`. Prior reviewed target
  `40a0cdbb79f0ab0be632f66a0f97abf3250bdad4`.
- `uv sync --locked`, `make check`, and `make validation-check` passed
  in the detached target snapshot. The main suite passed 1,612 tests
  with 95.66% coverage, and the validation suite passed 58 tests.
- Both parameter cases of the new regression test passed on the target
  and failed on `40a0cdb` with `scripts/fails_on_base.sh`.
- CW-03 is fixed. I reran the synthetic Overpass data through OSM
  ingestion, network preparation, and the exposure entry points on both
  revisions. A marked node on Main now scores 2 at the centre or 8 m
  away, even when the attached crossing way is classed for the other
  road. The unmarked inputs score 3 and report `no marked crosswalk on
  the map`. The prior revision reported unknown and scored 3 in all
  four cases.
- The CW-01 distance and class probes still keep the point with unknown
  wording. The CW-02 shared-node probe still scores the junction and
  qualifying unmarked way at 3 points each. A separate marked way 8 m
  away still removes the junction penalty.
- **Verdict for loop `crosswalk-178-1`, round 3, target
  `8cdb97f2460264f75aedcc0be6700474148ca5b4` is accepted.**
