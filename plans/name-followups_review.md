# Review: name-followups

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `7336195` -> `5b18647`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `name-followups-1`, round 1 of at most 3 (the cap is
  per loop; the user has allowed further loops if needed)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 17:11`

## Handoff, round 1

- Tier: Standard (changed naming logic).
- Context: follow-ups to `priority-names` (PR #164) for
  geoff-davis/bike-safety-ca#219, found by re-rendering real studies with
  it. Two kinds of name were left: a street and a crossing of one mode with
  the same name (each list told only its own places apart), and street
  stretches named by their street alone (neither end meets a street and
  none is within 80 m).
- Intended behavior and acceptance criteria:
  1. `places.tell_apart_lists(*frames)`: labels shared between one mode's
     street and crossing lists get a side, as `tell_apart` gives within a
     list. Labels found in one list only are unchanged. A new side never
     repeats any label already in either list (`tell_apart` takes the
     lists' labels as `taken`). Called at the end of `exposure()` and
     `combined_exposure()`, so every list a run or the joint lists make.
  2. `exposed_streets` `run_ends`: when no end gives a name (no street
     meeting it, none within `NEAR_M` = 80 m), each degree-1 end takes the
     nearest street within `FAR_M` = 300 m; a run with no degree-1 node (a
     loop) takes the one nearest the middle of its links. Still worked out
     once per run.
- Changed areas: `analysis/places.py` (`NEAR_M`, `FAR_M`,
  `street_near(..., within_m)`, `street_near_point`, `tell_apart_lists`,
  `tell_apart(..., taken)`), `analysis/exposure_streets.py`
  (`run_ends`), `analysis/exposure.py` (calls), the naming paragraph of
  `docs/methods/risk.md` and its packaged copy. Consumers: every street and
  crossing list (report tables, maps, site export) read the label.
- Tests (`scripts/fails_on_base.sh origin/main` with both: both fail on
  7336195, pass on head):
  - `test_a_street_and_a_crossing_of_one_mode_never_read_alike`
  - `test_a_stretch_with_no_street_near_its_ends_names_one_further_off`
  - Updated: `test_streets_join_same_named_neighbours_and_skip_places_without_risk`
    (Main Street's ends meet nothing within 80 m; it is now
    "Main Street near Oak Street") and the PN-6 call count (4: each end
    near, then further off, once per run).
- Verification: `make check` 1505 passed; `make validation-check` 58
  passed. On one real study's saved run (data not in the repository),
  scoring with head gave 0 shared and 0 bare labels across its four lists,
  against 3 and 6 on 7336195.
- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | label in both lists | cross-list test | caught | sides across lists |
  | label in one list only | cross-list test ("Oak Lane") | caught | unchanged |
  | new side equals an existing label | cross-list test ("(west, 2)") | caught | |
  | no end within 80 m, one within 300 m | far-end test | caught | |
  | run with no degree-1 node | not exercised | | loop run; middle used |
  | nothing within 300 m | existing tests | survived | bare name stays |

- Settled decisions: sides as the way to tell names apart (from
  `priority-names`); 300 m as the further limit.
- Known limitations: an unnamed street ("unnamed service") stays unnamed,
  but now says what it is near when something is within 300 m.

## Reviewer verdict, loop name-followups-1, round 1

- **Accepted** for `name-followups-1`, round 1 (Standard). NF-1 is non-blocking.
- Exact target on `name-followups` is
  `7336195d43d1f40fa456079dfd9f5d7bad95227e..5b1864728e2e35c02227ad1713371cc0f48b0c8e`.
- All 106 focused exposure, screen and naming tests passed on `5b18647`.
  Both new tests failed as expected on `7336195`. In the independent
  fixture, both `exposure` and `combined_exposure` returned a street and
  crossing called `Big Road` on the base. The target gave them west and
  east suffixes. Keys, counts, risk scores, ranks and geometry matched.
- The farther-street probe named a street at 150 m and at 300 m.
  The 301 m probe retained a bare name. A closed run used its middle
  to find a street 190 m away.
- Locked offline sync and `git diff --check` passed. On Python 3.15.2,
  `make check` passed all 1,505 tests and `make validation-check` passed all 58.

### NF-1 — The methods page describes a fallback at each individual end

Low, non-blocking. `docs/methods/risk.md:81` and its packaged copy at
`src/walkbike_routes/report/methods/risk.md:81`. Home is
`geoff-davis/bike-safety-ca#219`.

Put West Lane 50 m from one end of a risky stretch of Long Road and
East Lane 190 m from the other, with no incident streets. Both revisions
return `Long Road near West Lane`. The target's new wording implies a
separate 300 m fallback for the east end. The code applies the farther
search only when neither end supplies a name, which matches the handoff.
