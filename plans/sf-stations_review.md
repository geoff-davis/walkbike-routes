# Review: sf-stations

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `0dde428` -> `63f88a2`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `sf-stations-1`, round 1 of 1
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 18:10

## Handoff, round 1

- Tier: Small. One new study config; no code.
- Base: `0dde428` is `origin/main`. One commit, `63f88a2`, adding
  `config/sf_stations.yaml`.
- Intended behavior and acceptance criteria:
  1. The config loads with `config.load` and names 12 destinations: nine
     BART stations and three Caltrain stations, each a point with
     `purpose: work`, `min_age: 16` and `nearest: bart` or
     `nearest: caltrain`.
  2. It reads public data only: no `local_layers`, no file paths, and no
     crash file. Crash files are named in a private `.local.yaml`, which
     git ignores.
  3. `site` is `publish: true`, `city: San Francisco`,
     `crash_layers: true`. The user asked for this study to be exported
     for a public site with its crash layers; its sources are the public
     ones the other published studies use.
  4. Limits: walk 20 minutes, bike 15, with one shorter limit of 10.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `config.load("config/sf_stations.yaml")` | `63f88a2` | loads; 12 destinations; `Site(publish=True, city='San Francisco', crash_layers=True)` | implementer |
  | a full run of this config's destinations and limits, before `site` was added | `9f7846a` | finished, one warning (the HPMS fallback) | implementer |

- Settled decisions: station access points are the entrances mapped in
  OpenStreetMap; Caltrain stations are entered at the station point; the
  work-trip decay curves stand in for trips to a train (all said in the
  config's header).
- Known limitations: none beyond those the header states.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
