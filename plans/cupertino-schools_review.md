# Review: cupertino-schools

## Current state

- Status: complete
- Next action: open the PR
- Review target: `58fc417` -> `79e3cb9`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `cupertino-schools-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-05 08:44`

## Handoff, round 1

- Tier: Small (a new study config; no code, no guard added, removed or
  loosened)
- Intended behavior and acceptance criteria:
  - `config/cupertino_schools.yaml` loads with `walkbike_routes.config.load`
    once its local file supplies the areas (`outlines:`), and names no
    private path or file.
  - It lists the public schools inside the City of Cupertino: Cupertino
    Union's six neighbourhood elementary schools (ages 4 to 10), Faria
    (alternative, K to 5, ages 5 to 10), three middle schools (11 to 13), and
    Fremont Union's three high schools (14 to 17), each with walk entrances
    and car entrances.
  - The six neighbourhood elementary schools share `nearest: elementary` and
    the three middle schools `nearest: middle`; Faria and the high schools
    are in no group. The header says how homes are assigned and what that
    leaves out.
  - Settings match the Mountain View and Sunnyvale schools studies.
- Changed areas: `config/cupertino_schools.yaml` (new). No code changes.
  The README's list of school configs is left for after #103 (Sunnyvale),
  which edits the same line.
- Verification:
  - `make check` | `79e3cb9` | 1258 passed | none | implementer
  - Config load with the local file | `79e3cb9` | 13 destinations, groups as
    above; each school's location is inside its own area | implementer
  - Full study run and site export with the local file | `79e3cb9` config
    on `58fc417` code | finished without warnings (one retry after the USGS
    elevation service returned 502); every school reaches all but at most
    12 weighted residents of its area by each mode; each map has the three
    crash layers | implementer
- Settled decisions (do not re-report):
  - The user chose to limit the neighbourhood schools to homes in both
    Cupertino Union and the City of Cupertino (Census TIGER 2025), each going
    to its nearest school, rather than adding the district's schools outside
    the city. The header names the edge effect.
  - Faria counts the whole district; the high schools use the NCES 2015-16
    areas. All areas are in the local file.
  - Entrances are drafts: OpenStreetMap first, Esri World Imagery where it
    had too little; points read from imagery end "(imagery)".
- Known limitations and out of scope: entrances and loop directions need
  checking on the ground; school names and TK sites come from search
  extracts and Wikipedia because the district's site refuses automated
  reading.

## Reviewer verdict, loop cupertino-schools-1, round 1

- Loop `cupertino-schools-1`, round 1. Small tier, unchanged.
- Target `58fc41790666178ea60e211a9f5fb039e8c9a858` to
  `79e3cb979b94a03172e34b7f14fe6f9605baaa3b`.
- **Accepted at `79e3cb979b94a03172e34b7f14fe6f9605baaa3b`.**

### Verification

- The same loader probe confirmed the base lacks the Cupertino config
  and the target adds it without local file references. The config
  contains six neighbourhood elementary schools for ages 4–10, Faria
  for ages 5–10, three middle schools for ages 11–13, and three high
  schools for ages 14–17. Every entry supplies walk and car access.
  The probe counted 52 walk points and 16 car points.
- The neighbourhood elementary and middle schools have the two
  expected `nearest` groups. Faria and all three high schools are
  outside those groups. In the temporary overlay, a common fabricated
  area for the grouped schools, a separate district area for Faria,
  and distinct high school areas loaded as 13 limiting outlines. Each
  fabricated outline covered its configured school location.
- The routing modes, models, time caps and bands, shorter limits, map
  view and demand match Mountain View. Both configs opt into site
  publication with crash layers. The header explains the assignment
  and its city-edge effects, the sources and the draft entrances.
  The implementer's handoff records the real-study run and export.
  This review used fabricated outlines to verify the configuration path.

### Repository checks

- `uv sync --locked`, `git diff --check 58fc417..79e3cb9`,
  `make check` (1,258 tests, 95.92% coverage), and
  `make validation-check` (58 tests) passed in the detached target
  snapshot. The suite reported six existing fork deprecation warnings.
