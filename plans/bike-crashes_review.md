# Review: bike-crashes

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `8cb11b5` -> `5b9b0c6`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `bike-crashes-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-07 00:43`

## Handoff, round 1

- Tier: Small (wording only; no guard or logic change).
- Intended behavior and acceptance criteria (#122, part 1, which the user
  scoped to wording only):
  - The recorded crash layer is "Recorded bike crashes" in its checkbox, its
    key heading and the print summary ("recorded bike crashes"). On a phone
    it is "Bike crashes".
  - Its credit line (`text.CRASH_CREDITS["recorded"]`, shown on pages and in
    `site.json`'s `credits`) reads "Recorded bike crashes: crashes in police
    reports". This avoids repeating "bike crashes".
  - No "cyclist crash" text is left in `src/`, `docs/`, `README.md`,
    `scripts/`, `tests/` or `validation/`.
  - Guide screenshots are unaffected: the demo town draws no recorded crash
    layer, and `scripts/guide_screenshots.py` does not show it.
- Changed areas: `report/map.html`, `report/text.py`,
  `docs/using-the-maps.md`, `docs/site-export.md`, `README.md`,
  `tests/test_recorded_crashes.py`, `tests/test_map_page.py`.
- Evidence: the two updated tests, which now also check the phone label and
  the absence of "yclist crash", fail at `8cb11b5` and pass at `5b9b0c6`.
  `make check`: 1313 passed (run before the rebase onto `8cb11b5`, which
  changed only logging in other files).
- Known limitation: `site.json` consumers that match the old credit string
  need the same change; the bike-safety-ca implementers have been told.
