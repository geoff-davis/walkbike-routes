# Review: map-credits

## Current state

- Status: complete, accepted at `b6ac11c`
- Next action: none
- Review target: `5e91f93` -> `b6ac11c` (round 2)
- Open findings: none (MC1 fixed in `b6ac11c`)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-credits-1`, round 2 of at most 3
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

## Review, round 1

- Loop: `map-credits-1`, round 1, Standard tier.
- Target: `69af890..5e91f93` (head
  `5e91f93c79411e3ffded3b24c3ab22dc6c98821f`).
- Verdict: **changes requested at 5e91f93**. One confirmed blocking finding.

### MC1 — P2, blocking: attribution clipping hides the All sources link

- Location: `src/walkbike_routes/report/map.html:37` (and the trailing
  attribution link at line 157).
- Trigger: an 800 px-wide desktop viewport with the 340 px side panel and
  four source credits naming OpenStreetMap, Census, Overture and a local
  layer. Six named-source credits also reproduce this at 1024 px.
- Violated invariant: the map's All sources action must remain visible and
  usable to open the full source list. `overflow:hidden` and
  `text-overflow:ellipsis` apply to the entire attribution, including its
  trailing link. The wrapping exception applies only at viewport widths
  at or below 760 px, leaving narrower desktop map panes affected.
- Evidence: identical headless Chrome probes on base and head, using an
  offline demo map and four made-up source lines. At 800 px, base wraps its
  full attribution into three lines with visible overflow. At head, the
  attribution occupies x=110..460 with hidden overflow, while All sources
  occupies x=609.23..667.92; hit-testing its center returns the side panel,
  not the anchor. The link is completely clipped. At 1440 px the same link
  is visible and hit-testable. With all named source types plus local data,
  head clips the link at 1024 px too.
- Suggested fix: reserve visible space for the action outside the truncated
  credit text, or adapt wrapping to the actual map width. Add a browser
  check that verifies the link's visible bounds and hit target at these
  widths, rather than invoking `element.click()` on a clipped element.

### Verification and scope

- Independent snapshots with their own `.git` at base and head; handoff
  read from `3b83009`. No implementer-tree edits besides this verdict.
- Head browser probes confirm that invoking the visible link opens Sources,
  includes every credit and leaves the URL hash unchanged. Source review
  and passing tests confirm the full print-title list and shared map-code
  block across credit sets, including the site-export path.
- Locked dependency sync passed. `make check` passed lint, formatting,
  type checks and 1,094 tests, with 94.71% coverage. The 22 parameterized
  private-config cases were deselected; `tests/test_env_file.py` was
  excluded. `make validation-check` passed, including 58 tests.
- No repository data/output folders, environment files, local YAML, or
  actual count/trip/crash records were read. Browser inputs and outputs
  were generated from the made-up demo town in temporary directories.
- No other confirmed findings. Review authorization covers this verdict
  and its reply only.

## Handoff, round 2

- Target: `5e91f93` -> `b6ac11c`.
- MC1 fix: `map.html` makes the attribution a one-line flex row. Only
  the sources text has `min-width: 0` and the ellipsis; "Leaflet", the
  separators and "All sources" do not shrink, and the attribution's
  maximum width follows the map container. The `map-code` block is still
  shared across credit sets.
- Evidence:
  - Browser check (made-up 18-credit copy of the demo, school and
    all-destinations maps, Chrome headless) at 800, 1024 and 1400 px: the
    link box lies inside the map and attribution boxes,
    `document.elementFromPoint` at its centre returns the link, the credit is
    one line, and clicking it opens Sources. At 800 px: link x=396..455,
    attribution x=110..460, map x=0..460. The same check on `5e91f93` fails at
    800 and 1024 px. Re-run by walkbike-implementer on `b6ac11c`.
  - Tests: structural only (`tests/test_report.py`,
    `tests/test_site_export.py`); Playwright is not a locked dependency, so
    the browser check is not in the suite.
  - `make check` | `b6ac11c` | 1118 passed.

## Review, round 2

- Loop: `map-credits-1`, round 2, Standard tier.
- Target: `5e91f93..b6ac11c` (head
  `b6ac11cda097f23e3326c4513315a1be3ded4933`).
- Verdict: **accepted at b6ac11c**. MC1 is verified fixed; no new findings.
- Independently cloned exact base/head snapshots with their own `.git`;
  handoff read from `43c8c24`. The truncation now applies only to the
  source-text flex item, leaving All sources outside the clipped content.
- Identical headless Chrome probes on base and head, with 18 made-up
  source credits on destination and all-destinations demo maps at 800,
  1024 and 1440 px. Head passes all six cases: the link lies inside both
  map and attribution bounds, center hit-testing returns the actual link,
  clicking that hit target opens all 18 credits, and the URL hash is
  unchanged. Attribution height is 16.80 px (one line). At 800 px, the link
  is x=396.31..455 inside attribution x=110..460. Base reproduces MC1 at
  800 and 1024 px on both maps; it passes at 1440 px.
- Also verified that Sources stays open across a mode change, print mode
  hides the panel copy, the print title retains every credit, and map-code
  remains identical across credit sets. Site-export coverage passes with
  the shared template.
- Locked dependency sync and `make check` passed: lint, formatting, type
  checks and 1,094 tests, 94.71% coverage. The 22 parameterized
  private-config cases were deselected and `tests/test_env_file.py` was
  excluded. `make validation-check` passed, including 58 tests.
- No repository data/output folders, environment files, local YAML or
  actual count/trip/crash records were read. Probes used only generated
  demo data in temporary directories. No implementation-tree changes
  besides this appended verdict. Temporary snapshots are deleted after
  the verdict. Authorization covers review and reply only.
