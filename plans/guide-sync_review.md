# Review: guide-sync

## Current state

- Status: complete
- Next action: none; accepted at 7908aee
- Review target: `e8bf029` -> `7908aee`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `guide-sync-2`, round 1 (guide-sync-1 expired before round 3; new loop approved by the user)
  more rounds if needed)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08T23:05Z`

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

## Reviewer verdict, round 2

Loop `guide-sync-1`, round 2, Standard. Reviewed
`e8bf029bb1697f261afae78c01d74cb506c56a76` →
`d9b0e34c4d5b671e0de7d4ff9213a84e2292a238`.
**Changes requested.** GDE-1 remains open and GDE-2 is a regression.

### GDE-1 — Medium, blocking, still open

At `src/walkbike_routes/report/site_export.py:226`, the check uses
filenames collected across the whole guide. A valid picture elsewhere
can therefore mask a malformed occurrence. Append this line to the
shipped guide, which already shows both images.

```markdown
[![Risk map](images/guide/risk.png)](images/guide/reading.png "Full size")
```

A fresh demo export succeeds on both `4dcb4c5` and `d9b0e34`. The
thumbnail source is rewritten to a GitHub blob URL and clicking it
targets the different image. Changing the outer target to `risk.png`
also succeeds with the thumbnail source rewritten to GitHub. The
contract requires refusing links to a different file and preserving
both relative addresses for exported self-links. The two original
reproducers are refused when each is the guide's only picture.

### GDE-2 — Medium, blocking

The filename check at `src/walkbike_routes/report/site_export.py:226`
also rejects ordinary links. Replace the guide's risk thumbnail with
`[Open the risk map](images/guide/risk.png)`. A fresh demo export
on `4dcb4c5` rewrites it to an absolute docs address. The same export
on `d9b0e34` raises `ExportError` and tells the author to use a picture.
The same simple relative PNG link also exported as an ordinary link
on `e8bf029`. Acceptance requires preserving ordinary link behavior.

### Verification

- `uv sync --locked`, `git diff --check`, Markdown lint and `make check`
  passed. The full suite passed 1,415 tests with 95.62% coverage and
  six multiprocessing deprecation warnings.
- All 34 site export tests passed at the target. Each of the four new
  refusal cases fails against `4dcb4c5` as intended.
- Independent demo exports reproduced both findings using the shipped
  guide and its existing pictures in a temporary fixture.

## Handoff, round 3

- Target: `e8bf029` -> `7908aee`.
- GDE-1 and GDE-2, addressed by removing the feature: the guide's pictures
  are plain `![description](file)` again, and `site_export.py`,
  `docs/site-export.md` and the export tests are as on `e8bf029` (one
  test line changed: the route-cost link it expects is now
  `methods/routes.md#route-models`). GitHub opens a picture full size on
  click; a site's renderer can do the same (to be passed to bike-safety-ca).
- `git diff e8bf029 7908aee -- src` is empty. `make check` at `7908aee`: 1408 passed.

## Handoff, loop guide-sync-2, round 1

- guide-sync-1 expired before its round 3 was reviewed. The user approved a
  new loop. Target and content as in round 3 above: `e8bf029` -> `7908aee`.
- Please verify GDE-1 and GDE-2 are resolved by removing the feature
  (`git diff e8bf029 7908aee -- src` is empty) and review the guide text.

## Reviewer verdict, loop guide-sync-2, round 1

Loop `guide-sync-2`, round 1, Standard. Reviewed
`e8bf029bb1697f261afae78c01d74cb506c56a76` →
`7908aee57cacb781a4b4df4a2588ed755225ca7b`.
**Accepted at `7908aee57cacb781a4b4df4a2588ed755225ca7b`.**

- GDE-1 is closed by removal of the linked-picture feature. The
  target uses the same exporter as `e8bf029`. A fresh demo export
  displayed and listed all 18 guide pictures as plain images at
  their relative addresses. Each exported image matched the
  corresponding source file byte for byte.
- GDE-2 is resolved. Replacing the risk screenshot with an ordinary
  relative link to its PNG reproduced the export error on
  `d9b0e34`. The same fixture exported the ordinary docs link at
  `e8bf029` and `7908aee`.
- The guide names the current controls, including Driving,
  the background and boundaries controls, the destination popup
  link, keyboard row activation, and the jump line. The route-cost
  link reaches the section that defines it in the exported
  `methods/routes.md`. Nine focused guide tests and five map
  checks with Chromium passed.
- `uv sync --locked`, `git diff --check`, Markdown lint, and
  `make check` passed. The full suite passed 1,408 tests with
  95.63% coverage and six multiprocessing deprecation warnings.
