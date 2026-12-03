# Review: dest-key

## Current state

- Status: awaiting review, round 1
- Next action: reviewer
- Review target: `0b1ae80` -> `cbae8da`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `dest-key-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-03 03:05 UTC`

## Handoff, round 1

- Tier: Small (map template interaction and a link label; no guard changed)
- Request (user): the map's "About walkbike-routes" link reads "Source
  code"; clicking a destination in the key pops up that destination's
  tooltip.
- Acceptance criteria:
  - The panel's repository link text is "Source code"; its target is
    unchanged.
  - Every destination mark (point or area) has a tooltip with its name,
    shown on hover. Before, the marks were not interactive and had none.
  - Each destination row in the key carries `data-dest`, its index into
    `DEST`; a click opens that mark's tooltip, panning first only when the
    mark is out of view. Works on single-destination maps and on the
    all-destinations map.
  - Names are escaped (`esc`) in the tooltip and the key.
- Verification:
  - `make check` | `cbae8da` | 1132 passed | walkbike-implementer.
  - New browser test fails on the base code (`DEST is not defined`) and
    passes on the head.
  - Chrome headless, demo all-destinations map: clicking "Demo Elementary"
    in the key showed the "Demo Elementary" tooltip over its mark; the
    panel link reads "Source code".
- Tests: `tests/test_map_page.py::test_a_destination_in_the_key_opens_its_name_on_the_map`
  (every demo page, every key row); `tests/test_report.py` link text.
- Known limitations: area destinations are now interactive on their
  dashed outline (fill is off, so only the line catches the pointer); a
  click on that line no longer reaches a flow line under it.
