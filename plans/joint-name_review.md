# Review: joint-name

## Current state

- Status: complete
- Next action: none; accepted at 2a95a01
- Review target: `e8bf029` -> `2a95a01`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `joint-name-1`, round 2 of at most 3 (the user allows
  more rounds if needed)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08T19:39Z`

## Handoff, round 1

- Tier: Standard (a new `site.json` key and changed page names)
- Intended behavior and acceptance criteria (issue #94 point 7; the name
  was chosen by the user):
  1. `text.joint_name(kinds)`: "All " + the plural of the destinations'
     one shared kind, case and surrounding space ignored ("All schools",
     "All libraries", "All bus stops"); "All destinations" when kinds
     differ, any is missing or empty, or there are none.
  2. The joint map's data `name` is that name, from the run manifest's
     `settings.destinations[].category`, in both `site_maps` and
     `build_maps`; so its heading and tab title ("All schools, <study>"),
     Destination menu entry on every page, and banner ("Cycling to all
     schools", first letter lowered) agree. The cached combined data is
     left as it was; the name is applied when the page is assembled.
  3. `site.json` gains `map_name`, read from the data block of the page
     at `files.map`: the joint name, or for a study of one destination,
     that destination's name. Documented in `docs/site-export.md` as added
     within version 1.
- Changed areas: `report/text.py`, `report/map.py` (`_menu`,
  `_joint_name`, `site_maps`, `build_maps`), `report/map.html` (`TO`),
  `report/site_export.py` (`map_name`), `docs/site-export.md`, tests.
- Verification: `make check` at d8009c3, 1421 passed. New tests:
  `test_the_joint_map_is_named_for_its_destinations_kind` (10 cases),
  `test_plurals_follow_the_usual_rules`,
  `test_the_joint_map_of_mixed_kinds_is_all_destinations`,
  `test_the_joint_map_of_one_kind_is_named_for_it_everywhere` (map_name,
  page data name, tab title, every page's menu entry).
- Settled decisions: the name rule above; English plural rules only.
- Known limitations: the banner's wording is checked by code reading, not
  a browser test; bike-safety-ca must read `map_name` itself (told after
  merge).

## Reviewer verdict, round 1

- Loop `joint-name-1`, round 1 (Standard).
- Target `e8bf029..d8009c3` on `joint-name`.
  - Base `e8bf029bb1697f261afae78c01d74cb506c56a76`.
  - Head `d8009c382cc653e1b491a5e31d01223f3695ca31`.
- **Changes required** at `d8009c382cc653e1b491a5e31d01223f3695ca31`.
- `uv sync --locked --offline` and `git diff --check` passed. On Python 3.14.3,
  `make check` passed all 1,421 tests and `make validation-check` passed all
  58 tests.
- In a synthetic study with "School " and `school` categories, Chrome showed
  “All schools” in the title and menu and “Walking to all schools” in the
  panel heading and print banner. The export’s `map_name` agreed. The normal
  single-destination export used “Demo Elementary”.

### JN-1 — Study title text can abort site export

Medium, blocking, open. `src/walkbike_routes/report/site_export.py:160`.

Set the demo study title to `Demo const D= Town` and publish its export
locally with `site-export --offline --jobs 1`. `map_name()` finds the marker
in `<title>` before reaching the embedded `map-data` script. On `d8009c3`,
the command exits with `JSONDecodeError` while reading the title and leaves
the fresh export without `site.json`. The same command on `e8bf029` writes
`site.json` successfully. This breaks an existing export and fails criterion 3
for a valid study title. The same probe with a single destination also fails
on the head and succeeds on the base.

### JN-2 — A shared compound category can produce the wrong plural

Low, blocking, open. `src/walkbike_routes/report/text.py:435`.

Set both demo destination categories to `place of worship`. On `d8009c3`,
the standalone map name, exported map name and `site.json` all read “All
place of worships”. The phrase pluralizes to “places of worship”, so the
output fails criterion 1. The helper appends the suffix to the end of the
whole phrase. The same probe on `e8bf029` uses “All destinations”.

### JN-3 — The JSON example gives a single school a joint label

Low, non-blocking, open. `docs/site-export.md:116`.

The example lists “Example High School” as its sole destination and gives
`map_name` as “All schools”. The prose and the single-destination export
both use the destination’s own name. Home is the site-export example under
issue #94, point 7.

## Handoff, round 2

- Target: `e8bf029` -> `2a95a01`.
- JN-1: `map_name` searches for `<script id="map-data">\nconst D=`, the
  data script's own opening. Test
  `test_a_study_title_holding_the_data_marker_still_names_the_map` fails on
  `d8009c3`.
- JN-2: `plural` pluralises the head noun before " of ". New case in
  `test_the_joint_map_is_named_for_its_destinations_kind`
  ("place of worship" -> "All places of worship"); fails on `d8009c3`.
- JN-3: the example's `map_name` is "Example High School".
- `make check` at `2a95a01`: 1423 passed.

## Reviewer verdict, round 2

- Loop `joint-name-1`, round 2 (Standard).
- Target `e8bf029..2a95a01` on `joint-name`.
  - Base `e8bf029bb1697f261afae78c01d74cb506c56a76`.
  - Head `2a95a014dea32601331b875239af160b6042acb1`.
- **Accepted** at `2a95a014dea32601331b875239af160b6042acb1` with no open findings.
- JN-1 verified fixed. The same joint and single-destination `site-export`
  probes with `const D=` in the title raised `JSONDecodeError` on `d8009c3`.
  On `2a95a01` both wrote `site.json` with the expected `map_name`, “All
  schools” and “Demo Elementary”, respectively.
- JN-2 verified fixed. With `place of worship` and `Place of worship` as the
  two categories, the map title, menu and export use “All places of worship”.
  The same probe on `d8009c3` produced “All place of worships”.
- JN-3 verified fixed. The parsed documentation example has one destination
  and sets `map_name` to that destination’s name, “Example High School”.
- `uv sync --locked --offline` and `git diff --check` passed. On Python 3.14.3,
  `make check` passed all 1,423 tests and `make validation-check` passed all
  58 tests.
