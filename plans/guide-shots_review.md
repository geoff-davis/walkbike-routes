# Review: guide-shots

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `7e7a030edaa03d4aeb6eaabf96ec3448560f584e` -> `a370182c50271dbd83a5701ee835b57546fd57c3`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `guide-shots-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-4` (Claude), pane `wG:p7`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-13 06:51`

## Handoff, round 1

- Tier: Small (a docs tool and its pictures; no guard touched).
- Intended behavior and acceptance criteria: the user asked to fix the guide
  screenshots in the documentation after #192, #195 and #196. Every picture in
  `docs/images/guide/` is retaken from the made-up demo town with
  `scripts/guide_screenshots.py`, and shows the current page (Destination
  label, crossing jump links, US spelling). Each `*-controls.png` close-up
  shows its control in the computer layout, whole, with the control boxed.
- Changed areas: `scripts/guide_screenshots.py` (`DESK` frame, `desk=`
  on `_chrome`, the Layers close-up's CSS) and 17 PNGs (`phone.png`
  unchanged).
- Root cause of the bad close-ups: the close-up's window was only as big as
  the controls. Under 761 px the page takes the phone layout (`NARROWQ`), so
  the Layers panel gained phone-only rows and was cut off, and on the
  all-destinations page a 64 px tall window left the map no room, so
  `draw()` threw "Invalid LatLng object: (NaN, NaN)" before the close-up
  CSS ran and the title row showed instead of the controls. The close-up is
  now drawn in a 1300x900 iframe; the small window shows its top left. The
  Layers panel also gets `position:static; max-height:none` so it sits at
  the top left, whole.
- Pattern inventory: all 9 close-ups and 10 full pictures retaken; I looked
  at the close-ups for destination, risk, barriers, agreement, car overlap
  and more, and at the full pictures for risk and agreement.
- Verification: `make check` | a370182 | 1712 passed | implementer.
  `uv run --locked python scripts/guide_screenshots.py` run at a370182's
  tree produced the committed pictures.
- Settled decisions (do not re-report):
  - The earlier `risk-controls.png` and `barriers-controls.png` were
    already wrong (a phone layout at 300x236) in every committed version;
    the new ones are 300 px wide too.
  - The NaN error happens only in a page window tens of pixels tall; it is
    not a reader-facing bug and is out of scope.
- Known limitations: the pictures are only as reproducible as Chrome's font
  rendering on this machine.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
