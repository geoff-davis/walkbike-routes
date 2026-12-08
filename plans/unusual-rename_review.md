# Review: unusual-rename

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `633e3a1` -> `6446bca`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `unusual-rename-1`, round 1 of 1 (Small)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09T00:08Z`

## Handoff, round 1

- Tier: Small (visible wording and one link anchor; no logic, guard or
  contract change).
- Acceptance criteria (issue #152; names chosen by the user for
  bikesafetyca.org):
  1. No user-facing "Corners with unusually many crashes" remains in the
     map page, credits, guide, site-export docs or README.
  2. Layer checkbox and printed caption: "Stand-out corners". Key heading
     and credit: "More crashes than similar corners". One corner's pop-up
     title: "A stand-out corner". The checkbox tooltip is unchanged.
  3. `UNUSUAL_DOC` points at `#56-more-crashes-than-similar-corners`.
  4. Ids, file names, the data key and the export's `"unusual"` key are
     unchanged.
- Changed: `report/map.html` (lines 212, 505 comment, 518, 864, 910),
  `report/text.py`, `docs/using-the-maps.md`, `docs/site-export.md`,
  `README.md`, the tests that check the names.
- Verification: `make check` at 6446bca, 1427 passed. The browser tests in
  `tests/test_map_page.py` check the checkbox label, key heading, help entry
  and link anchor.
- Known limitations: code comments and docstrings that describe the data
  (`config_models.py`, `layers.py`, `map.py`) keep the old wording; they
  are not shown to readers.
