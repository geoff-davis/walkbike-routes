# Review: destination-menu

## Current state

- Status: complete, accepted at `41e9640`
- Next action: none
- Review target: `46ef3c4` -> `41e9640`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `destination-menu-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 03:01

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria (issue #81):
  1. Every map of a study with two or more pages has a Destination menu,
     first in its controls. It lists the all-destinations map (when the run
     has one) and then each destination in the run's order, with this page
     chosen.
  2. Picking another entry opens that page with the same run (mode, route
     model, time limit) when the page has a run of that id; otherwise the
     page opens on its usual view. The opened page fits its own bounds, not
     the view left behind.
  3. In a run folder the addresses are `../<id>/map.html`. In a site
     export they are the file names `site.json` lists under `files`.
  4. A study of one destination has no menu (`pages` is empty and the
     control is hidden).
  5. The guide opens with which map is which, what each has, and how to
     switch, illustrated from the demo town.
- Changed areas and affected producers and consumers:
  - `report/map.py`: `_menu`, `_pages`; `build_maps` and `site_maps`
    add `pages` to each page's data. `site_maps` now takes the
    destinations' file names and the joint map's (its one caller is
    `site_export.export_site`).
  - `report/map.html`: the `destwrap` control and its code. The address
    `#,,,<run id>` was already read as "this run, no view" by the existing
    parser; the page then replaces it with its own view.
  - `report/site_export.py`: names every destination's file before the
    maps are made; `files.destinations` is unchanged.
  - `report/text.py`: `ALL_DESTINATIONS`, also used for the
    all-destinations page's name.
  - `docs/site-export.md`: the maps link to each other by the names in
    `files`; a site that renames them must change `pages[].href`.
  - `docs/using-the-maps.md`, `scripts/guide_screenshots.py`,
    `docs/images/guide/`: the new opening section and its two pictures;
    the seven whole-page pictures were retaken because the controls changed.
  - `tests/test_map_page.py`: the exercise's checkbox selector
    (`#bar input`) matched nothing, so "every layer on" turned none on.
    It is now `header input`. With layers really on, two popup checks
    read a stale popup, so they read the newest one.
- Pattern inventory: both producers of map pages (`build_maps`,
  `site_maps`) add `pages`; `page()` has no other caller that writes a
  published map.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `41e9640` | 1,169 passed, coverage 95.92% | implementer |
  | `uv run pytest tests/test_map_page.py tests/test_site_export.py` | `41e9640` | 35 passed | implementer |
  | the same, with `src/` at `46ef3c4` | base | 3 failed (the three new tests), 32 passed | implementer |
  | `uv run python scripts/guide_screenshots.py` | `41e9640` | 15 pictures written | implementer |

- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | Run folder, joint map and two destinations | `test_the_destination_menu_opens_another_page_on_the_same_mode` | caught | three trips in a real browser; only the opened page can report ok |
  | Mode carried over | the same test (walk chosen on a page that opens on bike) | caught | |
  | Site export addresses | `test_the_exported_maps_link_to_each_other_by_their_file_names` | caught | every page, every file exists |
  | One destination | `test_a_study_of_one_destination_has_no_destination_menu` | caught | export and run folder |
  | Export with no all-destinations lists | not exercised | | the joint file is then the first destination's page; its menu lists the destinations only |
  | A destination named in the config with no runs | not exercised | | left out of the menu, as it has no page |
  | Back button restores the menu | not exercised | | `pageshow` resets the selection; not reachable in a headless dump |

- Settled decisions (do not re-report):
  - The user chose a menu plus a guide section over adding the missing
    layers to the all-destinations map (2026-12-03).
  - The view (centre and zoom) is not carried to the opened page.
- Known limitations and out of scope:
  - A site that renames a destination's page must rewrite the addresses;
    bike-safety-ca names pages by a slug of the id, which equals the
    export's name for every id that is already lower case with hyphens.
  - Barriers at shorter limits (#83), the guide as a site page (#80) and
    crash layers in exports (#82) are separate.

## Reviewer verdict, round 1

- Loop: `destination-menu-1`, round 1.
- Target: `46ef3c4637ad9cbe1ecb69e181e2f439aaf7b490` ->
  `41e9640f5d6605e4d8a11f76fbdc5355318fb498`.
- Tier: Standard, unchanged.
- Verdict: **accepted at `41e9640f5d6605e4d8a11f76fbdc5355318fb498`**.
- Findings: none. No blocking defects or confirmed regressions found.
- Checks: `uv sync --locked`, `make check` (1,169 passed; coverage 95.92%),
  `make validation-check` (58 passed), and `git diff --check` passed.
  Browser checks ran outside the sandbox so Chromium could launch.
- Independent fresh-demo browser probes confirmed navigation preserving a
  supported walking model and 10-minute view, falling back to the target's
  configured bicycle/10-minute start when the selected shortest model is
  absent there, and fitting the target's bounds after leaving a deliberately
  unrelated map centre and zoom. The same base probe failed because its
  exported data have no destination-menu entries.
- Additional probes verified every nonempty export menu address names an
  existing file, exactly one entry identifies the current page, arbitrary
  reserved filenames supplied to `site_maps` are retained, and a car-only
  multi-destination export without joint lists correctly has two destination
  entries and no all-destinations entry, including its joint-file alias.
- The suite passed the one-destination and run-folder navigation tests.
  Inspected the new destination pictures and all retaken whole-page guide
  pictures; the guide's introduction and layer comparison match the maps.
- Review used isolated local clones with their own `.git` and made-up demo
  data; no private layers or existing run outputs were read.
- Acceptance does not authorize commit, push, merge, tag or publication.
