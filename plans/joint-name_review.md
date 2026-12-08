# Review: joint-name

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer-2 reviews round 1
- Review target: `e8bf029` -> `d8009c3`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `joint-name-1`, round 1 of at most 3 (the user allows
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
