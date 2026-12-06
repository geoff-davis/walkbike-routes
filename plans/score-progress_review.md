# Review: score-progress

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `928a1e3` -> `b968e12`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `score-progress-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-07 00:14`

## Handoff, round 1

- Tier: Small (log lines only; no guard added, removed or loosened; no
  output file changes).
- Intended behavior and acceptance criteria:
  - `scoring.score` logs `scoring <destination> (n of N)` at INFO before
    each destination, and `adding up the <mode> lists of all N
    destinations[ at M minutes]` before each combined list.
  - `build_maps` logs `drawing the map of <destination> (n of N)` before
    each map.
  - The CLI already sets INFO logging, so a long rebuild's log shows how far
    it has got. The user asked for this while a 76-destination study was
    scoring with no output.
  - No change to any written file.
- Changed areas: `report/scoring.py`, `report/map.py` (a module logger),
  `tests/test_render_from_run.py`.
- Evidence: `test_a_rebuild_logs_its_progress_through_the_destinations`
  fails at `928a1e3` and passes at `b968e12`. `make check` at `b968e12`:
  1314 passed.
- Known limitations: `site_maps` (the site export's pages) logs nothing per
  page. With the render cache it reads the page data the maps just saved,
  so it is quick.
