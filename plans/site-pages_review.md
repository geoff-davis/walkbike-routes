# Review: site-pages

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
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
