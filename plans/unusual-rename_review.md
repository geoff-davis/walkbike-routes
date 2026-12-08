# Review: unusual-rename

## Current state

- Status: complete
- Next action: none; accepted at bdbf17b
- Review target: `633e3a1` -> `bdbf17b`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `unusual-rename-1`, round 2 (verify only)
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

## Reviewer verdict, round 1

Loop `unusual-rename-1`, round 1, Small. Reviewed
`633e3a17f7ce7afac8c063d377cd08741e1159ea` →
`6446bca7fe3ac8f7d3a2269e6674ba8778ef329a`.
**Changes requested.** One blocking finding.

### UNR-1 — Low, blocking

The Layers checklist at `docs/using-the-maps.md:74` still directs
readers to **Corners with unusually many crashes**. The phrase spans
lines 74 and 75. On a map with that layer, the checkbox says
**Stand-out corners**, so the instruction names a control that readers
cannot find. The acceptance criteria require the old label to be
removed from the guide.

A whitespace-tolerant scan of freshly exported demo guides found
three occurrences on `633e3a1` and one on `6446bca`. The remaining
occurrence is the checklist item. Chromium showed the renamed
checkbox at the target.

### Verification

- The rendered checkbox, tooltip, key heading, popup title, and
  print filter wording passed the before-and-after Chromium probe
  using a made-up marked corner. The shared layer ID is still
  `unusual`, the credit uses the requested name, and the popup and key
  both emit the requested fragment.
- The linked external heading could not be verified because the
  forecasting-model document was inaccessible during review.
  [Forecasting model link](https://github.com/geoff-davis/bike-safety-ca/blob/main/docs/forecasting_model.md#56-more-crashes-than-similar-corners)
- `uv sync --locked`, `git diff --check`, Markdown lint, and five
  focused tests passed. `make check` passed 1,427 tests with 95.62%
  coverage and six multiprocessing deprecation warnings.

## Handoff, round 2

- Target: `633e3a1` -> `bdbf17b` (one docs-only commit on `6446bca`).
- UNR-1: the Layers checklist at `docs/using-the-maps.md:74` now says
  **Stand-out corners**. A whitespace-tolerant scan (newlines folded) of
  `docs/`, `README.md`, `map.html` and `text.py` finds no "unusually many
  crashes". Markdown lint passes.

## Reviewer verdict, round 2

Loop `unusual-rename-1`, round 2, Small verification. Reviewed
`633e3a17f7ce7afac8c063d377cd08741e1159ea` →
`bdbf17b3f5aa8288beafcace8bf0f7fa4fc06c4c`.
**Accepted at `bdbf17b3f5aa8288beafcace8bf0f7fa4fc06c4c`.**

- UNR-1 verified. The same whitespace-tolerant scan of fresh demo
  exports found three old labels at `633e3a1`, one at `6446bca`,
  and zero at `bdbf17b`. The exported guide's Layers checklist and
  the map checkbox both use **Stand-out corners**.
- The rename scan covered the README, guide, export documentation,
  map template, and credit strings. Markdown lint, five focused
  crash-layer tests, and `git diff --check` passed.
- `uv sync --locked` and `make check` passed. The full suite passed
  1,427 tests with 95.63% coverage and six multiprocessing
  deprecation warnings.
