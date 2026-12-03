# Review: dest-key

## Current state

- Status: complete, accepted at `cbae8da`
- Next action: none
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

## Reviewer verdict, round 1

- Loop: `dest-key-1`, round 1.
- Target: `0b1ae80c875285acb4cd8ac59a49cfb65f7f37f8` ->
  `cbae8da9566bb617f44fa2d24b5431a762846993`.
- Tier: Small, unchanged.
- Verdict: **accepted at `cbae8da9566bb617f44fa2d24b5431a762846993`**.
- Findings: none. No blocking defects or confirmed regressions found.
- Reviewed committed changes in isolated local clones with their own `.git`;
  no private layers or existing run outputs were read.
- Checks: `uv sync --locked`, `make check` (1,132 passed; coverage 95.86%)
  and `git diff --check` passed. Browser checks ran outside the sandbox so
  Chromium could launch.
- Identical independent browser probes on base and target used fresh
  made-up demo maps for school, downtown and all destinations, plus point
  and area variants with a name containing literal HTML tags and an
  ampersand. All five target cases passed; the base lacks `DEST` and the
  destination key interaction. Target probes verified key-row indexing,
  clicks on the row and its swatch, correct tooltip text, hover bindings,
  no pan for an in-view mark, a pan for an out-of-view mark, escaped names
  in both key and tooltip, and the Source code link retaining `D.repo`.
- Acceptance does not authorize commit, push, merge, tag or publication.
