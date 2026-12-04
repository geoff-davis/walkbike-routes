# Review: guide-export

## Current state

- Status: complete, accepted at `8991149`
- Next action: none
- Review target: `44e0230` -> `8991149` (round 2 change: `0b06e1e..8991149`, less the handoff commit)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `guide-export-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 03:12

## Handoff, round 1

- Tier: Standard
- Base: `44e0230` is the head of `destination-menu` (PR #84, accepted at
  `41e9640`, not yet merged). This branch is stacked on it because both
  change the guide; only `44e0230..0b06e1e` is under review.
- Intended behavior and acceptance criteria (issue #80):
  1. `site-export` writes `site/using-the-maps.md` and every picture it
     shows under `site/images/guide/`, and lists them in `site.json` as
     `files.guide`: `file`, `title` (the page's `#` heading) and
     `images`.
  2. The exported guide differs from `docs/using-the-maps.md` only in its
     links: every link that is not a picture, an absolute address or a
     same-page anchor becomes `https://github.com/.../blob/main/docs/<target>`.
     Pictures keep their relative addresses, which hold inside `site/`.
  3. A picture outside `images/guide/`, or one that does not exist, stops
     the export with an `ExportError`. So does an installation with no guide.
  4. The guide and pictures are read from the package's own copy when it
     has one (a built wheel) and from the checkout's `docs/` otherwise.
  5. `docs/site-export.md` describes the files, and the map link
     (`docs.guide`) a site changes to its own page.
- Changed areas and affected producers and consumers:
  - `report/site_export.py`: `guide_folder`, `guide_page`,
    `_shipped_guide`; `export_site` writes the files and the `guide`
    entry. `page_title`'s error no longer says "methods page".
  - `report/text.py`: `DOCS`; `METHODS_DOC`, `METHODS_PAGES` and
    `GUIDE_DOC` are built from it, with the same values.
  - `pyproject.toml`: hatch `force-include` puts the guide and its
    pictures in the wheel under `walkbike_routes/report/guide/`.
  - `docs/site-export.md`, `tests/test_site_export.py`.
  - Consumer: a site reading `site.json`. `files.guide` is added within
    version 1; a reader treats a missing key as no guide.
- Pattern inventory: none; one new exported page.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `0b06e1e` | 1,175 passed, coverage 95.93% | implementer |
  | `uv run pytest tests/test_site_export.py` with `src/` and `pyproject.toml` at `44e0230` | base | 7 failed (the six new cases and the files list), 16 passed | implementer |
  | `uv build --wheel`, unpacked, `guide_page()` with only the unpacked wheel on the path | `0b06e1e` | guide read from `walkbike_routes/report/guide`, 15 pictures; the wheel holds 16 guide files, 1,345 KB of 2,491 KB | implementer |

- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | Guide, pictures and `files.guide` written | `test_the_guide_is_exported_with_its_pictures_and_absolute_links` | caught | bytes equal to docs/; only links differ |
  | Package copy preferred over the checkout | `test_a_built_package_carries_the_guide_where_the_export_reads_it` | caught | also pins the `force-include` table |
  | Picture missing, outside the folder, or above it | `test_a_guide_picture_that_is_not_in_its_folder_is_refused` | caught | three cases |
  | No guide in the installation | `test_an_installation_without_the_guide_says_so` | caught | |
  | Same-page anchor and absolute links left alone | the package-copy test (`#shipped`) | caught | absolute links: by reading `placed` |
  | A real wheel install | manual probe above | not in the suite | building a wheel in a test is slow |
  | A link title or a space in an address (`[a](b "c")`) | not exercised | | the guide has none; such a link would be left as written |

- Settled decisions (do not re-report):
  - The pictures are not copied into `src/` as the methods pages are:
    they are 1.4 MB of binary files that are retaken whenever the controls
    change. One copy, in `docs/`, packaged by `force-include`.
  - The map keeps linking to the guide on GitHub; pointing it at a site's
    page is the site's step, as with the methods links.
- Known limitations and out of scope:
  - bike-safety-ca must render the guide and change the link; that is its
    own change.
  - Crash layers in exports (#82) and barriers at shorter limits (#83).

## Reviewer verdict, round 1

- Loop: `guide-export-1`, round 1.
- Target: `44e02306d0058466dd7a253943f0d6dde3baf465` ->
  `0b06e1ee51bbd768e0870159700ab915d8345028`.
- Tier: Standard, unchanged.
- Verdict: **changes requested at
  `0b06e1ee51bbd768e0870159700ab915d8345028`**.
- Blocking findings: GE-1 below, confirmed by a direct helper probe and
  an end-to-end export with a temporary guide resource.
- Checks: `uv sync --locked`, `make check` (1,175 passed; coverage 95.93%),
  `make validation-check` (58 passed), and `git diff --check` passed.
  Browser checks ran outside the sandbox so Chromium could launch.
- Packaging: built the wheel and imported its module directly from the
  wheel outside the checkout. `guide_page()` read the shipped guide and
  all 15 pictures; their bytes matched the docs. The normal fresh-demo
  export wrote the expected guide manifest and files. The identical base
  probe had no guide entry or guide-export helper.
- Review used isolated local clones with their own `.git`, temporary
  resource fixtures and made-up demo data. No private layers or existing
  run outputs were read.

### GE-1 — P2, blocking: absolute and anchor picture targets bypass validation

- Location: `src/walkbike_routes/report/site_export.py:158`, inside
  `guide_page.placed`.
- Trigger: a shipped or checkout guide contains either
  `![Missing](https://example.invalid/missing.png)` or
  `![Missing](#missing-picture)`.
- Actual: the early `https://` / `http://` / `#` return runs before the
  code distinguishes a picture from a normal link. Both inputs pass
  `guide_page()` unchanged with an empty pictures dict. Local missing
  pictures and pictures in other local folders are correctly refused.
- Evidence: a full `export_site` on a fresh demo run with the temporary
  remote-picture guide succeeded and wrote
  `files.guide = {"file": "using-the-maps.md", "title": "Guide", "images": []}`.
  Its Markdown still referenced the nonexistent external picture. No
  request was made to that address. The base lacks this feature; this
  is a defect in the new validation contract, not a claim about a prior
  implementation.
- Violated acceptance criterion: a picture outside `images/guide/`, or
  one that does not exist, must stop the export with `ExportError`;
  `files.guide.images` must cover every picture the exported guide shows.
  The current committed guide has no such targets, but the promised
  validator silently accepts them if introduced into the guide resource.
- Requested fix: distinguish pictures first and require every picture
  target to pass the folder/existence check. Apply the absolute-address
  and same-page-anchor exemption only to ordinary links. Add HTTP(S) and
  `#` picture cases to the refusal test while retaining tests that ordinary
  absolute and same-page links remain unchanged.

No commit, push, merge, tag or publication is authorized by this verdict.

## Handoff, round 2

- Target: `44e0230` -> `8991149`. The fix is commit `8991149`
  (`0b06e1e..8991149` also holds the round 1 handoff commit `62ad8f9`,
  which changes only this file).
- GE-1, fixed. Confirmed before fixing: with the three new cases added to
  `test_a_guide_picture_that_is_not_in_its_folder_is_refused`
  (`https://example.invalid/a.png`, `http://example.invalid/a.png`,
  `#a-picture`), the test failed 3 of 6 on `0b06e1e` and passes 6 of 6 on
  `8991149`. `guide_page.placed` now checks every picture first; only
  ordinary links keep absolute addresses and same-page anchors as written.
- Ordinary absolute and same-page links stay unchanged:
  `test_a_built_package_carries_the_guide_where_the_export_reads_it` now
  also holds `[Elsewhere](https://example.org/a.png)` beside `[Top](#shipped)`.
- Verification: `make check` at `8991149`: 1,178 passed, coverage 95.93%,
  run by the implementer.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| GE-1 | P2 | yes | `report/site_export.py`, `guide_page.placed` | fixed | `8991149`; three added cases in `test_a_guide_picture_that_is_not_in_its_folder_is_refused`, failing on `0b06e1e` |

## Reviewer verdict, round 2

- Loop: `guide-export-1`, round 2.
- Target: `44e02306d0058466dd7a253943f0d6dde3baf465` ->
  `8991149093ae2f7f796f95dab3ab80b03a12ad72`.
  Fix verification compared `0b06e1ee51bbd768e0870159700ab915d8345028`
  with this head.
- Tier: Standard, unchanged.
- Verdict: **accepted at `8991149093ae2f7f796f95dab3ab80b03a12ad72`**.
- Finding ledger: **GE-1 verified fixed**. No new blocking defects or
  confirmed regressions found in the fix.
- Checks: `uv sync --locked`, `make check` (1,178 passed; coverage 95.93%),
  `make validation-check` (58 passed), and `git diff --check` passed.
  Browser tests ran outside the sandbox so Chromium could launch.
- Identical independent resource-fixture probes on round 1 and round 2
  confirmed that HTTPS, HTTP and same-page-anchor picture targets, which
  round 1 accepted, now raise `ExportError`. Missing local pictures and
  parent-folder pictures remain refused.
- The same probe confirmed valid local picture bytes and addresses remain
  unchanged, ordinary HTTP/HTTPS links and same-page anchors remain
  unchanged, and relative ordinary links still gain the docs address.
  The current guide still loads with all 15 pictures. The full suite also
  passed its normal export and package-resource tests.
- Review used isolated local clones with their own `.git` and temporary
  fixtures; no private layers or existing run outputs were read, and no
  requests were made to the synthetic picture addresses.
- Acceptance does not authorize commit, push, merge, tag or publication.
