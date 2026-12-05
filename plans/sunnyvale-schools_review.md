# Review: sunnyvale-schools

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `58fc417` -> `0a4a3ad`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `sunnyvale-schools-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-05 06:52`

## Handoff, round 1

- Tier: Small (a new study config and one README line; no code, no guard
  added, removed or loosened)
- Intended behavior and acceptance criteria:
  - `config/sunnyvale_schools.yaml` loads with `walkbike_routes.config.load`
    once its local file supplies the attendance areas (`outlines:`), and
    names no private path or file.
  - It lists the Sunnyvale School District's eight elementary schools (ages
    4 to 10) and two middle schools (11 to 13), and Fremont High (14 to 17),
    each with walk entrances and a car entrance, and says in its header
    where every source came from and what is still a draft.
  - Settings match the Mountain View schools study (modes, presets, limits,
    map view, site export with crash layers).
  - README lists it with the other school configs.
- Changed areas: `config/sunnyvale_schools.yaml` (new), `README.md` (one
  list line). No producer or consumer code changes.
- Verification:
  - `make check` | `0a4a3ad` | 1258 passed, coverage 95.92% | none | implementer
  - Config load with the local file | `0a4a3ad` | 11 destinations, each with
    an outline; each school's location is inside its own attendance area |
    implementer
  - Full study run and site export with the local file | `0a4a3ad` config
    on `58fc417` code | finished without warnings; every school reaches all
    but at most one weighted resident of its area by each mode; each map has
    the three crash layers | implementer
- Settled decisions (do not re-report):
  - Attendance areas are the NCES 2015-16 survey polygons, held in the
    local file and not distributed; the header says they may be older than
    the district's 2021 map.
  - Entrances are drafts: OpenStreetMap first, Esri World Imagery where it
    had too little; points read from imagery end "(imagery)".
  - Schools of other districts inside Sunnyvale are left out and named.
- Known limitations and out of scope: entrances and loop directions need
  checking on the ground; the school list and TK grades come from search
  extracts and Wikipedia because the district's site refuses automated
  reading.
