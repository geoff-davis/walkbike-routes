# Review: map-restyle

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `194f348` -> `524b0d7`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-restyle-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-07 01:42`

## Handoff, round 1

- Tier: Standard (new page-data logic in `map.py`; template styling).
- Scope: #122 part 2, slice A only (streets, trips, boundaries, fading,
  street names). Layout (toolbar, Layers panel, Draft badge, key position,
  side panel) is slice B. The danger layer, phone layout and print view are
  unchanged by request.
- Acceptance criteria:
  - Basemap: ground `#fbfbf9`, local and service streets `#dde1e3`, tertiary
    `#c3cacf`, arterials `#a7b0b6` (widths unchanged), paths grey `#c9ced1`
    dashed. No yellow in the drawn basemap. The OSM tile option is unchanged.
  - Trips: green ramp `#8fc7a1` to `#125230` on the square-root share that
    already sets width. The key reads "Few" to "Many".
  - Boundaries: `#7f8a91`, 2.5px, dashed for reference. Area names sit at an
    interior point (`at`, computed in `map.py`) from zoom 15, under markers,
    and toggle with the layer. With more than three outlines, the key counts
    them ("Boundary: only homes inside count (N)", "… drawn for reference
    (N)").
  - Fading: `basemap()` takes `trips`. A street with no part within 150 m
    (`REACH_M`) of a street carrying trips in any run on the page is faded,
    stored as the lower-case class letter, and drawn at 0.35 opacity with
    its name faded too. Key entry "Faded: beyond any modelled trip" appears
    only when something is faded. A page with no trips fades nothing.
  - Street names: OSM `name`, 11.5px, weight 600, `#3c4852`, stacked
    text-shadow halo, in their own pane at z-index 420 (above streets and
    trips, below every marker pane).
    - Whole-word Rd, Ave, Expwy on the map only; popups keep full names.
    - Zoom bands: arterials 13, tertiary 14, residential 16, service 17.
    - Labels are ordered by class, then length. Spacing is 260px between
      names and 900px between repeats at zoom ≤ 14, and 30 / 320px closer
      in.
- Evidence:
  - Tests in `tests/test_report.py`: the 150 m rule, label order, the faded
    flag, and the interior point inside a shape with a hole.
  - Tests in `tests/test_map_page.py` (headless Chrome): colours, no yellow,
    key order, abbreviations, pane order, city-zoom thinning, faded opacity
    and key entry, outline style, the area name hidden at city zoom and
    removed with the layer.
  - `make check`: 1317 passed. Nine guide images regenerated (demo town).
- Settled decisions: colours, sizes and key wording come from the site
  redesign spec and its route map mock, which the user supplied. They are
  not committed.
- Known limitations:
  - Trips are now green, and so is the travel-time shading; light trips are
    hard to see over dark squares. Left for slice B or a palette decision.
  - The key stays bottom right for now (slice B moves it).
  - The tertiary step colour `#c3cacf` is an interpolation; the spec names
    only local and arterial colours.
