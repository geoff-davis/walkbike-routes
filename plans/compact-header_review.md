# Review: compact-header

## Current state

- Status: complete
- Next action: none; accepted at 65bc4a8
- Review target: `670088a` -> `65bc4a8`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `compact-header-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-06 21:34`

## Handoff, round 1

- Tier: Small (map template text and a default; no guard added, removed or loosened)
- Intended behavior and acceptance criteria:
  - The all-destinations banner no longer names each place: it reads "Route
    model: X · the routes to all N destinations, added up" ("both
    destinations" for two). The panel note says the same and keeps the names
    in a closed `<details class="places">` ("The N destinations").
  - The outline checkbox shows the outline's name when there is one, and
    "Boundaries (N)" when there are several (was every name joined).
  - The key lists outlines by name up to three (`OUTLINES_BY_NAME`); past
    that it shows one solid row "K where only homes inside count" and one
    dashed row "M drawn for reference" (each only when non-zero), then the
    names in a closed `<details class="names">`. The "Solid:/Dashed:" notes
    show only when listing by name, since the counted rows say the same.
  - More options starts closed on every screen (was open wider than a phone).
  - Guide text on More options updated; the guide screenshot script opens
    More options for shots whose close-up shows its settings; pictures
    regenerated (demo town only).
- Motivation: a real study's all-destinations map spent ~170 px of a 1053 px
  window on a list of 76 place names in the banner; the outline label for 61
  areas ran to ~1,750 characters.
- Changed areas: `src/walkbike_routes/report/map.html`,
  `tests/test_map_page.py`, `scripts/guide_screenshots.py`,
  `docs/using-the-maps.md`, `docs/images/guide/*.png`.
- Pattern inventory: `D.combined.join` appeared twice (banner, panel note):
  both replaced. Outline names were joined in one place (label) and listed in
  one (key): both handled. No other per-place lists in the header.
- Verification: `make check` | 65bc4a8 | 1292 passed | Chrome tests ran | implementer.
  New tests fail with 670088a's map.html (3 failed):
  `test_a_wide_screen_opens_with_the_settings_closed`,
  `test_the_all_destinations_banner_counts_its_places`,
  `test_many_outlines_are_counted_not_listed` (1, 3 and 61 outlines, mixed
  solid and dashed).
- Settled decisions (do not re-report): the user chose More options closed on
  all maps. "Boundaries" rather than a school word, as the core is
  destination-neutral.
- Known limitations and out of scope: outlines are not labelled on the map
  itself (they stay non-interactive); existing reports are rebuilt separately.

## Reviewer verdict, loop compact-header-1, round 1

Target `670088ae4044d63cad74a40f9de079f20463d155` to
`65bc4a8366049a4d2239869ea7a0129bb00f7dff`. Accepted at
`65bc4a8366049a4d2239869ea7a0129bb00f7dff` (Small). No findings.

- `make check` passed in the detached target snapshot with 1,292 tests.
- The same headless Chrome probe on base and target covered 390, 1,053, and
  1,300 px viewports. On target, More options started closed and opened on
  click. The 76-destination banner used a count, and both expandable name
  lists opened on demand. The two-destination banner said “both destinations.”
- The outline key kept names and notes for one and three outlines. It showed
  only the applicable count row for all-solid and all-dashed sets of four, and
  both count rows for the mixed set of 61. The checkbox read “Boundaries (61).”
- The guide script regenerated all 18 demo screenshots. The committed More
  options close-up showed its settings, and the phone view started closed.
