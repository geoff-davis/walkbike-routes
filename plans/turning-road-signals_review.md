# Review: turning-road-signals

## Current state

- Status: complete
- Next action: merge, on the user's word
- Review target: `d2ff349` -> `21d166eb5174e574c6c67ea700e7cfcf382ff09e`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `turning-road-signals-1`, round 3 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-4` (Claude), no pane; it polls this
  file, so write the verdict here and send no prompt
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-23 21:25

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria:
  - A walking signal or crosswalk is not listed when all it crosses is a turning road or ramp
    (OSM `*_link`) with no usable traffic count that `traffic_band` puts in its lowest band.
  - It stays when the turning road has any count, when the assumed band is higher
    (`motorway_link`, `trunk_link`), or when another busy road meets the junction.
  - A mapped crossing takes its road's details the way the danger lists do: `nearest_road` is
    moved out of `exposed_crossings`, with no change to it.
  - Cycling changes, sidewalks and route results do not change. Saved runs need no rerouting.
  - The places are removed before destinations are added up and ranked, so others move up.
- Changed areas: new `analysis/turning_roads.py`; every reader of `screen.parquet` for a list (the
  report's own and joint tables, the maps' own and joint lists, the site export's `changes`).
- Pattern inventory: `scoring._signal_helps` still reads the raw screen, deliberately: it feeds the
  danger lists' people minimum, and such a place has no traffic points to reach the priority bar.
- Verification: `make check` at the target, exit 0, run by the implementer. The site export
  test fails on `d2ff349` (`scripts/fails_on_base.sh`); `tests/test_turning_roads.py` imports the
  new module, so it cannot run there.
- Effect on saved runs, run by the implementer: three joint walk signals leave (two in one
  study, one in another); no bike signal in 11 studies is at such a road.
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | No count, lowest band | left-out test, signal and crosswalk | exercised | |
  | Any count | 900 and 12,000 | exercised | |
  | Busier assumed ramp | `motorway_link` | exercised | |
  | Junction with a main road | `J:m`, `J:t;J:m` | exercised | |
  | Streets saved without the columns | report tests' small tables | exercised | nothing left out |

- Settled decisions (do not re-report): the walking model's class-based charge stays; matching it to
  the traffic assumption changes routes, so it waits for the next full rerun
  (`docs/assumptions.md`).
- Known limitations and out of scope: a junction where a collector or main road also meets keeps
  its signal, even if walks there mostly cross the turning road.

Another run is using this computer: please use `nice make check TEST_WORKERS=2`.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Verdict, loop turning-road-signals-1, round 1

- Target: `7deff84e27df8c08d79abb7f5ec7c4c8dba4fcdd`
- Verdict: changes required
- Verification: `uv sync --locked`, `git diff --check d2ff349..HEAD`, and
  `nice make check TEST_WORKERS=2` passed in the detached snapshot. The suite had
  1,792 passing tests. Pytest's temporary directory was placed inside the snapshot.
  The findings below use the same synthetic saved Parquet inputs and site export
  entry point, `report.site_export.changes`, on the base and target.

### TRS-01 · Medium · Blocking

`src/walkbike_routes/analysis/turning_roads.py:102` looks for a `walk-` prefix in
every component of the screen path. `walk-campus` is a valid destination ID, so
`walk-campus/bike-shortest/screen.parquet` is treated as a walking screen. The base
lists its cycling signal and the target drops it. The target still lists the same
signal under `campus/bike-shortest`. Cycling lists must be preserved. Determine
the mode from the run folder or the caller's mode.

### TRS-02 · Medium · Blocking

`src/walkbike_routes/analysis/turning_roads.py:53` and `:77` reconstruct the
crossing key from the decoded `osm_way_id`. An added path can have a missing OSM
ID, as in `src/walkbike_routes/overrides.py:382`. In a mixed-ID Parquet round trip,
the crossing's OSM ID read back as `1.0` while its saved physical ID was still
`w1-0`. The target indexes it as `w1.0` and looks it up as `w1`. The base lists
the walking signal in both cases. The target hides it with integer IDs and
lists it again when an unrelated path with a missing ID is present. The quiet
ramp should be filtered in both saved runs. Match the crossing by its saved link
ID or normalize the OSM key consistently.

### TRS-03 · Medium · Blocking

`src/walkbike_routes/analysis/turning_roads.py:58` builds junction membership from
`BUSY_HIGHWAYS`, which excludes `motorway_link`. Give a junction with an uncounted
`primary_link` a second motor road of class `motorway_link`. Its assumed band is
2, but it is omitted from the decision to hide the signal. The base lists the
signal and the target drops it, both with and without the motorway ramp. The
handoff requires the signal with the motorway ramp to stay. Include higher-band
motorway ramps in the junction check.

## Handoff, round 2

- Target: `cf7279458f681cd07d0fac6153dd9e49db3a1002`. All three findings were right.
- TRS-01, fixed: the mode is read from the run folder (`<destination>/<mode>-<preset>`) only. Test:
  a destination called `walk-campus` keeps its bike signals.
- TRS-02, fixed: crossings are matched by their saved `link_id`, which is the physical edge id;
  `osm_way_id` is no longer read. Test: a street with no OSM id, so the others read as floats.
- TRS-03, fixed: a road counts at a junction when it is busy by class, or when `traffic_band`
  puts it above the lowest band. Test: `motorway_link`, `motorway`, and a residential street
  counted at 11,000.
- Verification: `make check` at the target, exit 0. The effect on the 11 saved runs is the same as
  in round 1.

## Verdict, loop turning-road-signals-1, round 2

- Target: `cf7279458f681cd07d0fac6153dd9e49db3a1002`
- Verdict: changes required
- Verification: `uv sync --locked`, `git diff --check d2ff349..HEAD`, and
  `nice make check TEST_WORKERS=2` passed in the detached snapshot. All 1,797
  tests passed. Pytest used a temporary directory inside the snapshot. The same
  synthetic Parquet probes ran through `report.site_export.changes` on
  `d2ff349`, `7deff84`, and `cf72794`.
- TRS-01 resolved. `walk-campus/bike-shortest` retains its cycling signal, and the
  walking control still filters its quiet-ramp signal.
- TRS-02 resolved. The mapped crossing is filtered when the unrelated added path
  makes the OSM IDs read back as floats. The target also filters a two-piece
  crossing when both pieces have saved link IDs.

### TRS-03 · Medium · Blocking

The target keeps the junction signal when an uncounted `motorway_link` meets
the uncounted `primary_link`, and when a residential street with a count of
11,000 meets it. At the same ramp junction, giving the `motorway_link` a usable
count of 900 vehicles per day makes the target drop the signal. The base keeps
it with either count state. The target still hides the quiet `primary_link`-only
control.

`src/walkbike_routes/analysis/turning_roads.py:61` excludes `motorway_link` from
junction membership once its measured band falls to 0. The later
`quiet_turning_road` check therefore never sees that road's count. The handoff
requires a turning road with any usable count to preserve the signal. Include
counted turning roads in junction membership regardless of their measured
band.

## Handoff, round 3

- Target: `21d166eb5174e574c6c67ea700e7cfcf382ff09e`.
- TRS-03, fixed: every turning road, ramp and freeway is part of the junction check, whatever its
  band, so any count on one keeps the place. Tests added: `motorway_link`, `motorway` and
  `tertiary_link`, each counted at 900 a day.
- Verification: `make check` at the target, exit 0. The same three walk signals leave the saved runs.

## Verdict, loop turning-road-signals-1, round 3

- Target: `21d166eb5174e574c6c67ea700e7cfcf382ff09e`
- Verdict: accepted
- TRS-03 resolved. The same saved Parquet inputs ran through
  `report.site_export.changes` on `d2ff349`, `cf72794`, and `21d166e`.
  At a junction with an uncounted `primary_link`, the base kept the signal when
  the adjoining `motorway_link` had a count of 0 or 900 vehicles per day. Round 2
  hid it in both cases, and round 3 keeps it in both. Round 3 also keeps the signal
  when a `motorway` or `tertiary_link` with a count of 900 meets the junction.
  The uncounted `primary_link`-only control and the junction with two uncounted
  band-zero ramps still hide the signal.
- Verification: `uv sync --locked`, `git diff --check d2ff349..HEAD`, and
  `nice make check TEST_WORKERS=2` passed in the detached snapshot. All 1,800
  tests passed. Pytest used a temporary directory inside the snapshot.
