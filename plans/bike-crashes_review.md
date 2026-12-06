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

## Reviewer verdict, loop bike-crashes-1, round 1

Target `8cb11b54d1aae3a97ab46a99d68a275a4eba11d5` to
`5b9b0c674aede3f6d5cd351f76795fe56a4f5de5`. Accepted at
`5b9b0c674aede3f6d5cd351f76795fe56a4f5de5` (Small). No findings.

- I ran the same offline Chrome probe on both snapshots with a synthetic
  recorded-crash layer and forecast. The target's private and exported maps
  showed “Recorded bike crashes” at 1,120 px and “Bike crashes” at 390 px.
  The key heading, print summary and key, and forecast popup used the new
  wording. The map's Sources and `site.json` showed the requested credit.
- Map HTML and `site.json` differed only in the wording. All 18 exported
  guide images were byte-identical.
- A case-insensitive search found no remaining “cyclist crash” in the
  requested tracked paths.
- `make check` passed all 1,314 tests, `make validation-check` passed all 58
  validation tests, and `git diff --check` passed.
