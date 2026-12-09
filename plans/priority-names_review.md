# Review: priority-names

## Current state

- Status: ready for reviewer
- Next action: reviewer verifies round 2
- Review target: `63bb050` -> `db42802` (round 2; round 1 was `db0385f` -> `63bb050`)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `priority-names-1`, round 2 of at most 3 (the cap is
  per loop; a further loop, `priority-names-2`, starts only when the user
  says so)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 07:42`

## Handoff, round 1

- Tier: Standard (changed naming logic for every exposure place).
- Intended behavior and acceptance criteria (geoff-davis/bike-safety-ca#219
  and #222):
  - #222: one place has one name in every list. A street place is named by
    the two ends of its whole run: the links it joins with (same name,
    points and factors, meeting at nodes) whether or not they carry flow.
    So the joint list and a destination's list, whose places of one street
    can cover more or less of it, name it alike. A junction is named by
    every street at all its nodes (`Places.junction_nodes`: `same_junction`
    followed from node to node over the whole network), not by the streets
    at its busiest node.
  - #219: no bare street name where a street is close by: an end of a run
    meeting no named street takes the nearest named street within 80 m
    (`Places.street_near`, the existing `_nearest` radius). Places of one
    list (streets, or crossings and junctions) that still share a label
    get a side (`places.tell_apart`): "(west)"/"(east)" or
    "(south)"/"(north)" along the way they spread most; "(Nth from the
    west)" for three or more.
  - Joining, people, points, ranks and geometry are unchanged: only labels
    change.
- Changed areas and affected producers and consumers:
  - `analysis/places.py`: `junction_nodes`, `street_near`, `tell_apart`;
    `junction_names` now unions streets over `junction_nodes`. Its callers:
    `Places.junction` (used by `junction_groups`, so by
    `exposure_crossings`), and `screens._crossing_places` (junction
    candidates), which now also name a junction by all its streets.
  - `analysis/exposure_streets.py`: the grouping moved into `_joined`, used
    for both the places (links with flow) and the runs (all risky links);
    names come from the run; `tell_apart` before ranking.
  - `analysis/exposure_crossings.py`: `tell_apart` before ranking.
  - `docs/methods/risk.md` and its packaged copy
    `src/walkbike_routes/report/methods/risk.md`: how places are named.
  - Consumers of `label` (report tables, map, site export, combined lists)
    read the saved label unchanged.
- Pattern inventory: every place naming path for the priority lists is
  covered: street places (`exposed_streets`), crossings
  (`places.crossing`, unchanged; only `tell_apart` added) and junctions.
  Not changed: the improvement screens' section names
  (`barriers.barrier_sections` -> `section_label`); they are not the
  priority lists the issues name.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | 63bb050 tree | 1490 passed, coverage 95.66% | implementer |
  | `scripts/fails_on_base.sh db0385f` with the four behaviour tests in `tests/test_place_names.py` (all but the `tell_apart` unit test, which imports a new name) | base db0385f | all four fail on base ("Long Road near First Street", "near Second Street", "Big Road and Cross Street"), pass on head | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | Two lists use different lengths of one run: same name | test_lists_that_use_more_or_less_of_a_street_name_it_alike | caught | |
  | Run end meets no street, a street within 80 m | test_lists_that_use_more_or_less_of_a_street_name_it_alike | caught | |
  | Run end meets no street, none within 80 m | test_an_end_meeting_no_street_is_named_by_the_street_nearest_it; test_exposure.py:151 (bare "Main Street", ends 100 m from Oak Street) | caught | |
  | Two places of one run in one list | test_two_places_of_one_name_in_a_list_say_which_side_each_is | caught | |
  | Three alike, spread north-south | test_tell_apart_goes_along_the_way_places_spread_and_counts_past_two | caught | |
  | Junction busiest at a node missing one of its streets | test_a_junction_has_one_name_whichever_of_its_nodes_is_busiest | caught | |
  | Side streets 40 m apart along one road stay two junctions | test_side_streets_a_few_metres_apart_along_one_road_stay_two_junctions (existing) | caught | `same_junction` unchanged |

- Settled decisions (do not re-report):
  - The user chose naming by the whole run (2026-12-08), accepting that a
    name can span more street than a place covers; the map's highlight and
    the listed length show the place itself.
  - The 80 m radius is the existing `Places._nearest` default.
- Known limitations and out of scope:
  - Labels are saved when a run is scored, so existing runs show the new
    names only after a new `run`; this slice exports nothing.
  - The joint list and a destination's list tell alike-named places apart
    separately, so a side suffix can appear in one and not the other.
  - Drop-off points differ between the joint list (all destinations' car
    trips) and one destination's, so where they differ a run, and its
    name, can differ too.
  - Checked on made-up streets only (tests use no real-city data).

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Reviewer verdict, loop priority-names-1, round 1

- **Changes required** for `priority-names-1`, round 1 (Standard).
- Exact target on `priority-names` is
  `db0385f55e775922730c8598741835d2cd1a89a7..63bb050904899191d493a84ed17850324e0329cb`.
- All 66 focused exposure and naming tests passed on `63bb050`.
  The four new behavior assertions failed as expected on `db0385f`.
  The probes below used synthetic networks and the same inputs on both revisions.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` passed all 1,490 tests and `make validation-check` passed all 58.

### PN-1 — A new junction label changes crossing grouping and rank

Medium, blocking. `src/walkbike_routes/analysis/places.py:91`.

Put three junction nodes `a`, `b` and `c` within 60 m of one another on
separate vertical segments of Big Road. Connect `a` to `b` with Lane One
and `b` to `c` with Lane Two. `same_junction` holds for `a,b` and `b,c`.
It returns false for `a,c`, which share only Big Road and have no direct
link. Use two routes that cross Big Road at `a` and `c` with weights 10 and
7, with no crossings at `b`. `crossing_events` emits the same two keys
on both revisions.

`db0385f` returns two ranked rows with 10 and 7 people and exposure scores
20 and 14. `63bb050` computes the same whole-junction label for both flow
keys, which makes `junction_groups` join them. It returns one row with 17
people and exposure 34. The existing label-equality grouping heuristic now
consumes the new display label, even though joining, people and ranks are
required to stay the same.

### PN-2 — A divided junction still takes its nearby street from the active node

Medium, blocking. `src/walkbike_routes/analysis/places.py:185`.

Put Big Road's two carriageway nodes 40 m apart and connect them with an
unnamed link. Give the junction no other incident named road. Put West Lane
30 m west of one node and East Lane 25 m east of the other. `same_junction`
identifies the two nodes as one place. Score one destination crossing only
at the western node and another crossing only at the eastern node.

Both revisions produce `Big Road near West Lane` for the first list and
`Big Road near East Lane` for the second. On the target the adjacent-name
set comes from all junction nodes, but the nearby-street lookup still
uses the current node. The same junction must have a list-independent name.

### PN-3 — A generated side suffix can duplicate an existing label

Low, blocking. `src/walkbike_routes/analysis/places.py:240`.

Score three separated risky streets with no other named road within 80 m.
Give the first two the mapped name `Long Road` and the third the mapped
name `Long Road (east)`. The base returns the two bare `Long Road` labels
and the existing `Long Road (east)` label. The target renames the second
road to `Long Road (east)`, colliding with the third. The list still
contains duplicate names because `tell_apart` groups only the original
labels and never reserves or checks the generated ones.

### PN-4 — Full-run lookup allocates a copy of the run for each link

Medium, blocking. `src/walkbike_routes/analysis/exposure_streets.py:172`.

Build a linear road of 1,000, 2,000 and 4,000 connected links with one
name, one risk score and identical factors. Give flow to only the first
link. `exposed_streets` produces the same single row on both revisions.
`tracemalloc` around `exposed_streets` measured peaks of 0.9, 1.7 and
3.3 MiB on `db0385f`, and 10.1, 35.2 and 131.4 MiB on `63bb050`.

The inner comprehension rebuilds `tuple(run)` for each link, so one
run of length N stores N copies of an N-element tuple. Looking up the
whole-run label must avoid this quadratic allocation.

## Handoff, round 2

- Target: `63bb050` -> `db42802`. Each finding has a test in
  `tests/test_place_names.py` built from the reviewer's probe.
- PN-1 fixed: `junction_groups` joins keys by each node's own streets
  (`Places.node_names`, the round-0 naming), so grouping, people and ranks
  are as on main; the label shown is `Places.junction` of the busiest key.
  Test: `test_a_junction_name_does_not_join_nodes_that_are_apart`.
- PN-2 fixed: a one-street junction takes the street nearest the mean point
  of all its nodes (`junction_names`), whichever node a list uses. Test:
  `test_a_divided_junction_takes_the_street_near_its_middle_whichever_node_is_used`.
- PN-3 fixed: `tell_apart` reserves every label in the list; a side that
  would repeat one takes a number, "(east, 2)". Test:
  `test_a_side_never_repeats_a_name_already_in_the_list`.
- PN-4 fixed: `run_of` maps each link to its run's root, looked up in the
  runs dict. Test: `test_a_long_run_is_named_without_a_copy_of_it_for_each_link`
  (2,000 links, tracemalloc peak under 15 MiB; 63bb050 took about 35).
- Verification: `make check` on db42802's tree, 1494 passed.
  `scripts/fails_on_base.sh 63bb050` with the four tests: all four fail on
  63bb050, pass on head.
