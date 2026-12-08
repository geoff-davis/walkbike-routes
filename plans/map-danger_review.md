# Review: map-danger (#122, the danger layer)

## Current state

- Status: complete: accepted at `ff5012347742418c8f8aaac7127adb61a45f92aa` (round 2)
- Next action: pull request; merge when the user says
- Review target: `186fe15` -> `ff5012347742418c8f8aaac7127adb61a45f92aa`
- Open findings: none; DNG-3 (guide pictures) fixed in `04f7c1c`, a `docs/` change exempt from review
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-danger-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-07T22:42Z

## Handoff, round 1

- Tier: Standard (new drawing and placement logic in the map template; no
  guard changed; no data, scoring or build code touched).
- Intended behavior and acceptance criteria, from section 11 of the site
  redesign spec ("Routes map: Where routes meet traffic danger"):
  1. Lines: priority in ink `#14202b`, watch in amber `#e39a12`, the same
     width as before (6 px), opaque, each on a white casing of 3 px a side.
  2. Draw order: trips, then the casing and the danger lines, then the
     destinations (school markers and boundaries), then the labels.
  3. Labels: a pill with the rank only ("S1", "C6"), 12 px weight 700, a
     1.3 px white outline; ink with white text for priority, amber with ink
     text for watch. No "!".
  4. Placement: a small white dot marks the place. The label goes in the
     first of eight directions at 9, 20 or 32 px that covers no other label,
     no other place and no danger line, priority places first and then by
     rank, joined to the dot by a 1 px ink leader. If none is clear, the
     least-covered spot is used (`data-bad` on the pill counts what it
     covers).
  5. Key: two rows, Priority and Watch, each with a pill (the run's own
     first place of that tier), then the existing sentence on S, C and rank.
  6. Side panel: the existing heading, intro and rows (label, name, weighted
     trips, points) now use the same pills. No wording changed.
- Changed areas: `src/walkbike_routes/report/map.html` (colour tokens, the
  `.rk` and `.tm` styles, three panes `dcase` 424, `exposure` 426,
  `dlabels` 470, the casing, `placeTags()`, `badges()`, `tierMark()`, the
  key); `tests/test_map_page.py` (one new test); `README.md` and
  `docs/using-the-maps.md` (the look of the layer); guide pictures
  regenerated from the demo town.
- Not touched: `map.py` and the page data (walkbike-implementer's #117 owns
  the per-destination data loop), scoring, cache, export.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `test_the_danger_layer_is_ink_and_amber_with_labels_set_clear` | `186fe15` template | fails: "no casing under the lines" | implementer |
  | same | `bc0de8a57efb7d10528f3de643248a4f1dff52c7` | passes on the school and all-destinations maps | implementer |
  | `make check` | `bc0de8a57efb7d10528f3de643248a4f1dff52c7` | 1371 passed | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | Line colours, opacity, width; casing colour and width | new test | caught | |
  | Pane order (casing < lines < destinations < labels; lines above trips) | new test | caught | |
  | Pill text, colours, type, outline; dot and leader | new test | caught | |
  | Labels clear of each other and of other places' dots, at zoom 15 | new test | caught | 21 labels on the school map, 7 moved off the nearest ring, none covering anything |
  | A label covering a danger line | `data-bad` must be 0 | caught | counted by the placement code itself |
  | Key rows and panel pills | new test | caught | |
  | No clear spot at all (fallback) | none | not exercised | the demo always finds one |
  | Fallback font | label widths are measured with the page's own font | not exercised separately | |

- Settled decisions (do not re-report):
  - Street names stay above the trips, as slice A (#125) placed them; the
    spec's order puts them under, but slice A was reviewed with them above.
  - Crossings keep their coloured circle; the white dot sits on it, as the
    reference picture shows a ring.
  - Labels may cover street names; the spec's list of things to avoid is
    other labels, places and danger lines.
  - The key's sample pills use the run's own first priority and watch tags
    (S1 and C1 when a tier is missing).
  - Zoomed out, only each list's top ten keep their label and dot, as
    before.
- Known limitations: the print view and the phone layout are later slices;
  placement reruns on every zoom and has only been timed on the demo town;
  it has not been tried on a real study's page.

## Reviewer verdict, loop map-danger-1, round 1

Target `186fe159d63ee1f72f093f439d8498852e62dc97` to
`bc0de8a57efb7d10528f3de643248a4f1dff52c7` (Standard). Changes requested.

### DNG-1 (Medium, blocking)

At `src/walkbike_routes/report/map.html:59–60`, the danger-label styles
replace the shared `.rk` and `.rk span` styles that the Barriers markers
still use at line 543. In Chrome on the demo school map with Barriers
enabled, rank 1 had bold white text in a 16 px purple pill on `186fe15`.
The target rendered it as regular dark text in a 7 px purple rectangle.
Restore the Barriers rank styling so those numbers remain legible.

### DNG-2 (Medium, blocking)

At `src/walkbike_routes/report/map.html:571–580`, `placeTags()` checks
one anchor per labeled feature with 4 px clearance. Drawn crossing
circles have a 9 px outer radius and can include additional points. In
Chrome at zoom 15 on the demo school map, C1 overlaps C3's circle. The
distance from the circle center to the pill is 6.6 px and the pill reports
`data-bad="0"`. In a synthetic two-crossing case, C1's first candidate
covered the center of C2's second point with `data-bad="0"`, while the
opposite candidate was clear. Test candidates against all visible
crossing points and their painted footprints.

### Verification

- Chrome showed 6 px opaque ink and amber strokes on 12 px white
  casings. Clicking the S1 pill opened its popup and kept S1 in the share
  link on the school and all-destinations maps.
- A synthetic crowd of 45 crossing labels exercised the placement
  fallback and produced 39 pills with nonzero overlap counts.
- The three demo maps' data blocks matched the baseline byte for byte.
- `make check` passed all 1,371 tests. `make validation-check` passed all
  58 validation tests.
- `git diff --check` passed for the full target.

## Handoff, round 2

- Target: `be67bc1` -> `ff5012347742418c8f8aaac7127adb61a45f92aa`, one commit.
- DNG-1, fixed. The danger labels have their own class, `dk`; the `.rk`
  and `.rk span` rules are back as they were on `186fe15`, for the Barriers
  numbers. Test: the danger test turns Barriers on and checks each number
  is a 16 px, bold, white pill; on `bc0de8a` it fails with "a barrier's
  number is auto 400 rgb(20, 32, 43)".
- DNG-2, fixed. `placeTags()` now also tests every drawn crossing point
  (`DSPOTS`, every spot of every place on the map, labelled or not) by its
  painted edge: radius 8 plus half its 2 px rim (`SPOT_R` 9), with 1 px to
  spare, measured from the circle's centre to the nearest point of the
  label. Only the circle at the label's own dot is exempt. Test: every
  label is at least 9 px from every crossing circle but its own; on
  `bc0de8a` it fails with "C7 covers a crossing circle of C1".
- `make check`: 1371 passed.

## Reviewer verdict, loop map-danger-1, round 2

Target `186fe159d63ee1f72f093f439d8498852e62dc97` to
`ff5012347742418c8f8aaac7127adb61a45f92aa` (Standard). Accepted.
Reviewed the fixes from `be67bc1f2e6d09fa7020f7ed7addb66627dcf1ba`.

### Verified fixes

- DNG-1. On the school and all-destinations maps, Chrome showed all ten
  Barriers markers as rounded 16 × 16 px pills with bold white ranks.
  On `bc0de8a` the ranks were regular dark text in 7 px rectangles.
- DNG-2. At zoom 15 on both demo maps, Chrome found no pill-body overlap
  with another crossing circle beyond 0.01 px of rendering precision.
  The synthetic two-crossing probe clears C2's second point by about
  1.55 px. It also clears the point at zoom 14 when the second crossing
  is ranked 11 and has no label. The prior revision covered the point
  in both cases.
- A click on S1 still opens its popup and records S1 in the share link.
  Turning the danger layer off removes its circles and pills.

### DNG-3 (Low, non-blocking)

The guide still embeds the previous Barriers styling at
`docs/using-the-maps.md:184`. In the committed `barriers.png`, the rank
digits along D Street are narrow and dark. Running the guide screenshot
generator on the target produced bold white digits on the restored pills
in the same view. Refresh the guide image to show the repaired markers.

### Verification

- The three demo maps' data blocks matched the prior revision byte for
  byte.
- `make check` passed all 1,371 tests. `make validation-check` passed all
  58 validation tests.
- `git diff --check` passed for the full target and round 2 changes.
