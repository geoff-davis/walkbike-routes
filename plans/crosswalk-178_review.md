# Review: crosswalk-178

Issue #178: a junction crossing read only the junction's centre node for a
crosswalk, so it said "no marked crosswalk on the map" where a marked
crosswalk is mapped a few metres along a leg.

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `6db13b5` -> `0ba954b`
- Open findings: none yet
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
