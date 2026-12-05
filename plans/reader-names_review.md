# Review: reader-names

## Current state

- Status: ready for reviewer
- Next action: reviewer, round 1
- Review target: `45259ab` -> `8882c86`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `reader-names-1`, round 1 of at most 2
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
