# Review: map-credits

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `69af890` -> `5e91f93`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-credits-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-02 21:00 UTC`

## Handoff, round 1

- Tier: Standard (map template and credit rendering)
- Intended behavior and acceptance criteria:
  - The map's attribution is one line: Leaflet, then "© OpenStreetMap
    contributors" only when a manifest credit names OpenStreetMap, then
    U.S. Census Bureau, Overture Maps, FHWA, USGS when named, and "local
    data" for any other credit; the made-up demo shows "made-up demo
    town". `report/map.py` `credit_line()`.
  - "All sources" opens a `<details id="sources">` panel section holding
    every manifest credit, without changing the URL hash.
  - Print views keep the full "Data: ..." list in the print title.
  - The `map-code` block stays identical across maps with different
    credits; per-map values are in the data block (`CREDIT_LINE`).
  - Applies to destination, all-destinations and site-export maps.
- Verification: `make check` | `5e91f93` | 1118 passed |
  walkbike-implementer. Headless screenshots (made-up 18-credit copy of the
  demo): credit went from 7 lines to 1; "All sources" opens the list;
  print emulation shows the full list.
- Tests: `tests/test_report.py` (short line, panel holds every credit,
  identical map-code across credit sets, demo has no OSM credit),
  `tests/test_site_export.py` (same for the site map).
- Settled decisions (do not re-report): local sources appear as "local
  data" on the map and by name in the panel; OSM listed only when used.
- Known limitations: a licence that requires a local agency's name on the
  map face itself is not met by "local data".
