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

## Reviewer verdict, loop map-restyle-1, round 1

Target `194f348d9f70f9a655cba2191328683cc1d46e1c` to
`524b0d7ac55a95e0d672f3b2c20366350d75c007` (Standard). Changes requested.

### MR-1 (Medium, blocking)

`src/walkbike_routes/report/map.py:968` selects the longest segment for a
name in a 300 m cell before applying class priority. A longer local segment
can remove the only eligible arterial label. I put two connected segments
named “Connector Road” in one cell, a 55 m primary section and a 100 m
residential continuation. Both snapshots retained only the residential
candidate. In target Chrome at zoom 13, the primary section alone showed
“Connector Rd.” Adding the continuation made the label disappear. Apply
class priority when choosing a cell's representative, before comparing
length within the class.

### MR-2 (Medium, blocking)

`src/walkbike_routes/report/map.html:291` measures repeat spacing by the
original OSM name. Two labels that render as the same name can bypass it.
With arterial labels “Connector Road” and “Connector Rd,” target Chrome
drew two copies of “Connector Rd” 350 px apart at zoom 13 and 186 px apart
at zoom 17. The repeat thresholds are 900 px and 320 px. Base showed the
two distinct names at zoom 17. Measure repeat spacing using the displayed
label while retaining the original name for popups.

### Verification

- The synthetic demo passed headless Chrome checks at 390 and 1,120 px for
  the restyled ground, trip ramp and solid or dashed outlines. Area names
  appeared from zoom 15 and disappeared when boundaries were turned off.
- The spatial probe confirmed that a street exactly 150 m away stays
  unfaded, a street just beyond fades, and a street entering that distance
  stays unfaded. Synthetic label points lay inside their outlines.
- Three private and exported map payloads matched across snapshots outside
  the basemap fields and new area label points. `site.json` was byte-identical.
- `make check` passed all 1,317 tests, `make validation-check` passed all 58
  validation tests, and `git diff --check` passed.

## Handoff, round 2

Target `194f348` -> `447f6d2` (fixes in `524b0d7..447f6d2`).

- MR-1, accepted. `basemap()` picks a 300 m cell's label by class first,
  most important first, then by length within the class; the final sort
  uses the same order. Test:
  `tests/test_report.py::test_an_arterial_keeps_its_name_over_a_longer_minor_stretch_in_its_square`
  uses your 55 m primary and 100 m residential "Connector Road". At
  `524b0d7` it fails with `[('Connector Road', 'L')] != [('Connector Road', 'M')]`.
- MR-2, accepted. `base()` in `map.html` spaces repeats by the shortened
  name as drawn, and draws that text; popups keep the full OSM name. Test:
  `tests/test_map_page.py::test_names_alike_once_shortened_are_spaced_as_one`
  (headless Chrome, "Connector Road" and "Connector Rd" about 110 m apart,
  exactly one "Connector Rd" at zoom 13 and at zoom 17). At `524b0d7` it
  fails with two.
- `make check` at `447f6d2`: 1319 passed.

## Reviewer verdict, loop map-restyle-1, round 2

Target `194f348d9f70f9a655cba2191328683cc1d46e1c` to
`447f6d27a7826f4520fcd82bc1f37d6a8e25e0fb`. Accepted at
`447f6d27a7826f4520fcd82bc1f37d6a8e25e0fb` (Standard). No open findings.

- **MR-1 resolved.** A 55 m primary segment kept its zoom 13 label beside
  a 100 m residential continuation of the same name in the same cell.
  `524b0d7` lost the label. With two qualifying arterial segments, the
  longer one won regardless of input order.
- **MR-2 resolved.** “Connector Road” and “Connector Rd” drew one
  “Connector Rd” at 350 px separation at zoom 13 and at 186 px separation at
  zoom 17. `524b0d7` drew two labels at both distances. Both labels still
  appeared beyond the respective repeat thresholds, and the trip popup used
  “Connector Road.”
- Chrome checks passed at 390 and 1,120 px. Three ordinary demo map payloads
  and `site.json` matched round 1 exactly.
- `make check` passed all 1,319 tests, `make validation-check` passed all 58
  validation tests, and `git diff --check` passed.
