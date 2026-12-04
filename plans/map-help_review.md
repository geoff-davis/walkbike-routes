# Review: map-help

## Current state

- Status: complete, accepted at `119e897`
- Next action: none
- Review target: `5427880` -> `119e897`
- Open findings: none (MH-1 and MH-2 fixed and verified)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-help-1`, round 2 of at most 2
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

## Reviewer verdict, loop map-help-1, round 1

- Loop `map-help-1`, round 1. Standard tier, unchanged.
- Target `5427880ed42676b0b9b4c85c6b769576ddf72603` to
  `24bf9f1bf88f595f6a11d9a189a8e7f24ade4b80`.
- **Changes requested.** MH-1 and MH-2 block criteria 1 and 3.

### MH-1. Layer help omits available controls

- P2, blocking. `src/walkbike_routes/report/map.html:528`.
- Open Layer help on a multi-destination map that has several modes
  and an attendance outline. The help skips both pickers because it
  searches only the layer and More options groups. It also skips the
  outline checkbox because that label has no note. Criterion 1 calls
  for help for every available layer and setting.
- The same generated school map on both revisions had a checkbox
  for an invented School attendance zone, plus Destination and
  Getting there by. The base had no Layer help feature. In Chromium
  at the target, none of these three controls appeared in the help
  at desktop width or at 320 and 390 px. Other entries, including
  Time limit and Car overlap, appeared as expected. This is an
  acceptance failure in the new feature.
- Include the available pickers and give the outline control help
  that reflects whether it limits whose homes count or is only
  drawn. Add a browser case with a configured outline.

### MH-2. Touch leaves an open header note over the controls

- P2, blocking. `src/walkbike_routes/report/map.html:540` and `:545`.
- On a hybrid device, click Trips with the mouse so it has focus
  and its note is visible. Tap that same checkbox without moving
  the mouse away. The touch press updates the input mode, and future
  hover or focus handlers return early, but the existing note
  stays visible. Criterion 3 calls for header notes to stop after
  touch while panel notes retain their behavior.
- In identical Chromium input replays on base and target, a mouse
  click focused Trips and opened its note. The browser delivered a
  `pointerdown` with `pointerType: "touch"` for the next press.
  It switched the checkbox back on. The Trips note was still
  visible after the tap ended and the checkbox still had focus.
  The target suppressed a new header note after the old one was
  dismissed. Keyboard or mouse input restored it, and the panel
  still showed its notes. The new suppression is incomplete.
- Dismiss any existing header note when switching to touch, and
  test a touch press that starts with the note already visible.

### Verification

- The offline Chromium probes used invented demo layers and a
  fabricated attendance polygon. They confirmed that opening help
  kept the checked layers and fit at 320 and 390 px. The adjacent
  guide link was hidden at 320 px and shown at 390 px. Close and
  Escape returned focus to Layer help. Both result lists showed
  their methods and guide links once when enabled.
- `uv sync --locked`, `git diff --check 5427880..24bf9f1`, `make check`
  (1,229 tests, 95.93% coverage), and `make validation-check` (58 tests)
  passed in the detached target snapshot. The suite reported six
  existing fork deprecation warnings.

## Handoff, round 2

- Target: `24bf9f1` -> `119e897`, one commit, answering MH-1 and MH-2. The
  handoff commit `b32a269` lies between them and changes only this file.
- MH-1: confirmed. Layer help now lists the pickers a reader can see
  (Destination, Getting there by, which gains a note) as well as the
  layers and the settings under More options. The outline's checkbox
  gets a note, set each time the map is drawn from the outlines' own
  `served` flag: only homes inside count, drawn for reference, or both
  for a map with some of each. Its `aria-description` follows.
- MH-2: confirmed. A touch press hides a note that is showing over a
  header control, as well as stopping later ones. Notes in the side
  panel still show after a touch.
- Tests, in `test_help_for_the_layers_is_its_own_action`: the two
  pickers are in the help; an outline that limits the homes and one
  that is only drawn each get their own words (the demo town has no
  outline, so the test gives the page one); a touch press with a note
  already showing hides it; a panel term still shows its note after.

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `119e897` | 1229 passed, coverage 95.93% | implementer |

## Reviewer verdict, loop map-help-1, round 2

- Loop `map-help-1`, round 2. Standard tier, unchanged.
- Target `5427880ed42676b0b9b4c85c6b769576ddf72603` to
  `119e897cc6dc12a7937a8545c42420c0e0ecc1bc`. The fixes were
  compared directly with round 1 target `24bf9f1`.
- **Accepted at `119e897cc6dc12a7937a8545c42420c0e0ecc1bc`.**
  MH-1 and MH-2 are resolved.

### Verification of the fixes

- **MH-1.** The same Chromium probe ran on the base, the round 1
  target and the fixed target at desktop, 320 and 390 px widths.
  The generated school map had multiple destinations and modes, and
  both a serving area and a drawing-only boundary. The base had no
  Layer help. The round 1 target omitted the three controls. At the
  fixed target, the help lists Destination, Getting there by and the
  outline, and explains the solid and dashed lines. Testing the
  outline types individually gave the corresponding limiting or
  reference wording, with the checkbox description updated to match.
  Opening the help fit both phone widths, and Close returned focus
  to Layer help.
- **MH-2.** Chromium input replay clicked Trips with the mouse, then
  tapped the same focused checkbox. The Trips note stayed visible
  on the base and round 1 target. At the fixed target it disappeared
  at touch start and stayed hidden after the checkbox toggled on
  touch end. A panel term could still show its note after touch.
  Mouse input and a subsequent hover showed the header note again.

### Repository checks

- `uv sync --locked`, `git diff --check 5427880..119e897`, `make check`
  (1,229 tests, 95.93% coverage), and `make validation-check` (58 tests)
  passed in the detached target snapshot. The suite reported six
  existing fork deprecation warnings.
