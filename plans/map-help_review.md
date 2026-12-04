# Review: map-help

## Current state

- Status: ready for reviewer
- Next action: reviewer, round 1
- Review target: `5427880` -> `24bf9f1`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-help-1`, round 1 of at most 2
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 21:46

## Handoff, round 1

- Tier: Standard. New controls and new text on the map page; no figure
  is computed differently.
- Base: `5427880` is the head of `model-details` (pull request #99,
  accepted at `905e730`, not yet merged); this branch is stacked on it.
  One commit, `24bf9f1`: the map page, its tests, the guide and its
  pictures, the script that takes them, and `docs/site-export.md`.
- Intended behavior and acceptance criteria (issue #98):
  1. **Layer help**, a button after the layers, opens a block under the
     controls listing what each layer and setting the map has shows
     (those under More options marked so). Opening it changes no layer.
     Close, or Esc, closes it and returns focus to the button. It covers
     no control and does not widen the page at 320 or 390 px.
  2. **How to use this map** is a link beside Layer help and at the top
     of the opened help. On screens up to 350 px wide the one beside the
     button is left out, as it would take a row of its own there.
  3. After a touch, hovering or focusing a control in the header shows
     no note; after a mouse press or a key it shows again. Notes in the
     side panel are unaffected.
  4. Every header control with a note carries it as `aria-description`,
     kept in step when the note changes.
  5. When Where routes meet risk is on, its first list heading is
     followed by one line of help with "How are priorities chosen?"
     (`docs.risk`) and "How to read this list" (the guide at
     `#2-where-routes-meet-risk`). Barriers likewise, with "How are
     barrier improvements ranked?" (`docs.barriers`), the guide at
     `#4-barriers`, and a sentence that the score is travel time plus the
     route model's extra minutes for stress, crossings and turns. Neither
     shows when its layer is off; each shows once.
  6. Under the headline figures of one destination's map, a note says
     whose homes count (the manifest's words for the area, or that every
     home with a route counts) and, where trips are weighted, that the
     trip lines count nearer homes more.
  7. Car overlap's note and key say its car trips are those to this
     destination only.
  8. The map still starts within 40% of a 700 px high frame at 320 and
     390 px (the existing phone test).
- Evidence:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `uv run pytest tests/test_map_page.py -k "help or guide_has or fits_a_phone"` | `5427880` map page, new tests | 4 failed, 2 passed | implementer |
  | `make check` | `24bf9f1` | 1229 passed, coverage 95.93% | implementer |

  - New tests: `test_help_for_the_layers_is_its_own_action`,
    `test_each_list_has_help_and_the_figures_say_whose_homes_count`,
    `test_the_guide_has_the_sections_the_map_links_to`; the phone test
    now opens and closes the help at both widths.
  - By hand on a real study's map with a crash layer: the map starts
    256 px down at 320 px wide (as before) and 235 px at 390 px (210
    before: the guide link wraps to a row of its own there); nothing
    passes the edge.
- Settled decisions:
  - One help button for all layers, not one per layer, to keep the
    controls short on a phone.
  - Touch is told by the press itself (`pointerdown`), since a media
    query for hover is wrong for a laptop with a touch screen.
  - Labels are unchanged (#79, #88, #94).
- Known limitations:
  - On a wide screen the header takes one more row than before when
    More options is open.
  - The guide's anchors are GitHub's; a site that renders the guide must
    keep them (`docs/site-export.md` says so). The check on the host
    site is not part of this slice.
  - `aria-description` is newer than `aria-describedby`; older screen
    readers may ignore it.
