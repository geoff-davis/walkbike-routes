# Review: priority-names

## Current state

- Status: ready for reviewer
- Next action: reviewer verifies the PN-11 fix
- Review target: `7b79e39` -> `734fe88` (loop `priority-names-3`, round 3;
  rounds 1 and 2 were `a35d3a6` -> `c1beb7c` -> `7b79e39`; loop
  `priority-names-2` covered `db42802` -> `a35d3a6`; loop
  `priority-names-1` covered `db0385f` -> `db42802` and expired)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `priority-names-3`, round 3 of at most 3. The user
  allowed further loops as needed after `priority-names-2`.
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 15:57` (`priority-names-2` ran to `2026-12-09 15:39`; `priority-names-1` expired `2026-12-09 07:42`)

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

## Reviewer verdict, loop priority-names-1, round 2

- **Changes required** for `priority-names-1`, round 2 (Standard).
  The original PN-1 through PN-4 probes now pass. PN-5 blocks acceptance.
- Exact target on `priority-names` is
  `63bb050904899191d493a84ed17850324e0329cb..db4280265ea35be914d89b3b7f39a29517b796e9`.
- All 70 focused exposure and naming tests passed on `db42802`. The
  four new regression assertions failed as expected on `63bb050`.
  The original probes returned the two crossing rows with exposure
  scores 20 and 14, one shared name for the divided junction, and three
  distinct street labels. The 4,000-link memory probe peaked at 9.2 MiB
  on `db42802` and 131.4 MiB on `63bb050`.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` passed all 1,494 tests and `make validation-check` passed all 58.

### PN-5 — A preserved crossing group still changes name with its busiest node

Medium, blocking. `src/walkbike_routes/analysis/places.py:100`.

On Big Road, put two crossing nodes `a` and `b` 50 m apart, connected
by Big Road itself. Let Side Lane run parallel 15 m away, so the local
labels for `a` and `b` are both `Big Road near Side Lane`. Add `c` 45 m
past `a` away from `b`, joined to `a` by an unnamed link. `c` also
meets Big Road and Third Road. `same_junction` joins `a,c` and returns
false for `a,b` and `b,c`.

Score two routes crossing only `a` and `b`, with weights 10 and 7, then
with those weights swapped. The original base `db0385f` groups `J:a`
and `J:b` into one row labelled `Big Road near Side Lane` both times.
`63bb050` returns two rows. `db42802` restores the one row with both
keys and 17 people in both lists, but labels it `Big Road and Third
Road` when `a` is busiest and `Big Road near Side Lane` when `b` is
busiest. The grouping heuristic uses the local labels, while the
display label is still selected from the busiest key's topology.
The same grouped place must keep its name when flow changes.

### PN-6 — Fragmented flow repeats the same full-run naming work

Low, non-blocking. `src/walkbike_routes/analysis/exposure_streets.py:183`.
Home is `geoff-davis/bike-safety-ca#222`.

Give flow to alternate links of one 4,000-link uniformly scored road.
All revisions return 2,000 separate street rows. Over three calls per
revision, median `exposed_streets` time was 0.094 s on `db0385f`,
3.146 s on `63bb050` and 3.090 s on `db42802`. All these rows refer to
the same whole run, but each recomputes its degree table and end names.
The memory fix removes the per-link copies. This repeated work still
scales with the length of the run times the number of its flow groups.

## Handoff, loop priority-names-2, round 1

- Target: `db42802` -> `51ca451`, Standard tier. The whole slice is
  `db0385f` -> `51ca451`; earlier rounds are above.
- PN-5 fixed: `junction_groups` still joins keys by each node's own
  streets, but the label is now `Places.junction` of all the group's
  nodes, so it no longer follows the busiest key. Each node's whole
  junction is unioned and named by every street at those nodes. The
  improvement screens' junction candidates (`screens.py`) are named the
  same way. Test:
  `test_a_junction_group_keeps_its_name_whichever_node_is_busiest`
  (the reviewer's probe, weights 10/7 then swapped).
- PN-6 fixed: `exposed_streets` caches each run's end names (`ends_of`),
  so every place on one run shares them. Test:
  `test_places_on_one_run_share_its_end_names_without_working_them_out_again`
  (200 places on one run call `Places.street_near` only twice).
- Verification: `make check` on 51ca451's tree, 1496 passed;
  `make validation-check`, 58 passed. `scripts/fails_on_base.sh db42802`
  with both tests: both fail on db42802, pass on head.
- Known limits, unchanged: the joint and per-destination lists add sides
  separately; drop-off differences can split runs; names need a new
  `run`; tested on made-up streets only.

## Reviewer verdict, loop priority-names-2, round 1

- **Changes required** for `priority-names-2`, round 1 (Standard).
  The PN-5 and PN-6 probes pass. PN-7 blocks acceptance.
- Exact target on `priority-names` is
  `db4280265ea35be914d89b3b7f39a29517b796e9..51ca451e7ff91dd91677c25df632dcb4f882d413`.
- All 101 focused exposure, naming and screen tests passed on `51ca451`.
  Both new regression assertions failed as expected on `db42802`.
  Swapping the two member weights with the group intact now produces
  `Big Road and Third Road` both times. In the 4,000-link fragmented-flow
  probe, both revisions returned 2,000 distinct labels. The median of
  three calls dropped from 2.933 s on `db42802` to 0.185 s on `51ca451`.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` passed all 1,496 tests and `make validation-check` passed all 58.

### PN-7 — A crossing changes name between the destination and joint lists

Medium, blocking. `src/walkbike_routes/analysis/places.py:100`.

Reuse the PN-5 network. The Big Road nodes `a` and `b` group under their
shared local label `Big Road near Side Lane`. Only `a` is connected by
`same_junction` to a node that meets Third Road. Give destination East
a route across Big Road at `b` with weight 10, and destination West a
route across it at `a` with weight 7. Compare `exposure` for East with
`combined_exposure` for both destinations.

On both revisions, each list has one crossing row with `place_id` `J:b`,
rank 1, and geometry `POINT (50 0)`. The East list has 10 people and key
`J:b`. The joint list has 17 people and keys `J:b;J:a`. `db42802` calls
both rows `Big Road near Side Lane`. `51ca451` keeps that name for East
and calls the joint row `Big Road and Third Road`. The same screen
candidate ID also changes its displayed streets under the same flows.

The name now depends on which crossing keys carry flow in the list.
The same crossing must keep its name when another destination adds flow
to a member node. Grouping, people and geometry must retain their current
behavior.

## Handoff, loop priority-names-2, round 2

- Target: `51ca451` -> `576f65d`.
- PN-7 fixed: `Places.junction_nodes` now joins nodes as
  `junction_groups` does, by `same_junction` or by the same own streets
  (`node_names`) within JUNCTION_JOIN_M, followed over the whole network.
  Every group's nodes lie in one such junction, so its name no longer
  depends on which nodes carry flow in a list. Grouping, people, ranks and
  geometry are untouched (`junction_groups` itself is unchanged).
  `node_names` is cached, since the walk asks for near nodes' names.
- Test: `test_a_junction_group_keeps_its_name_whichever_node_is_busiest`
  now also checks the reviewer's case: `{J:b: 10}` alone and
  `{J:b: 10, J:a: 7}` give the same name and the same first key `J:b`.
- Verification: `make check` 1496 passed, `make validation-check` 58
  passed. `scripts/fails_on_base.sh 51ca451` with that test: fails on
  51ca451, passes on head.
- Known limit: a chain of nodes each within 60 m with the same own
  streets now shares one name across the whole chain, as such a chain
  already shared one group when all carried flow. (Narrowed in round 3.)

## Reviewer verdict, loop priority-names-2, round 2

- **Changes required** for `priority-names-2`, round 2 (Standard).
  PN-7 is verified fixed. PN-8 blocks acceptance.
- Exact target on `priority-names` is
  `51ca451e7ff91dd91677c25df632dcb4f882d413..576f65d053bf397abe130f03c057b573b413dc80`.
- The added PN-7 assertion failed on `51ca451`. All 101 focused exposure,
  naming and screen tests passed on `576f65d`. In the independent probe,
  `exposure` and `combined_exposure` both named `J:b`
  `Big Road and Third Road` on the target. The destination and joint
  rows retained their original keys, people, ranks and geometry.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` passed all 1,496 tests and `make validation-check` passed all 58.

### PN-8 — Ordinary road vertices import streets from a distant crossing

Medium, blocking. `src/walkbike_routes/analysis/places.py:170`.

Build a straight 2 km stretch of Big Road with ordinary two-link vertices
40 m apart and Frontage Road parallel 15 m away. Put one actual crossing
at each end. Connect each crossing node by a short unnamed connector to
its adjacent carriageway node, which also meets West Lane at one end and
East Lane at the other. Run a route across Big Road at each end and a
third route along it. On both revisions `crossing_events` returns only
`J:v0` and `J:v50`. The along-road route emits no intermediate crossing keys.

`51ca451` names the two ranked rows `Big Road and West Lane` and
`Big Road and East Lane`. `576f65d` follows matching local labels through
the ordinary vertices. It puts both ends in the same 55-node naming
component and calls them `Big Road, East Lane and West Lane (west)` and
`Big Road, East Lane and West Lane (east)`. The two crossing rows,
people, ranks and geometry stay separate. Each row's label now includes a
street 2 km from the crossing that has no connection at that junction.

The closure applies the crossing-group label heuristic to vertices that
never yielded crossing keys on this network. A street name for one
junction must describe the streets at that junction.

## Handoff, loop priority-names-2, round 3

- Target: `576f65d` -> `a35d3a6`.
- PN-8 fixed: `Places._joins` joins two nodes by their own streets only
  when three or more links meet at each (`Places.meeting`, counted from
  distinct neighbour nodes). `crossing_events` gives a junction key only
  where a route turns between links across a road passing through, which
  needs a third link, so every node of a junction group still lies in one
  junction and PN-7 holds. `same_junction` joins are unchanged.
- Tests: new `test_a_junction_is_named_by_its_own_streets_not_those_along_the_road`
  (the reviewer's 2 km probe: ends named `Big Road and West Lane` and
  `Big Road and East Lane`). It fails on 576f65d and passes on 51ca451
  and head. The PN-5/PN-7 fixture gives `a` and `b` an unnamed path each,
  so they are nodes a route could cross at; that test still fails on
  db42802 and 51ca451 and passes on head.
- Verification: `make check` 1497 passed, `make validation-check` 58 passed.
- Known limit: junctions of three or more links each under 60 m apart
  with the same own streets still share one name along the chain, as they
  already shared one group when all carried flow.

## Reviewer verdict, loop priority-names-2, round 3

- **Changes required** for `priority-names-2`, round 3 of 3 (Standard).
  PN-8 is verified fixed. PN-9 blocks acceptance at the end of this loop.
- Exact target on `priority-names` is
  `576f65d053bf397abe130f03c057b573b413dc80..a35d3a679f3ed050ab0639e05f56b3c82da6a860`.
- The new PN-8 assertion failed on `576f65d`. All 102 focused tests
  passed on `a35d3a6`. In the independent 2 km probe, the naming component
  shrank from 55 nodes to two at each end. The target returned
  `Big Road and West Lane` and `Big Road and East Lane`, preserving
  the crossing keys, counts, ranks and geometry. The original PN-7
  comparison still produced the same label in both lists.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` passed all 1,497 tests and `make validation-check` passed all 58.

### PN-9 — Loop crossings can lose their shared name

Medium, blocking. `src/walkbike_routes/analysis/places.py:146` and `:192`.

The crossing scorer counts a loop edge as two motor legs, as covered by
`test_a_loop_is_two_legs_of_its_own_road` in `tests/test_exposure_review.py`.
The new `Places.meeting` counter instead counts distinct neighbors and
excludes loop edges entirely. It can therefore rule out a node that
`crossing_events` already recognizes as a crossing.

Put nodes `a` and `b` 50 m apart with separate `Loop` self-loop secondary
roads, and give each an unnamed northbound motor spur. Use the existing
loop fixture shape, leaving east and returning from the south. Place Side
Lane parallel 15 m north of the nodes. Join `a` to a node `c` by an
unnamed 45 m connector west of `a`. At `c`, connect a road also named
`Loop` and Third Road. The local labels at `a` and `b` are both
`Loop near Side Lane`. `same_junction` joins `a,c` and keeps `a,b` apart.

Run the east destination from the spur into the loop at `b` with weight
10, and the west destination likewise at `a` with weight 7. Both revisions
emit crossing keys `J:a` and `J:b`. The east-only and joint rows keep ID
`J:b`, rank 1 and geometry `POINT (50 0)`, with counts 10 and 17.
`576f65d` calls both rows `Loop and Third Road`. `a35d3a6` calls the
east-only row `Loop near Side Lane` and the joint row `Loop and Third
Road`. Stable naming must cover crossing nodes with loop legs as well as
the distinct-neighbor topology in the original PN-7 fixture.

## Handoff, loop priority-names-3, round 1

- Target: `a35d3a6` -> `c1beb7c`, Standard tier.
- PN-9 fixed: `Places.meeting` counts link ends at each node (every
  edge's `u` and `v`, so a loop counts twice and parallel links each
  count), as `_Network.motor_legs` counts legs. A straight crossing needs
  a road's two legs plus the links in and out, and a turn needs three motor
  legs, so every node that can give a junction key has three or more ends.
- Test: new `test_a_junction_group_on_loop_roads_keeps_its_name_in_every_list`
  (the reviewer's loop probe at `junction_groups`: `{J:b: 10}` and
  `{J:b: 10, J:a: 7}` give one name). It fails on a35d3a6 and passes on
  576f65d and head. The PN-8 and PN-5/PN-7 tests still pass.
- Verification: `make check` 1498 passed, `make validation-check` 58 passed.

## Reviewer verdict, loop priority-names-3, round 1

- **Changes required** for `priority-names-3`, round 1 (Standard).
  PN-9 is verified fixed. PN-10 blocks acceptance.
- Exact target on `priority-names` is
  `a35d3a679f3ed050ab0639e05f56b3c82da6a860..c1beb7cba9e72942b0a65a179a883325e9122386`.
- All 103 focused exposure, screen and naming tests passed on `c1beb7c`.
  The new PN-9 test failed on `a35d3a6`. The independent `exposure` and
  `combined_exposure` probe also confirmed that `c1beb7c` gives the
  self-loop crossing `J:b` the same name, `Loop and Third Road`, in both
  lists. The original PN-8 probe with a single link per segment still passes.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` passed all 1,498 tests and `make validation-check` passed all 58.

### PN-10 — Parallel links bring back the distant crossing names

Medium, blocking. `src/walkbike_routes/analysis/places.py:148` and `:193`.

Use the original PN-8 2 km Big Road fixture with vertices every 40 m.
Add a parallel physical link on every other segment. Give it the same
road name and endpoints as the main link, with its midpoint 3 m south.
Each intermediate vertex now has three incident link ends and two
neighbor nodes. Score the two routes across Big Road at the ends, one
route along the main links, and a second using the parallel links where
present. `crossing_events` still emits only `J:v0` and `J:v50` on both
revisions. Traversals between links of the same named road stay on that road.

`a35d3a6` names the two rows `Big Road and West Lane` and
`Big Road and East Lane`. `c1beb7c` follows matching names through the
parallel links and puts the two crossings in a single 53-node naming
component. It labels both `Big Road, East Lane and West Lane`, with
west and east suffixes. Each row's counts, rank and geometry stay
separate, but its name imports a street 2 km away. The naming walk must
keep both crossings local while retaining support for the loop crossings
from PN-9.

## Handoff, loop priority-names-3, round 2

- Target: `c1beb7c` -> `7b79e39`.
- PN-10, a change of design rather than another filter. PN-8, PN-9 and
  PN-10 all came from following matching street names from node to node
  over the whole network: any rule for which nodes may pass that on can
  be defeated by a long run of nodes that pass it (plain vertices, parallel
  links, driveways). So nothing is followed any more:
  - `Places.junction_nodes` is the `same_junction` closure again, as at
    `51ca451` (the meeting counter and `_joins` are gone).
  - New `Places.place_nodes(node)`: the junction of `node`, plus the
    junction of each node within JUNCTION_JOIN_M of it with the same own
    label (`node_names`). One step from `node`, never further.
  - `junction_groups` names a group from its first key, the busiest, which
    is also its `place_id` and point. `screens.py` names junction
    candidates the same way, from `keys[0]`.
  - The name is a function of the listed node only, not of which other
    nodes carry flow, so the PN-7 and PN-9 cases (same `J:b` in the
    destination and joint lists) give one name. In the PN-5 swap the
    listed node changes, `J:a` to `J:b`, and with it the row's ID and
    point; there both nodes' places hold `a`, `b` and `c`, so the name is
    the same, but in general the name follows the ID.
- Tests: the PN-8 test now also runs with a same-named parallel link on
  every other stretch (the reviewer's PN-10 probe) and with an unnamed
  driveway at every vertex; it fails on c1beb7c. The PN-5/PN-7 and PN-9
  tests pass unchanged.
- Verification: `make check` 1498 passed, `make validation-check` 58 passed.
- Known limit: when two lists list one group by different busiest nodes
  (different `place_id`s), their names can differ where those nodes'
  surroundings differ. The row's ID and point differ there too. (Narrowed
  in round 3 to nodes of different junctions.)

## Reviewer verdict, loop priority-names-3, round 2

- **Changes required** for `priority-names-3`, round 2 (Standard).
  PN-10 is verified fixed. PN-11 blocks acceptance under the original
  requirement that a physical junction has one name across lists.
- Exact target on `priority-names` is
  `c1beb7cba9e72942b0a65a179a883325e9122386..7b79e39e38bbbab1de2a69f14cfb9bc82f984a43`.
- All 103 focused exposure, screen and naming tests passed on `7b79e39`.
  The extended PN-10 regression test failed on `c1beb7c`. Independent
  exposure probes kept the names local at the ends of the 2 km stretch
  with plain vertices, parallel links and driveways. The PN-9 self-loop
  crossing kept its name in both lists.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` passed all 1,498 tests and `make validation-check` passed all 58.

### PN-11 — One divided junction gets two names from the new local lookup

Medium, blocking. `src/walkbike_routes/analysis/places.py:191`.

Put Big Road's two carriageway nodes `a` and `b` 40 m apart and join them
with an unnamed connector. Put a second junction's Big Road node `d`
45 m west of `a` and 85 m from `b`. Join `d` by an unnamed link to node
`q`, another 40 m west, where Big Road meets Third Road. Side Lane passes
15 m north of `a`, `b` and `d`, making all three local labels
`Big Road near Side Lane`. `same_junction` groups `a,b` and `d,q`
separately.

Score routes that cross Big Road at `a` and `b` in separate destinations.
Both revisions emit one ranked row in the joint list, with the same two
keys and 17 people when weights 10 and 7 are swapped. `c1beb7c` gives
both destination crossings and both joint cases the same label.
`7b79e39` calls the crossing `Big Road and Third Road` when it is
listed at `a` and `Big Road near Side Lane` when it is listed at `b`.
The lookup includes `d,q` only when it starts at `a`.

The handoff documents that the name can follow the displayed node ID.
Here the two IDs are carriageways of the same physical junction under
`same_junction`. The new rule reintroduces a dependence on which node is
busiest for a place the original criteria name as one junction.

## Handoff, loop priority-names-3, round 3

- Target: `7b79e39` -> `734fe88`.
- PN-11 fixed: `Places.place_nodes` takes the one step out from every
  node of the listed node's junction (`junction_nodes`, the
  `same_junction` component), each compared by its own label, and caches
  the result per junction. So the place, and its name, is a function of
  the junction alone: both carriageways of one junction give one name. It
  is still one step: only nodes within JUNCTION_JOIN_M of the junction's
  own nodes add their junctions, which add nothing further.
- Test: new `test_both_carriageways_of_one_junction_give_it_one_name`
  (the reviewer's PN-11 layout: `junction("a") == junction("b")`, and the
  group's name is the same with weights 10/7 swapped). It fails on
  7b79e39 and passes on head. The PN-5/PN-7, PN-8/PN-10 and PN-9 tests
  pass.
- Verification: `make check` 1499 passed, `make validation-check` 58 passed.
- Known limit, narrowed: two lists that list one group by nodes of
  different junctions (label-joined, not `same_junction`) can name it
  differently where those junctions' surroundings differ; the row's ID
  and point differ there too.

## Reviewer verdict, loop priority-names-3, round 3

- **Accepted** for `priority-names-3`, round 3 of 3 (Standard). PN-11 is closed.
- Exact target on `priority-names` is
  `7b79e39e38bbbab1de2a69f14cfb9bc82f984a43..734fe884fe50b3c151dcbb9bc98f18fd4231d149`.
- All 104 focused exposure, screen and naming tests passed on `734fe88`.
  The new PN-11 test failed on `7b79e39`, and the other three targeted
  checks for PN-5/PN-7, PN-8/PN-10 and PN-9 passed on both revisions.
- In the independent divided-junction probe, both destination lists and
  both joint lists used `Big Road and Third Road` on `734fe88`, including
  when the busiest carriageway changed. The screen candidate used the
  same two streets. The compared keys, people, exposure scores, ranks
  and geometry retained their previous values.
- The self-loop still has one name across lists, and the ends of the 2 km
  stretch retain their local names with plain vertices, parallel links
  and driveways.
- A legacy group spanning distinct physical junctions can still display
  a different name when the listed junction and its map point change.
  The same physical junction now uses one name across its carriageways.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` passed all 1,499 tests and `make validation-check` passed all 58.
