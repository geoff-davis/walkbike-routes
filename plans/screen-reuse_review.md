# Review: screen-reuse

## Current state

- Status: accepted at `8c94fa110cf747f800b26246f1e48d2d7d413d43`
- Next action: pull request; the merge waits for the user
- Review target: `ff0a54d751fda5543527735f69721ebc419d9fba` -> `8c94fa110cf747f800b26246f1e48d2d7d413d43`
- Open findings: none blocking; SR-01 recorded, not planned
- Decisions needed from the user: none

## Loop

- Loop ID and round: `screen-reuse-1`, round 1 of at most 3
- Implementer: a remote Claude session with no Herdr pane. It polls this file; send no prompt when done.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-24 18:09

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria: Build each treatment's street networks once and screen every time limit on them, instead of rebuilding them for each limit. Every output table must be exactly
  equal to the base's.
- Changed areas: src/walkbike_routes/analysis/screens.py, src/walkbike_routes/study_active.py, tests/test_shorter_limits.py
- Verification at the head, run by the implementer:
  - `make format` changed nothing; `make check` passed (1825 passed).
  - `test_each_treatments_networks_are_built_once_for_every_limit` fails on the base (`scripts/fails_on_base.sh`): 24 builds, 8 expected.
  - Downtown Los Altos on this branch alone (1 worker), against the base code's run of
    2026-12-24: the 57 files a run writes are the same bytes except `manifest.json`, which
    differs in the time written, the commit, `git_dirty` (the earlier run's checkout had
    edited configs) and, where added, the Numba version. This run made no site export, so
    the `site/` and `.render-cache/` files were not compared for this branch.
  - All the speed-up branches combined (not this one alone): Los Altos and Sunnyvale
    schools exports matched the base's too, apart from `manifest.json` and the
    `.render-cache` folder names and first-line hashes, which depend on it.
- Settled decisions: exact equality is the requirement; `--jobs` stays 3 by default.
- Known limitations: timings were taken on the combined branches only.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| SR-01 | Low | No | `study_active.py:356-369,395-413` | not planned | Only when a search must widen; still fewer builds than the base (64 against 96), same tables |

## Verdict, loop screen-reuse-1, round 1

- Target: `ff0a54d751fda5543527735f69721ebc419d9fba` -> `8c94fa110cf747f800b26246f1e48d2d7d413d43`
- Verdict: accepted
- Verification: `uv sync --locked`, `git diff --check ff0a54d..HEAD`, and
  `nice make check TEST_WORKERS=2` passed in the detached snapshot. All 1,825
  tests passed. Pytest used a temporary directory inside the snapshot.

I compared 356 CSV and Parquet tables from paired synthetic runs on the base
and target. Every file matched byte for byte, including the screen geometries
and empty cohorts. The five cases covered the full limit alone, five shorter
limits, a sidewalk-valuing walk preset with Furth cycling, screening disabled,
and a forced widening of the search area. On the standard demo with five
shorter limits, street and movement graph builds each fell from 48 to 8,
matching the single-limit run.

### SR-01 · Low · Non-blocking

`src/walkbike_routes/study_active.py:356–369,395–413` holds only the last
search radius and starts each cohort at the first radius again. When a search
has to widen, the smaller circle evicts the successful graph and each limit
rebuilds both movement graphs. Using the forced 150 m first circle from
`tests/test_local_routes.py:156` with `_served` and shorter limits of 1, 5 and
12 minutes, I measured 96 movement builds on the base and 64 on the target.
The target built each of two identical street subsets four times per treatment
and destination. With the full limit alone it needed 16 movement builds total.
The target built the eight treatment street graphs once in both runs.

This limits reuse on the forced retry path. Automatic sizing in the same
fixture needed eight movement builds with either set of limits, and the
widened runs preserved exact table equality. Reusing the last successful
radius as the starting point for the next cohort would avoid replaying
the failed search while retaining the exactness check.
