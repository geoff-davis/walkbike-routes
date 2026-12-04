# Review: sf-stations

## Current state

- Status: complete, accepted at `63f88a2`
- Next action: none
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

## Reviewer verdict, round 1

- Loop: `sf-stations-1`, round 1.
- Target: `0dde428b1f3541130496935735c426b2bb5e1e5a` ->
  `63f88a2a8b1e79f98d75b0eb149df2cf823f1624`.
- Tier: Small, unchanged.
- Verdict: **accepted at `63f88a2a8b1e79f98d75b0eb149df2cf823f1624`**.
- Findings: none. No blocking defects or confirmed regressions found.
- Checks: `uv sync --locked`, `make check` (1,196 passed; coverage 95.93%), and
  `git diff --check 0dde428..63f88a2` passed. Browser tests ran outside
  the sandbox so Chromium could launch.
- Independent config-load assertions verified 12 unique point destinations,
  nine in the BART group and three in the Caltrain group; every destination
  uses `purpose: work`, `min_age: 16`, and category station. BART destinations
  have access points and Caltrain destinations use their station points.
  All referenced presets load successfully.
- The loaded config has no local layers, override file or crash-file paths.
  Publication settings, city, walk/bike limits, shorter limit, time bands
  and initial map view match the handoff. The change adds only this config;
  no routing, source-loading or export code changed.
- Review used an isolated local clone with its own `.git`. No private local
  config, existing run outputs, downloaded datasets or real crash records
  were read. No live-data run or independent entrance-location survey was
  performed; the handoff's station-access convention remains a settled
  decision.
- Acceptance does not authorize commit, push, merge, tag or publication.
