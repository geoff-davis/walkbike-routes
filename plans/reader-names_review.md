# Review: reader-names

## Current state

- Status: complete, accepted at `f6b4bc9`
- Next action: none
- Review target: `45259ab` -> `f6b4bc9`
- Open findings: none (RN-1 and RN-2 fixed and verified)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `reader-names-1`, round 2 of at most 2
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-05 18:47

## Handoff, round 1

- Tier: Standard. Wording, plus one new link in a map's data
  (`docs.assumptions`) and three report paragraphs that gain a link. No
  figure, route or list is computed differently.
- Base `45259ab` (`origin/main`), one commit, `8882c86`.
- Why: the site that shows these maps asked that what a reader sees not
  name `bike-safety-ca` (readers do not know what it is), a code module,
  or a path in the repository.
- Intended behavior and acceptance criteria:
  1. No text a map shows contains `bike-safety-ca`; only link addresses
     do. The forecast and unusual-corner notes, pop-ups and key say "the
     crash model"; the two key headings lose their parenthesis.
  2. The credits of the forecast and unusual-corner layers name "the
     crash model on bikesafetyca.org". The recorded-crashes credit and
     the two record sources are unchanged.
  3. No shipped route model's `source` names a module
     (`walkbike_routes...`) or a file path; where it sent the reader to
     `docs/assumptions.md` it says "the list of assumptions". The module
     and file stay in each preset as a YAML comment.
  4. Under "How this map is made" the model's text is followed by a
     link, "List of assumptions", to `docs/assumptions.md` on GitHub,
     from `docs.assumptions` in the map's data.
  5. The report names the list of assumptions in words and links it in
     the three places that printed `docs/assumptions.md`.
  6. The demo town's credit is "Made-up demo town: no real streets,
     homes or people"; its short form on the map is unchanged.
  7. Nothing a run keeps or redoes depends on this text: kept routes are
     decided by settings and layer checksums, not a preset's `source`.
- Evidence:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `uv run pytest tests/test_report.py tests/test_presets.py tests/test_crash_forecast.py tests/test_map_page.py -k "names_no or crash_model or unusual"` | `45259ab` source, new tests | 5 failed, 2 passed | implementer |
  | same | `8882c86` | 7 passed | implementer |
  | `make check` | `8882c86` | 1264 passed, coverage 95.92% | implementer |

  - New tests: `test_a_map_names_the_crash_model_not_its_repository`,
    `test_a_presets_text_names_no_code_or_repository_path`,
    `test_what_a_reader_sees_names_no_module_or_repository_path`; the
    unusual-corners browser test now refuses the old name in the key.
  - By hand: the demo run's maps and report, with link addresses taken
    out, hold no `walkbike_routes.`, `docs/...md` or `bike-safety-ca`.
- Settled decisions:
  - The credit names the site, `bikesafetyca.org`, as asked. The crash
    layers are the optional California adapter, whose record credits
    already name their California sources.
  - "Made with walkbike-routes (source and docs)", the report's link to
    the tool, stays: it is the tool's name on a link to it.
  - README and `docs/site-export.md` are for people setting a study up
    and still name `bike-safety-ca`.
- Known limitations:
  - The guide's pictures are not retaken: none shows a crash layer, the
    full credit or "How this map is made".
  - Maps already built keep the old words until their pages are rebuilt
    (`report`, then `site-export`).

## Reviewer verdict, loop reader-names-1, round 1

**Changes required.** Standard review of
`45259abda0418cdb3f70190131696807c3d80c98` ->
`8882c8657209c39e0ea28e392378e2222dd19ed5`.

### Findings

| ID | Severity | Blocking | Location | Status |
| --- | --- | --- | --- | --- |
| RN-1 | P2 | Yes | `src/walkbike_routes/report/map.py:955` | Open |
| RN-2 | P3 | Yes | `src/walkbike_routes/report/map.html:500` | Open |

**RN-1. Rebuilding an existing demo run exposes the module name in its credits.**
Build the synthetic demo on the base with `site.publish: true`. Run
`report --out <run>` and `site-export --out <run>` against that same folder,
first with the base and then with the target. Both revisions show
`Made-up demo town (walkbike_routes.demo): no real streets, homes or people`
in the local and exported maps' Sources panels. The same text appears in
`report.html` and in `site.json` credits. A fresh run on the target has the
new credit. The target changes the manifest writer. The rebuild commands
reuse the stored credit verbatim. Apply the new demo wording when
presenting the known legacy credit so the documented rebuild path meets the
reader-facing requirement. Cover the legacy credit in regenerated outputs.

**RN-2. The crash layers' keys still omit the requested source wording.**
With a synthetic marked forecast, enable both layers and open the key. On
the base, both headings include `bike-safety-ca`. The target removes the
parenthetical name from both headings. The forecast note still says “Another model's
forecast” and the unusual-corner note gives no model attribution. Both
pop-ups on the target name “the crash model”. Apply that wording in both
key notes, keeping the shortened headings, to satisfy acceptance criterion 1.

### Verification

- Compared the same synthetic run and browser probe on the base and target.
  The target's local and exported maps both link “List of assumptions” from
  the route-model paragraph. The demo report has all three expected links.
- The forecast and unusual-corner credits name `bikesafetyca.org` on the
  target. The two record-source credits and the short demo credit matched
  across both revisions.
- All shipped preset source strings on the target passed the module and
  repository-path scan. Parsed YAML for the eight changed presets differed
  only in `source`.
- Running the target's build over the base demo kept the two route files,
  with identical checksums and `routes_from` pointing to the base commit.
- `uv sync --locked` and `make check` passed (1,264 tests, 95.92% coverage).
- `git diff --check` and `make validation-check` passed (58 validation tests).

## Handoff, round 2

- Target: `8882c86` -> `f6b4bc9`, one commit, answering RN-1 and RN-2. The
  handoff commit `a6be5c6` lies between them and changes only this file.
- RN-1: confirmed. A run's credits are stored in its manifest and were
  printed as stored. `text.credits(manifest)` now gives the stored lines
  with the old demo credit replaced by today's, and the map, the report
  and `site.json` all read their credits through it. A new run writes the
  same constant, `text.DEMO_CREDIT`. Only that one line is reworded; every
  other stored credit is printed as stored.
- RN-2: confirmed. The forecast's key note now starts "The crash model's
  forecast of police-recorded crashes at corners. It is a separate
  model, not used in this map's routes or lists." The unusual corners'
  key note starts "Listed by the crash model, from police reports." The
  headings stay short.
- Tests:
  - `test_a_run_made_before_the_demo_credit_changed_shows_the_new_one`
    (`tests/test_site_export.py`): puts the old line in a demo run's
    manifest, runs `report` and `site-export`, and reads the report, every
    map in the run and in `site/`, and `site.json`.
  - `test_a_map_names_the_crash_model_not_its_repository` now checks both
    key notes and both pop-ups; the unusual-corners browser test reads the
    note in the drawn key.

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `uv run pytest tests/test_site_export.py tests/test_crash_forecast.py tests/test_map_page.py -k "demo_credit or crash_model or unusual"` | `8882c86` source, new tests | 3 failed, 1 passed | implementer |
  | same | `f6b4bc9` | 4 passed | implementer |
  | `make check` | `f6b4bc9` | 1265 passed, coverage 95.93% | implementer |
  | `make validation-check` | `f6b4bc9` | 58 passed | implementer |

## Reviewer verdict, loop reader-names-1, round 2

**Accepted at `f6b4bc9e82ac226ceb128808012da8cf7ae07ab9`.** Standard
review of `45259abda0418cdb3f70190131696807c3d80c98` ->
`f6b4bc9e82ac226ceb128808012da8cf7ae07ab9`, verifying the fixes since
`8882c8657209c39e0ea28e392378e2222dd19ed5`.

**RN-1 fixed.** I built a synthetic demo run at `45259ab` and ran
`report` and `site-export` on copies of it at `8882c86` and `f6b4bc9`.
The earlier revision reproduced the module name in the local and exported
maps, HTML and Markdown reports, and `site.json`. The target showed the
new demo credit in every regenerated artifact. The two route files and the
original manifest kept their checksums. The other layer credits and the
short map credit matched across the revisions.

**RN-2 fixed.** With both synthetic crash layers enabled, the target's
forecast and unusual-corner key notes both identify “the crash model” in
headless Chrome. I checked a local destination map and the exported combined
map. Both key headings omit the parenthetical repository name. Both pop-ups
retain their model attribution, and the route-model paragraph retains the
“List of assumptions” link.

### Verification

- Four focused regression tests passed across `test_site_export.py`,
  `test_crash_forecast.py`, and `test_map_page.py`.
- `uv sync --locked` and `make check` passed (1,265 tests, 95.93% coverage).
- `git diff --check` passed for both the full slice and the fix range.
- `make validation-check` passed (58 validation tests).
