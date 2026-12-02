# Review: score-at-report

## Current state

- Status: complete, accepted at `f08bc95`
- Next action: none
- Review target: `69af890` -> `f08bc95`
- Open findings: SR1 (non-blocking, docs), deferred to #61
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

## Review, round 1

- Loop: `score-at-report-1`, round 1, Critical tier.
- Target: `69af890..f08bc95` (head
  `f08bc95e1655ea3d9aa3928e14d3b69ade5a6ada`).
- Verdict: **accepted at f08bc95**. No blocking findings; one non-blocking
  documentation finding below.

### SR1 — P3, non-blocking: the watch-list note names files no longer written

- Location: `src/walkbike_routes/report/tables.py:542` (`WATCH_NOTE`,
  especially line 545).
- Trigger: read the watch-list explanation in a newly rendered report.
- Invariant: instructions for finding results should name outputs that
  exist. The explanation still says the full lists are in each run's
  `exposure_streets.parquet` and `exposure_crossings.parquet`, although
  format 2 deliberately stops writing those files.
- Evidence: identical base/head demo runs print that sentence; base has
  the exposure files, head has none. The same result holds for the study
  with shorter limits and extra presets. The sentence is retained by the
  byte-identical-render acceptance criterion, so this does not block this
  slice's functional acceptance.
- Home: documentation follow-up for this slice, tracked here as SR1.
  Replace the obsolete output-file directions with an accurate explanation
  of where the current renderer exposes the lists. If deferred, attach an
  issue number. Also clarify README.md:304: the effective rules are current
  defaults plus `exposure_overrides`, rather than the old effective
  `exposure` record, which is no longer read.

### Verification and scope

- Independently cloned base and head snapshots, each with its own `.git`;
  handoff read from `cb9353b`. No implementation-tree changes.
- Base/head golden comparisons across the demo, a study with two shorter
  limits, extra walk/bike presets and explicit exposure overrides, a
  car-only study, and a single-destination study with zero scoring points:
  all 58 scored tables (3,560 rows) match the old saved tables exactly;
  23 report/map/site files match (HTML/Markdown byte-for-byte; site JSON
  structurally). New folders have no saved exposure or overlap parquet.
- Independent report-only probe: changed a point default and factor words,
  stubbed routing/build functions to fail, then ran report and site-export.
  New points and words appear, saved parquet/CSV hashes remain unchanged,
  and each command calls scoring exactly once. The existing override-wins
  and invalid-override tests also pass.
- Both commands reject an actual base-version demo folder with exit 2 and
  the required older-version message. The dedicated format-refusal test,
  including direct `build_maps`, passes.
- Locked dependency sync and `make check` passed: lint, formatting, type
  checks, 1,093 tests, 94.67% coverage. The 22 parameterized private-config
  cases were deselected and `tests/test_env_file.py` was excluded.
  `make validation-check` passed, including 58 tests.
- No repository data/output folders, environment files, local YAML or
  actual count/trip/crash records were read. All probes used made-up demo
  inputs and temporary output folders. Temporary snapshots are removed
  after this verdict. Review authorization covers the verdict and reply
  only, not commit, push, merge or publication.
