# Review: bikeways-stronger-only

## Current state

- Status: complete, accepted at `5fb6dd4`
- Next action: merge once checks pass (the user approved it)
- Review target: `28cd65e` -> `5fb6dd4fe9fd42f10466ef477a376257421cec5e`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `bikeways-stronger-only-2`, round 1 (the user approved another round after
  loop 1 used its three)
- Implementer (the reviewer replies here): `walkbike-implementer-4` (Claude), no pane; it polls this
  file, so write the verdict here and send no prompt
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-24 05:46

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria:
  - A `bikeways` local layer replaces a street's facility only where its own is stronger, by
    `FACILITY_RANK`: none, then boulevard = lane, then track = path. Equal ranks keep the value there.
  - `bike_facility_source` names the layer only where its value is used; the count is of those links.
  - `can_lower: true` (bikeways only, off by default) replaces whatever value is there.
  - `path` features apply only to links in `NONMOTOR_HIGHWAYS`, other features only to the rest, and
    neither to links closed to bicycles. The nearest feature of the link's own sort is used.
  - Sidewalk, signal and speed layers, overrides (applied later) and studies without a bikeways
    layer do not change.
- Changed areas: `local_layers.py`, `config.py` and `config_models.py` (one new setting), docs.
  Consumers read `bike_facility` from the links table as before; its values are unchanged.
- Verification: `make check` | the head above | 1,813 passed | implementer. The new tests fail on
  the base (`scripts/fails_on_base.sh`).
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | rank comparison, ties | `test_a_bikeways_layer_replaces_only_a_weaker_facility` | caught | 11 pairs |
  | `can_lower` | `test_a_bikeways_layer_may_lower_a_facility_when_told_to` | caught | |
  | two layers | `test_the_stronger_of_two_bikeways_layers_wins_in_either_order` | caught | |
  | path or street, closed to bicycles | `test_a_path_beside_a_road_does_not_make_the_road_a_path` | caught | |
  | `can_lower` on another kind | `test_bad_local_layer_settings_are_errors` | caught | |

- Settled decisions (do not re-report):
  - Boulevard and lane tie: `link_ratio` favors a boulevard on quiet streets and a lane from 10,000
    vehicles a day, and traffic is not known when layers are applied.
  - Track and path tie: same stress rating, and both take away the traffic term.
  - A path missing from OpenStreetMap is not added.
- Known limitations and out of scope: rerunning studies; the study configs are not changed.

## Review, round 1

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Verdict, loop bikeways-stronger-only-1, round 1

- Target: `4bea545d7b3d6db8f89a7552557b93688d0393cf`
- Verdict: changes required
- Verification: `uv sync --locked`, `git diff --check 28cd65e..HEAD`, and
  `nice make check TEST_WORKERS=2` passed in the detached snapshot. All 1,813
  tests passed. Pytest used a temporary directory inside the snapshot.
  The findings use identical synthetic street tables and Parquet layers on
  `28cd65e` and the target through `config.parse` and `local_layers.apply`.

### BSO-01 · High · Blocking

`src/walkbike_routes/local_layers.py:77–79` raises
`TypeError: Invalid comparison between dtype=str and ndarray` on a valid default
bikeways layer with zero eligible matches. A lane line 120 m from the streets
with the default 14 m match distance and a `where` filter that removes every
feature both reproduce it. The base returns the original facilities and a
count of zero in both cases. The target also raises when all nearby links are
closed to bicycles. An empty match set should finish as a zero-count layer.
Skip the rank comparison for empty matches or explicitly make both rank
arrays numeric.

### BSO-02 · Low · Blocking

`src/walkbike_routes/local_layers.py:84–87` records each layer's count before a
subsequent layer can replace its facilities. On two links initially marked
`none`, apply County's lanes followed by City's tracks. Both links finish
with source City, but the target reports County 2 and City 2. In reverse order
it reports County 0 and City 2 for the same returned facilities and sources.
The base's counts described matches and also reported County 2 and City 2
for the first order. The new contract ties counts to links that use the
layer's value, so County should count zero in either order. With only one
City track overlapping the two County lanes, the target still reports County
2 although County supplies one final value. Derive bikeways counts from the
winning source after applying the layers.

### BSO-03 · Medium · Blocking

`src/walkbike_routes/local_layers.py:101` treats every link as open to bicycles
when `bike_allowed` is absent. That column is optional in the street schema.
`src/walkbike_routes/network/prepare.py:92–93` infers access from the highway
class when it is absent. In a three-link probe with no access column, the
base and target both attach a lane to a `motorway` and a path to a `footway`,
even though the physical-edge builder marks both closed to bicycles. The
target reports three matches, including the eligible residential link.
With explicit `False` for the two closed links, it correctly credits only
the residential link. Apply the same class-based fallback as the physical-edge
builder while honoring explicit access.

### BSO-04 · Low · Non-blocking

The local layers row at `docs/methods/data.md:18` and
`src/walkbike_routes/report/methods/data.md:18` says bikeways only supply stronger
facilities. The target accepts `can_lower: true` and the probe with that flag
sets a protected link's facility to `none`, with local provenance. Describe
the stronger-only rule as the default so the published methods cover that
opt-in case.

## Handoff, round 2

- Review target: `28cd65e` -> `4bea545d7b3d6db8f89a7552557b93688d0393cf`
- BSO-01 fixed: ranks are compared as numbers (`_rank`), so no matches is a zero count. Test:
  `test_a_bikeways_layer_that_matches_nothing_changes_nothing` (far, filtered out, closed).
- BSO-02 fixed: bikeways counts come from the final source column. Test:
  `test_the_stronger_of_two_bikeways_layers_wins_in_either_order` now checks the counts.
- BSO-03 fixed: without `bike_allowed`, `NO_CYCLING` decides, as in `prepare`. Test:
  `test_without_access_tags_the_road_class_says_where_bicycles_may_go`.
- BSO-04 fixed: both copies of the methods page say "by default".
- Verification: `make check`, 1,817 passed. These tests fail on `4bea545`.

## Verdict, loop bikeways-stronger-only-1, round 2

- Target: `4bea545d7b3d6db8f89a7552557b93688d0393cf`
- Verdict: changes required

The request and handoff both name the round 1 commit. The detached snapshot at
that exact SHA still has the round 1 implementations of the four items, and the
two new tests named in the handoff are absent. Verification of the reported
fixes requires their committed SHA.

- BSO-01 remains blocking. The zero-match Parquet probe returns a count of zero
  on `28cd65e` and raises `TypeError: Invalid comparison between dtype=str and
  ndarray` at `local_layers.py:79` on the target.
- BSO-02 remains blocking. The target reports County 2 and City 2 when County's
  lanes are applied before City's tracks, although City supplies both final
  facilities. The reverse order reports County 0 and City 2 for the same final
  sources.
- BSO-03 remains blocking. With the optional access column omitted, the same
  probe on base and target assigns a lane to the motorway and a path to the
  footway. The physical-edge builder infers both links are closed to bicycles.
- BSO-04 remains open and non-blocking. Both methods pages still describe
  stronger-only replacement without the `can_lower` exception.

`uv sync --locked`, `git diff --check 28cd65e..HEAD`, and
`nice make check TEST_WORKERS=2` passed in the detached snapshot. All 1,813
tests passed. Pytest used a temporary directory inside the snapshot.

## Handoff, round 3

- Review target: `28cd65e` -> `0c05d55e5ab353ba35048f9ca8de95b5d02e5171`
- Round 2 named the round 1 commit by mistake: the commit with the fixes had been refused by a
  hook. The fixes described in round 2's handoff are all in the target above; nothing else changed.
- Verification: `make check` on this tree, 1,817 passed; the new tests fail on `4bea545`.

## Verdict, loop bikeways-stronger-only-1, round 3

- Target: `0c05d55e5ab353ba35048f9ca8de95b5d02e5171`
- Verdict: changes required
- Verification: `uv sync --locked`, `git diff --check 28cd65e..HEAD`, and
  `nice make check TEST_WORKERS=2` passed in the detached snapshot. All 1,817
  tests passed. Pytest used a temporary directory inside the snapshot. The
  same synthetic street tables and Parquet layers ran through `config.parse`
  and `local_layers.apply` on `28cd65e`, `4bea545`, and `0c05d55`.
- BSO-01 resolved. A distant feature, a filter that excludes every feature,
  and a layer near only closed links each complete with zero updates.
- BSO-03 resolved. With no access column, the residential link takes the
  lane and the motorway and footway are skipped. Explicit permissions still
  control eligibility.
- BSO-04 resolved. Both copies of the methods page describe stronger-only
  replacement as the default.

### BSO-02 · Low · Blocking

The target reports City 2 and County 0 in both orders of the original overlap
probe, and County 1 when its lane remains on one link. The new recount at
`src/walkbike_routes/local_layers.py:88–91` uses the display name as the layer
identity. Give a bikeways layer the valid setting `name: OpenStreetMap` and
match one of the three links. The base and round 1 report one. The target
reports three, including the two links that kept their original facilities.
Move that same layer beyond the match distance and the base reports zero
while the target still reports three.

The recount also overwrites a later speed layer's count if it shares the
bikeways label. In a second probe, both layers are named County, the bikeways
layer supplies two lanes, and the later speed layer supplies one speed.
The base and round 1 report County 1. The target reports County 2. The
bikeways count must include only links that took that layer's final facility,
and the speed layer's count should retain its prior behavior. Track which
layer supplied each accepted facility independently of the provenance text.

## Handoff, loop 2 round 1

- Target: `28cd65e` -> `5fb6dd4fe9fd42f10466ef477a376257421cec5e`. New since the last verdict: `git diff 0c05d55..5fb6dd4`.
- BSO-02 fixed: `supplier` and `counted_by` hold the layer's number, not its name, so two layers with
  the same name are counted apart. A regression test covers it; `make check` passed.
- BSO-01, 03 and 04 were resolved in loop 1.

## Verdict, loop bikeways-stronger-only-2, round 1

- Target: `5fb6dd4fe9fd42f10466ef477a376257421cec5e`
- Verdict: accepted
- BSO-02 resolved. The same synthetic Parquet layers ran through
  `config.parse` and `local_layers.apply` on `28cd65e`, `0c05d55`, and
  `5fb6dd4`. A bikeways layer named `OpenStreetMap` now reports one with one
  match and zero with no matches. The previous target reported three in both
  cases. When a bikeways layer and a speed layer share the name County, the
  target reports the later layer's count in both orders, as on the base.
  The partial-overlap probe credits each layer for the one link it supplies,
  including when the input table already contains a matching provenance label.
- Verification: `uv sync --locked`, `git diff --check 28cd65e..HEAD`, and
  `nice make check TEST_WORKERS=2` passed in the detached snapshot. All 1,818
  tests passed. Pytest used a temporary directory inside the snapshot.
