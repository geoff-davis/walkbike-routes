# Review: how-to-guide

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `12eab4a` -> `d07be2a`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `how-to-guide-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-04 00:58`

## Handoff, round 1

- Tier: Small (a docs page and its pictures, one link added to the map, the
  report and the README, and a script that retakes the pictures; no guard
  added, removed or loosened)
- Issue #72.
- Intended behavior and acceptance criteria:
  - `docs/using-the-maps.md` is a walk-through of one destination's map
    page for parents, advocates and city staff: reading the map, a shorter
    time limit, where routes meet risk, car overlap, barriers (with the
    all-destinations list), model agreement, crash layers, sharing and
    printing, and what the maps are not. What it says of each control must
    match what the map page does (`report/map.html`) and what the methods
    pages say (`docs/methods/`).
  - Its pictures are of the made-up demo town only (`docs/images/guide/`):
    for each layer, the controls with its checkbox boxed, then the map with
    the layer on. The places and figures the guide quotes are the ones in
    the pictures.
  - `scripts/guide_screenshots.py` retakes every picture from
    `config/demo.yaml` (with a second walking route model and a 10-minute
    limit, so every menu and layer shows) in headless Chrome. It writes only
    under `docs/images/guide/` and a temporary folder.
  - `text.GUIDE_DOC` is the guide's address. Every map's panel ends with
    "How to use this map" (`D.docs.guide`), and the report's top line starts
    with "How to use the route maps". The README links the guide.
  - The site export's methods pages (`docs/methods/`) are not changed.
- Changed areas: `docs/using-the-maps.md`, `docs/images/guide/*.png`,
  `scripts/guide_screenshots.py`, `report/text.py` (`GUIDE_DOC`,
  `MAP_DOCS`), `report/map.html` (one link), `report/tables.py`
  (`ABOUT`), `README.md`, `tests/test_report.py`.
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `pytest tests/test_report.py -k "guide or links"` | `d07be2a` | 7 passed |
  | same, with `src/` from `12eab4a` | base | 3 failed (`GUIDE_DOC` missing x2; no guide link on the map) |
  | `make check` | `d07be2a` | 1161 passed |
  | `uv run --locked python scripts/guide_screenshots.py` | `d07be2a` | 13 pictures written; each looked at |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | guide missing, or a link or picture in it missing | `test_the_guide_exists_and_its_links_and_pictures_do_too` | caught on base | also sections of linked pages, unused pictures, empty descriptions |
  | map without the guide link | `test_the_map_links_the_methods_pages_and_the_forecast` | caught on base | |
  | report without the guide link | `test_the_report_links_the_methods_pages` | caught on base | |
  | the script itself | run by hand | not exercised by tests | needs Chrome; pictures are checked by eye |

- Settled decisions (do not re-report): pictures come from the demo town,
  never a real city (user decision, recorded on #72); the guide uses
  relative links and is not one of the site export's methods pages (the
  site has its own guide, bike-safety-ca#72); crash layers are described
  without a picture, as the demo town has none.
- Known limitations and out of scope:
  - The figures the guide quotes from the pictures are not tested against
    the demo; the script's docstring says to recheck them after retaking.
  - The pictures were taken on this branch, before #76; nothing in them
    depends on it.
