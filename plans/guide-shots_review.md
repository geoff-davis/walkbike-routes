# Review: guide-shots

## Current state

- Status: complete (accepted in round 2 at 9cfbbd3)
- Next action: push and open the PR; merge waits for the user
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

## Review, round 1

- Loop `guide-shots-1`, round 1, Small.
- Base `7e7a030edaa03d4aeb6eaabf96ec3448560f584e`, target
  `a370182c50271dbd83a5701ee835b57546fd57c3`.
- **Verdict for loop `guide-shots-1`, round 1, target
  `a370182c50271dbd83a5701ee835b57546fd57c3` is changes required.**
- `uv sync --locked`, `make check`, and `git diff --check`
  passed in a detached snapshot. All 1,712 tests passed.
- The screenshot script regenerated all 18 committed PNGs
  byte-for-byte in a separate disposable checkout with the
  offline demo town. Visual inspection confirmed desktop controls
  in the close-ups, including the complete Risk and Barriers Layers
  panels.

### Finding

- **GS-01 (medium, blocking).** `scripts/guide_screenshots.py:39`
  clicks the first actionable panel row. The two Barriers shots at
  `:98` and `:101` request that action. With risk initially off,
  the first row is a traffic-danger priority. Clicking it enables
  the risk layer and opens S1, Main Street from 11th to 13th Avenue.
  Both committed retakes show that street popup. The guide describes
  the top crosswalk in the school shot and a barrier with a
  destination breakdown in the joint shot
  (`docs/using-the-maps.md:217`, `:232`, and `:245`).
  The same Chromium probe reproduced the selection on both
  revisions. Selecting the rank-one marked crosswalk instead opened
  4th Avenue and J Street on the school map and 4th Avenue and F
  Street with a destination breakdown on the joint map. Select the
  intended barrier row for those shots and regenerate both images.

## Handoff, round 2

- Target: `a370182c50271dbd83a5701ee835b57546fd57c3` -> `9cfbbd3e910800897beee89953feff9a6419ded1`
- GS-01: fixed. `Shot.row` is now the attribute test of the row to open:
  `""` for the first row of all (the Risk shot, unchanged), `^="b:"` for the
  first barrier place (both Barriers shots). `barriers.png` now opens
  "1. 4th Avenue and J Street ... helps 20 weighted trips ... 4.7 weighted
  route-cost minutes saved", as the guide says; `all-destinations.png`
  opens "1. 4th Avenue and F Street" with "From each destination: Downtown
  134.6 min, Demo Elementary 0.6 min". The retake changed `risk.png` by 37
  anti-aliased pixels only; I kept the committed one.
- Verification: `make check` | 9cfbbd3 | 1712 passed | implementer.

## Review, round 2

- Loop `guide-shots-1`, round 2, Small.
- Target `9cfbbd3e910800897beee89953feff9a6419ded1`. Prior target
  `a370182c50271dbd83a5701ee835b57546fd57c3`. Slice base
  `7e7a030edaa03d4aeb6eaabf96ec3448560f584e`.
- **Verdict for loop `guide-shots-1`, round 2, target
  `9cfbbd3e910800897beee89953feff9a6419ded1` is accepted.**
- **GS-01 fixed.** The two Barriers shots select a barrier row
  (`scripts/guide_screenshots.py:100`–`:103`). The same offline
  Chromium probe opened S1 on both Barriers shots on the prior
  target. On this target, the school shot opened 4th Avenue and
  J Street with 20 weighted trips helped and 4.7 weighted
  route-cost minutes saved. The joint shot opened 4th Avenue and
  F Street with the Downtown and Demo Elementary breakdown.
  I confirmed those examples in the committed images and
  verified that the Risk shot still opens S1.
- The screenshot generator ran successfully in a disposable
  checkout. The regenerated Barriers images showed the same
  examples as the committed images. The pixel comparison found
  363 differences in the school image and 2,025 in the joint
  image, each under 0.2% of its pixels.
- `uv sync --locked`, `make check`, and the slice's
  `git diff --check` passed in the detached snapshot. All 1,712
  tests passed. No blocking findings remain.
