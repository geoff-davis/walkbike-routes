# Review: score-at-report

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `69af890` -> `f08bc95`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `score-at-report-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-02 21:06 UTC`

## Handoff, round 1

- Tier: Critical (changes what a run folder holds; old folders are refused;
  removes fallbacks)
- Context: slice 2 of `plans/render-split_plan.md`.
- Intended behavior and acceptance criteria:
  - `run` no longer writes `exposure_streets.parquet`,
    `exposure_crossings.parquet` (per destination, per shorter limit,
    all-destinations) or `overlap.parquet`, and records `run_format: 2` and
    `exposure_overrides` (the config's own `exposure` mapping, `{}` if
    unset) in the manifest.
  - `report` and `site-export` compute those tables in memory
    (`report/scoring.py`, `score()`), once per command, from links, nodes,
    route shares, flows and car flows, with rules = current code defaults
    plus `exposure_overrides`, parsed by `config.parse_exposure`. So wording,
    points and thresholds change from `report` alone.
  - A folder without `run_format: 2` is refused with "made by an older
    version; run it again once with `walkbike-routes run`" (exit 2).
  - Rendered output is unchanged for current folders.
- Removed fallbacks for older folders: missing `tier_reason`, `tier_rank`,
  `homes_counted`; missing exposure rules; parquet without geometry
  (`_read_places`); `FALLBACK_SOURCES`; manifest without `local_layers`.
- Verification:
  - `make check` | `f08bc95` | 1117 passed | walkbike-implementer.
  - `make validation-check` | 58 passed (sub-agent run).
  - Golden (implementer): `config/demo.yaml` on `69af890` and `f08bc95`:
    `report.html`, `report.md` and all three `map.html` byte-identical; the
    new folder holds no exposure or overlap parquet. The implementing agent
    also compared a demo with `site.publish`, a demo with a second walk preset
    and `shorter_limits_min: [10]`, and a one-destination demo: report, maps,
    `site/map.html` and `site.json` byte-identical; all 47 scored tables equal
    the old parquet after a round trip.
  - Probe (implementer): `report` with `f08bc95` on the `69af890` folder is
    refused with the message. Setting `exposure_overrides:
    {fix_first: {min_points: 1}}` in the new folder's manifest and running
    `report` alone changes the priority rule text and adds a priority place.
- Tests: `tests/test_render_from_run.py` (new): with routing stubbed to
  fail, changed factor words and a changed code default show up from
  `report` and `site-export`, routes files are unchanged, a config override
  beats a changed default, a bad override is refused, and an older folder is
  refused by `report`, `site-export` and `build_maps`.
- Settled decisions (do not re-report): no cache (scoring is about 1-2 s on
  the demo; it was about 2 s per scoring on the largest private study);
  the full effective `exposure` record is still written to the manifest but
  not read.
- Known limitations: `report` time grows with study size, since it
  rescores every time; slice 3 moves the barriers screen and summary
  wording.
