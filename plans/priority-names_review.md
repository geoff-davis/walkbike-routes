# Review: priority-names

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `db0385f` -> `63bb050`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `priority-names-1`, round 1 of at most 3 (the cap is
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
