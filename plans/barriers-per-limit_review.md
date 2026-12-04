# Review: barriers-per-limit

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `8af8072` -> `3d6b530`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `barriers-per-limit-1`, round 1 of at most 2
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 04:03

## Handoff, round 1

- Tier: Standard. Changed logic in a run and in the map; no guard is added,
  removed or loosened.
- Base: `8af8072` is `origin/main`. Three commits: `6ea7fb4` (the change),
  `cdadd0b` (config only), `3d6b530` (a test made stricter).
- The defect (issue #83): a map at a shorter time limit showed the full
  limit's barrier list unchanged, so a 10-minute map listed changes that
  help only homes farther away than 10 minutes.
- Intended behavior and acceptance criteria:
  1. A run that screens for barriers writes a `screen.parquet` in each
     `limit-<minutes>` folder, worked out over the homes within that
     limit with that limit as the cap. It is written even when it lists
     nothing.
  2. The full limit's `screen.parquet` is unchanged.
  3. A map view at a shorter limit lists that limit's barriers only. The
     all-destinations map adds up the destinations' lists at that limit.
     Nothing is borrowed from the full limit.
  4. A run finished before this change has no lists at shorter limits.
     Its shorter views offer no Barriers checkbox and say which limit has
     them. Each view carries `screened`: whether its list was worked out.
  5. The guide, the adapting notes and the barriers methods page (and its
     shipped copy) say each limit has its own list.
  6. The four published studies' configs set `site.crash_layers: true`
     (the user's decision; the setting was reviewed in `crash-export`).
     No crash file is named in a committed config.
- Changed areas and affected producers and consumers:
  - Producer: `study_active.py`, the loop over shorter limits.
  - Consumers: `report/map.py` (`_screen_paths`, `_combined_screen` with a
    limit, `screened` on each view), `report/map.html` (`screenOf`, the
    notes, the limit tooltip; `fullRun` removed).
  - The written report lists barriers at the full limit only, as before.
  - Docs: `docs/using-the-maps.md`, `docs/adapting.md`,
    `docs/methods/barriers.md` and `report/methods/barriers.md`; two guide
    pictures retaken from the demo town.
  - Config: `config/los_altos_schools.yaml`, `los_altos_downtown.yaml`,
    `mountain_view_schools.yaml`, `palo_alto_schools.yaml`.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `6ea7fb4` plus the methods-page text | 1,195 passed | implementer |
  | `uv run pytest tests/test_map_page.py` | `3d6b530` | 20 passed | implementer |
  | `make validation-check` | before the rebase onto `8af8072` | 58 passed | implementer |
  | `uv run pytest tests/test_map_page.py tests/test_local_routes.py` with `src/` at the base | base | 6 of the new or changed tests fail | implementer |

- Tests that fail with the base's `src/`:
  `test_a_shorter_limit_lists_its_own_barriers`,
  `test_a_run_without_a_limits_barriers_lists_none_there`,
  `test_a_barrier_that_helps_only_homes_past_the_limit_is_not_listed`,
  `test_the_all_destinations_page_adds_up_each_barrier`, and both cases of
  `test_a_run_near_the_destination_writes_what_a_whole_network_run_does`.
- Settled decisions:
  - Each limit gets its own list instead of a note on the borrowed one
    (issue #83).
  - Older runs show no barriers at shorter limits instead of the full
    limit's; they are to be rerun.
  - Crash layers are opt-in per study (decided 2026-12-03); the user asked
    for these four studies to keep theirs.
- Known limitations:
  - A run takes longer: the search is repeated for each shorter limit. A
    one-destination study with one shorter limit took 714 s against 580 s
    (23% more); the demo with two shorter limits took 4.4 s against 2.0 s.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
