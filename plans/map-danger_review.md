# Review: map-danger (#122, the danger layer)

## Current state

- Status: ready for reviewer
- Next action: reviewer, round 1
- Review target: `186fe15` -> `bc0de8a57efb7d10528f3de643248a4f1dff52c7`
- Open findings: none yet
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-danger-1`, round 1 of at most 3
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
