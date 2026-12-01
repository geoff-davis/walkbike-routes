# Review: publish-los-altos

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `ca80c1e` -> `aeb567c`
- Open findings: none
- Decisions needed from the user: none (the user approved publishing both Los Altos studies)

## Loop

- Loop ID and round: `publish-los-altos-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-01 04:10`

## Handoff, round 1

- Tier: Standard (config only, but it turns on the public export the site-export review called a privacy boundary; raise it if you disagree)
- Intended behavior and acceptance criteria:
  - `config/los_altos_schools.yaml` and `config/los_altos_downtown.yaml` set `site: {publish: true, city: Los Altos}`, so `walkbike-routes site-export` accepts their runs.
  - Every destination has a `category`: `school` for the eleven schools, `downtown` for downtown. It becomes `kind` in `site.json`.
  - Nothing else changes: no area, destination, entrance or age is touched, so the routing results are unchanged.
- Changed areas: the two configs only. Consumers: `config._site`, `Destination.category`, `report/site_export.py` (all from PR #51).
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `aeb567c` | 1090 passed | implementer |
  | `config.load` on both configs | `aeb567c` | `Site(publish=True, city='Los Altos')`; categories {school} x11, {downtown} x1 | implementer |

- Settled decisions (do not re-report):
  - The user approved publishing both Los Altos studies after the source terms were checked: the VTA bikeways item's licence field asks only for credit, and the city layers carry no stated condition. Credits for the private local layers are set in the git-ignored local configs, which the reviewer may not read.
  - What the export leaves out (homes, routes, crash layers) was settled in the site-export review.
- Known limitations and out of scope: the rerun and export of the real studies happen outside the repository; their outputs are not committed.
