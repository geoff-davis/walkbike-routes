# Review: mv-transit

Issue #170, follow-up to PR #171: the Mountain View Transit Center becomes
its own study.

## Current state

- Status: complete, accepted at `ec9e9c7`
- Next action: none
- Review target: `636081c` -> `ec9e9c7`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `mv-transit-1`, round 1 of at most 3 (the cap is per
  loop; a further loop, `mv-transit-2`, starts only when the user says so)
- Implementer (the reviewer replies here): `walkbike-implementer-3` (Claude),
  pane `wG:p6`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 21:32`

## Handoff, round 1

- Tier: Small. Study configs only; no code, guard or contract changes.
- Intended behavior and acceptance criteria:
  - PR #171 (reviewed in `plans/mv-downtown_review.md`) put downtown and the
    Transit Center in one study. The user meant two studies, decided on
    2026-12-09, so each can have its own time limits.
  - `config/mountain_view_downtown.yaml` keeps only the `downtown`
    destination, its points and settings unchanged (walk and bike 15, bands
    5 and 10, map on bike at 10). Its header no longer describes the Transit
    Center and points to the new file.
  - New `config/mountain_view_transit.yaml`: the `transit-center`
    destination moved verbatim (category `station`, purpose `work`,
    `min_age: 16`, the same three OpenStreetMap points), with the settings of
    `config/sf_stations.yaml`: walk 20, bike 15, bands 5, 10 and 15, a
    10-minute switch, the map opening on walk at 20, the same presets,
    residents, `site: {publish: true, city: Mountain View, crash_layers:
    true}`.
  - Both read, with and without their git-ignored local files, and are
    picked up by `tests/test_config.py::test_every_example_config_reads`.
- Changed areas: the two configs only.
- Pattern inventory: not a class-level fix.
- Verification:

  | Command | Revision | Result | Skips | Run by |
  | --- | --- | --- | --- | --- |
  | `make check` | `ec9e9c7` tree | 1601 passed, coverage 95.63% | none | implementer |
  | `config.load` on both files: destinations, purpose, ages, points, limits, bands, map start | `ec9e9c7` | downtown: 1 destination, 8 points, 15/15, (5, 10), bike at 10; transit: 1 destination, work, 16+, 3 points, walk 20 bike 15, (5, 10, 15), walk at 20 | none | implementer |

- Settled decisions (do not re-report):
  - Two studies (the user). The Transit Center's settings follow the SF
    stations; the points were verified in the mv-downtown review.
- Known limitations and out of scope:
  - No run has finished from PR #171's config: the one started was stopped
    before routing finished. Both studies are run after this merges.

## Review, round 1

- Target reviewed:
- Checks run by the reviewer:
- Evidence reused from the implementer:
- Verification gaps:
- Verdict: accepted | changes required

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

Status is one of: open, fixed, deliberately unchanged, deferred, withdrawn.
Each non-blocking finding names its recommended home. A deferred finding
names its issue number; it is not deferred until it has one.

## Reviewer verdict, round 1

- Loop: `mv-transit-1`, round 1.
- Target: `636081cf657b6363393e71862fe2011e103d982c` ->
  `ec9e9c77d7ecf3b64353b705c13df452ef4f796a`.
- Tier: Small.
- Verdict: **accepted at `ec9e9c77d7ecf3b64353b705c13df452ef4f796a`**.
- Findings: none.
- `uv sync --locked --offline`, `git diff --check`, three focused config
  tests, and `make check` (1,601 tests passed, 95.64% coverage)
  passed in the detached clone.
- The loaded downtown study matches the base after removing its transit
  destination. The transit destination block matches the base verbatim.
  The new study matches the San Francisco station settings for modes,
  presets, time limits and bands, map defaults, and resident demand. Both
  Mountain View configs retain the requested site and crash-layer settings.
- Both configs loaded with and without a synthetic local overlay. The
  earlier review verified the unchanged OpenStreetMap points. The live study
  runs, site exports, and private overlays are outside this review.
