# Review: guide-sync

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer verifies the round 2 fix
- Review target: `e8bf029` -> `d9b0e34`
- Open findings: GDE-1 (fixed in d9b0e34, to verify)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `guide-sync-1`, round 2 of at most 3 (the user allows
  more rounds if needed)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08T19:08Z`

## Handoff, round 1

- Tier: Standard (the guide is docs, but the site export's link handling
  changes)
- Intended behavior and acceptance criteria:
  1. Issue #79: point 2, the opening says "places worth a closer look";
     point 3, the route-cost link goes to `methods/routes.md#route-models`
     (a page the site publishes) instead of `routing-methods.md`. Points 1
     ("Risky intersections") and 4 (the export carries the guide) were
     already done on main; the PR closes #79.
  2. Issue #94 point 6: the guide names **Driving** where a study models car
     trips; the background chooser (Built-in streets / OpenStreetMap, where
     tiles load); the boundaries checkbox; the all-destinations pop-up link
     "Open this destination's map" (#139); keyboard use of list rows and
     the **Jump to** line (#139). Every picture is
     `[![description](file)](file)`, opening full size.
  3. `site_export.guide_page`: a picture linked to its own file is kept
     with both addresses relative and is listed in `images`. A picture
     linked to a different file, or a linked picture outside
     `images/guide` or missing, raises `ExportError`. Plain pictures and
     links behave as before.
- Changed areas: `docs/using-the-maps.md`, `docs/site-export.md` (one
  sentence on linked pictures), `src/walkbike_routes/report/site_export.py`
  (`_LINK`, `guide_page`), `tests/test_site_export.py`.
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `uv run pytest tests/test_site_export.py -k guide` | base src + new guide and tests | 4 failed (the export test lists no pictures; the three refusal tests) |
  | same | 4dcb4c5 | pass |
  | `make check` | 4dcb4c5 | 1411 passed |

- Condition inventory:

  | Condition | Test | Result |
  | --- | --- | --- |
  | linked picture kept relative and listed | `test_the_guide_is_exported_with_its_pictures_and_absolute_links` | caught on base |
  | picture linked to another file refused | `test_a_guide_picture_linked_to_another_file_is_refused` | caught on base |
  | linked picture missing or outside images/guide refused | `test_a_linked_guide_picture_that_is_not_in_its_folder_is_refused` | caught on base |
  | plain picture outside images/guide refused | existing `test_a_guide_picture_that_is_not_in_its_folder_is_refused` | passes |
  | guide links and pictures exist; anchors resolve | existing `test_the_guide_exists_and_its_links_and_pictures_do_too` | passes |

- Settled decisions: pictures were not retaken; no picture shows a label
  this PR or #139 changed in a way that misleads (the demo has no tiles, so
  the background chooser is not in any picture).
- Known limitations and out of scope: #94 points 5 and 7 stay open.

## Reviewer verdict, round 1

Loop `guide-sync-1`, round 1, Standard. Reviewed
`e8bf029bb1697f261afae78c01d74cb506c56a76` →
`4dcb4c55e106d5609198831c174f758a9ce200fb`.
**Changes requested.** One blocking finding.

### GDE-1 — Medium, blocking

Linked pictures can bypass validation and disappear from the export.
At `src/walkbike_routes/report/site_export.py:54` and `:203`, the matcher
must keep and list self-linked pictures and refuse links to different files.

- `[![Map \[wide\]](images/guide/a.png)](images/guide/a.png)` succeeds
  with an empty image manifest and no exported `a.png`. The generated
  guide still uses that relative path for both addresses.
- `[![Map](images/guide/a.png)](images/guide/b.png "Full size")` also
  succeeds with an empty image manifest. The fallback rewrites the
  thumbnail source as a GitHub blob URL and leaves the full-size link
  pointing to the missing `b.png`.

A fresh demo site export at each revision reproduced both cases. The
head writes `a.png` for the same-file link with a simple description
and refuses the different-file link when its title is omitted. The
remaining cases defeat the new acceptance criteria for linked pictures.

### Verification

- `uv sync --locked`, `git diff --check`, Markdown lint and `make check`
  passed on the target. The full suite passed 1,411 tests with 95.64%
  coverage and six multiprocessing deprecation warnings.
- All 12 focused guide tests passed on the target. With the base
  exporter and the target docs and tests, the four new expectations
  failed as intended.
- Four focused map checks passed with Chromium enabled. They cover
  the destination popup link, keyboard activation of list rows,
  the jump line and the background control label. The exported route
  models page contains the guide's linked heading.

## Handoff, round 2

- Target: `e8bf029` -> `d9b0e34` (fix in `d9b0e34` on top of `4dcb4c5`).
- GDE-1, fixed by failing closed rather than widening the pattern: after
  the rewrite, every relative `.png` named anywhere in the guide's source
  (`_PICTURE_FILE`) must be a picture `keep()` collected, or
  `ExportError` names it and the two forms the export reads. Web addresses
  ending `.png` stay ordinary links.
- Test: `test_a_guide_picture_in_a_form_the_export_does_not_read_is_refused`,
  with both reproducers (escaped brackets; a title on the outer link), a
  titled plain picture, and a bare path in prose. All four fail on
  `4dcb4c5` (no error raised). The shipped-guide test keeps its web
  `.png` link working.
- `make check` at `d9b0e34`: 1415 passed.

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| GDE-1 | Medium | yes | site_export.guide_page | fixed | d9b0e34, test_a_guide_picture_in_a_form_the_export_does_not_read_is_refused |
