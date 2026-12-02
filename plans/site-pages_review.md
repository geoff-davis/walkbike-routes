# Review: site-pages

## Current state

- Status: complete, accepted at `45084a5`
- Next action: none
- Review target: `4da0535` -> `45084a5`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `site-pages-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-02 23:22 UTC`

## Handoff, round 1

- Tier: Standard (new site-export output and a map layout change)
- Context: requested by the bike-safety-ca site maintainer.
- Intended behavior and acceptance criteria:
  - `site-export` writes, beside `site/map.html`, one page per destination
    that is in site.json's `destinations` and has runs: `site/<id>.html`,
    or `site/destination.<id>.html` when the id is `map` or `index`
    (any case). Pages are built like the run folder's `<id>/map.html`,
    without crash layers, with the same `map-code` and the short credit.
  - site.json: `"files": {"map": "map.html", "destinations": {"<id>":
    "<file>", ...}}`. The `map` key is unchanged; `VERSION` stays 1 (an
    addition, per docs/site-export.md).
  - Every map (run folder and site) starts `<body>` with
    `<div id="site-bar"></div>`: hidden when empty (`:empty`), the body
    is a flex column so a filled bar pushes the header and map down, a
    ResizeObserver in `map-code` calls `invalidateSize` when it changes,
    and print hides it. The phone minimum map height subtracts the bar.
  - Docs: docs/site-export.md (files, keys, site-bar contract, stale files
    from earlier exports are not removed but not listed), README.
- Verification:
  - `make check` | `45084a5` | 1130 passed | walkbike-implementer.
  - `make validation-check` | 58 passed | walkbike-implementer.
  - Browser (Chrome headless, demo with site publish), 1400x900 and
    390x844: empty bar gives map and header boxes equal to `4da0535`; an
    injected 40 px breadcrumb sits above the header, controls are not
    covered (elementFromPoint), the map fills to the viewport bottom with
    no scrollbar, Leaflet's size matches its container including when the
    bar is filled after load; print hides the bar.
- Tests: `test_site_export.py` (files and keys, each page has the slot,
  short credit and the same `map-code` as joint and run-folder maps,
  reserved-id file names), `test_report.py` (slot first in body, CSS,
  print, ResizeObserver), `test_crash_forecast.py` (no crash layers on any
  site page).
- Settled decisions (do not re-report): `index` reserved along with `map`;
  stale pages from earlier exports are left, unlisted.
- Known limitations: `run` does not call `site-export` itself (unchanged).

## Reviewer verdict, round 1

- Loop: `site-pages-1`, round 1.
- Target: `4da0535fa860142ff2ebba2f72b3a2aee1dc95b1` ->
  `45084a52caf0588633b3d2cf34632232ca6dbfdb`.
- Tier: Standard, unchanged.
- Verdict: **accepted at `45084a52caf0588633b3d2cf34632232ca6dbfdb`**.
- Findings: none. No blocking defects or confirmed regressions found.
- Reviewed committed source, documentation and tests in an isolated local
  clone with its own `.git`. No private layers or existing run outputs read.
- Checks: `uv sync --locked`, `make check` (1,130 tests passed; coverage
  95.86%) and `make validation-check` (58 tests passed). Browser checks ran
  outside the sandbox so Chromium could launch.
- Independent browser probe on base and target, using fresh made-up demo
  exports and exact viewport sizes of 1400 by 900 and 390 by 844: the empty
  slot preserves the base header and map rectangles. Filling it after load
  with 40-pixel and then 80-pixel navigation moves the header and map down
  by the expected amounts, updates the CSS height variable, and keeps
  Leaflet's size equal to its container (within pixel rounding). Document
  height stays equal to viewport height. Print media hides the filled bar.
- Export tests verify each destination page's data against its run-folder
  map, shared map-code and credits, reserved names and absence of crash
  layers; these all passed.
- Acceptance does not authorize commit, push, merge, tag or publication.
