# Plan: separate routing from rendering

## Goal

A change to wording, risk points, tier thresholds, labels or map design is
applied with `walkbike-routes report` on an existing run folder, in minutes,
without routing again. Only a change to the network, homes, destinations,
route models or time limits needs `walkbike-routes run`.

Prompted by the "priority needs 3" reasons: removing four words meant
rerunning every study, because the reasons are written as sentences during
`run`.

## Where the line falls

**Routing (`run`)**: everything that builds a graph or routes.

- Layers: `nodes`, `links`, `homes`, `destinations`, `access_points`,
  `outlines`, `jobs`, crash layers.
- Per destination, mode and route model: `routes`, `route_shares`, `flows`,
  `entrances`, and the same for each shorter time limit.
- The barriers screen: it reroutes for each treatment, so it stays here.
- Network flows (homes to job clusters).
- `summary.csv` numbers and `manifest.json`.

**Rendering (`report`, `site-export`)**: everything computed from those
files.

- Risk scoring for streets and crossings: each place's factors and points.
- Grouping street sections into listed places.
- Tiers (priority, watch), ranks, `S`/`C` tags.
- Car overlap percentiles and tiers.
- Every label and sentence: place names ("Mountain Avenue near Base Line
  Road"), reasons, "homes counted", the screen's treatment and "best part"
  wording.
- Maps, the report and the site export, as now.

## What moves, and what `run` must save instead

| Today, written by `run` | After | Needs saved by `run` |
| --- | --- | --- |
| `exposure_streets.parquet`, `exposure_crossings.parquet`, with `risk_factors` text, `tier`, `rank`, `label` | Computed by `report` | Nothing new: links, nodes, `route_shares`, flows, car flows are saved; the signal inventory and physical edges are rebuilt from links and nodes |
| `overlap.parquet` | Computed by `report` | Nothing new: flows |
| Screen `treatment` and `best_part` as words, `label` | Words made by `report` | The treatment key and the edge ids of the best part, not their words |
| `homes_counted` sentence in `summary.csv` | Made by `report` from the config in the manifest | Nothing new |
| `drop_off` factor, from the busiest car-flow streets | Computed by `report` | Nothing new: car flows |

The scoring code itself barely changes. It is called from `report`, not
`study.analyze`, and it produces factors as data (a code and points for
each) with the wording added at the end.

Street sections are grouped today by `(name, risk_points, risk_factors)`,
so rewording a reason could change which sections merge. The key becomes
the name and the factor codes.

## Run folder version

The manifest gets `run_format: 2`. `report` and `site-export` refuse a
folder without it: "made by an older version; run it again once with
`walkbike-routes run`". The ad hoc fallbacks for older folders (missing
`tier_reason`, `tier_rank`, `homes_counted`, exposure rules) are then
removed, not kept alongside.

## Cost

`report` takes longer by the scoring time: geometry and crossing detection
over every route's edges, no routing. Before building, measure it on the
largest study (Los Altos schools, both modes, three time limits). If it
adds more than a few minutes, cache the scored factors (codes and points,
no words) in the run folder, keyed by a hash of the exposure rules, so
wording-only changes stay fast and a change to points is recomputed.

## Slices

Each is one PR with its own review.

1. **Factors as data.** Scoring returns factor codes and points; the
   sentences come from one function that takes them. The grouping key uses
   codes. Output unchanged, so existing tests still pass (Standard).
2. **Scoring and overlap move to `report`.** `run` stops writing the
   exposure and overlap tables; `report` computes them. `run_format: 2` and
   the refusal of older folders. Tests: a demo-town run, then a change to
   the wording and to a tier threshold, then `report` alone shows both
   (Critical, since it changes what a run folder holds).
3. **Screen and summary words move to `report`.** Treatment keys and edge
   ids are saved; labels, "best part" and "homes counted" are made at render
   time (Standard).
4. **Rerun every study once** on the new format: Claremont (README
   pictures), Los Altos schools and downtown, Mountain View, Palo Alto. Send
   the new site exports to the bike-safety-ca session, with the user's
   approval.

## Out of scope

- Splitting the barriers screen into its own command. It routes, so it
  stays in `run`.
- Changing what is scored or how. This only moves where it happens.

## Open questions

- None blocking. The cache in "Cost" is added only if the measurement calls
  for it.
