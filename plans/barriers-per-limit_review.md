# Review: barriers-per-limit

## Current state

- Status: complete, accepted at `3d6b530`
- Next action: none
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

## Reviewer verdict, round 1

- Loop: `barriers-per-limit-1`, round 1.
- Target: `8af807256138ecac0f5c214957a63dd9baec7671` ->
  `3d6b530f48bf4ed8a1a2e6b052eb5fbf24838053`.
- Tier: Standard, unchanged.
- Verdict: **accepted at `3d6b530f48bf4ed8a1a2e6b052eb5fbf24838053`**.
- Findings: none. No blocking defects or confirmed regressions found.
- Checks: `uv sync --locked`, `make check` (1,195 passed; coverage 95.93%),
  `make validation-check` (58 passed), and `git diff --check` passed.
  Browser checks ran outside the sandbox so Chromium could launch.
- Identical independent base/head probes built fresh made-up demo runs
  with 5- and 10-minute limits. The head wrote eight shorter-limit screen
  files in addition to the four full-limit files; all four full-limit
  tables matched the base exactly. The school walking screen was empty
  at 5 minutes and had four places at 10 minutes, while its full screen
  had 26 places. The shorter bicycle cohort also saved fewer minutes at
  5 minutes than the full cohort.
- Browser probes across every run and barrier row passed on both
  destination pages and the combined page: each view uses its own screen,
  checkbox visibility and row counts match, limit-specific notes appear,
  and each row opens its own place's active popup.
- Removing only shorter-screen entries from the generated manifest, while
  leaving the files on disk, verified old-run handling on all three maps:
  no borrowing or checkbox, and a note naming the full limit. The base
  probe continued to borrow the full screen, reproducing the old behavior.
- Inspected both updated demo pictures and the docs changes, including
  the matching shipped methods page and the four authorized config opt-ins.
  No committed config names a crash file in this change.
- Review used isolated local clones with their own `.git` and made-up demo
  data; no private layers, real crash records or existing run outputs read.
- Acceptance does not authorize commit, push, merge, tag or publication.
