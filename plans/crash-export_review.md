# Review: crash-export

## Current state

- Status: complete, accepted at `cca9e43`
- Next action: none
- Review target: `09097a4` -> `cca9e43`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `crash-export-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 03:29

## Handoff, round 1

- Tier: Critical. It loosens a privacy guard: until now an export could
  never carry crash layers.
- Base: `09097a4` is the head of `guide-export` (PR #85, accepted at
  `8991149`), itself stacked on `destination-menu` (PR #84). Only
  `09097a4..512f6b7` is under review.
- Intended behavior and acceptance criteria (issue #82):
  1. Without permission an export is as before: no crash layer on any
     exported map, `crash_layers: []` in `site.json`, no crash credit.
  2. Permission is `site.crash_layers: true` in the study config (recorded
     in the run's manifest), or `site-export --crash-layers` for a run
     finished before the setting existed. Either is the author's say-so.
  3. With permission every exported map (the joint one and each
     destination's) draws exactly the crash layers the run folder's own map
     draws. `site.json` names them (`"forecast"`, `"recorded"`) and
     `credits` holds each one's credit before the "as provided" line; each
     map's own list of sources has them too.
  4. Permission adds nothing to a run with no crash layers.
  5. Permission never publishes a study: `site.publish` is still required.
  6. `site.crash_layers` must be true or false.
  7. A run folder's own map that draws a crash layer now credits it.
- Changed areas and affected producers and consumers:
  - `config_models.Site.crash_layers`, `config._site`.
  - `report/map.py`: `site_maps(..., crash_layers=False)` now also
    returns the credits of the layers drawn; `_crash_layers`,
    `crash_credits`, `_crediting`, `NO_CRASH_LAYERS`; `build_maps`
    uses the same helpers.
  - `report/site_export.py`: `export_site(..., crash_layers=False)`;
    `site.json` gains `crash_layers`.
  - `__main__.py`: `site-export --crash-layers`.
  - `report/text.py`: `CRASH_CREDITS`.
  - `docs/site-export.md`, `docs/adapting.md`, `docs/using-the-maps.md`.
  - Consumer: a site reading `site.json`; `crash_layers` is added within
    version 1 and a missing key means none.
- Pattern inventory: `page()` is called for published pages only from
  `site_maps`; its one caller is `export_site`. No other code writes
  under `site/`.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | the same tree before the rebase onto `09097a4` | 1,183 passed, coverage 95.9% | implementer |
  | `uv run pytest tests/test_site_export.py tests/test_crash_forecast.py tests/test_recorded_crashes.py tests/test_config.py` | `512f6b7` | all passed | implementer |
  | `uv run pytest tests/test_recorded_crashes.py tests/test_crash_forecast.py` with `src/` at the base | base | 6 failed (every new or changed test), 27 passed | implementer |

- Condition inventory (all conditions):

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | No setting, no flag, run has a forecast | `test_a_site_export_leaves_the_crash_layers_out` | caught | pages, credits and `site.json` |
  | Setting true, forecast | `test_a_study_that_allows_it_exports_its_crash_layers_with_their_credit[site0]` | caught | pages equal the run folder's layer |
  | Flag, setting absent | the same test, `[site1]` | caught | through `cli.main` |
  | Setting true, run has no crash layers | `test_allowing_crash_layers_adds_none_to_a_run_without_them` | caught | |
  | Setting true, recorded crashes only | `test_recorded_crashes_are_exported_only_when_the_study_allows_it` | caught | names only `recorded` |
  | Setting false in the manifest | the same test | caught | |
  | Manifest with no `crash_layers` key (an older run) | the same test | caught | |
  | Permission without `site.publish` | the same test | caught | `ExportError` |
  | Setting not a boolean | `test_crash_layers_are_allowed_only_by_true_or_false` | caught | default false asserted |
  | Run folder map credits its layer | `test_a_site_export_leaves_the_crash_layers_out` | caught | first assertions |
  | Both layers at once | not exercised | | each is tested alone; `crash_credits` handles them independently |
  | Forecast present but every row outside the streets | not exercised | | the layer file is then not written, so the run has none |

- Settled decisions (do not re-report):
  - The user chose opt-in per study by a config setting (2026-12-03).
    The crash data's other rules are unchanged: no crash records in
    commits, PR text, review prompts or anything the reviewer reads. Tests
    use made-up layers.
  - The command-line flag exists because the setting is read from the
    run's manifest, and a run takes hours.
  - The crash credits name bike-safety-ca and California SWITRS, as the
    map's own layer notes already do.
- Known limitations and out of scope:
  - The exported detail is what the run folder's map shows; there is no
    coarsening option.
  - Barriers at shorter limits (#83).

## Reviewer verdict, round 1

- Loop: `crash-export-1`, round 1.
- Target: `09097a49e532ad952ac4299f5b1b42f8376c80a7` ->
  `512f6b7ff3846d465295109ef854584de9d11479`.
- Tier: Critical, unchanged.
- Verdict: **changes requested at
  `512f6b7ff3846d465295109ef854584de9d11479`**.
- Blocking finding: CE-1 below, confirmed with made-up layer fixtures.
- Checks: `uv sync --locked`, `make check` (1,183 passed; coverage 95.94%),
  `make validation-check` (58 passed), and `git diff --check` passed.
  Browser tests ran outside the sandbox so Chromium could launch.
- Independent base/head probes used a fresh demo run with both fabricated
  layer types. Valid true permission and the explicit flag exported exactly
  the private-map layers, with both credits in every exported map and before
  the as-provided line in site.json. Absent/false permission excluded both,
  including re-export after an opt-in. Unlisted layer files were ignored,
  and `publish:false` was refused even with the flag.
- No real crash records, private layers or existing run outputs were read.
  Review used isolated local clones with their own `.git`; all layer data
  in the probes were invented. No record details are included here.

### CE-1 — P1, blocking: truthy non-booleans in the manifest grant permission

- Location: `src/walkbike_routes/report/site_export.py:91`.
- Trigger: a run manifest has `settings.site.publish: true` and
  `settings.site.crash_layers: "false"` (a JSON string), with no
  `--crash-layers` flag. The same problem occurs with the string `"true"`
  or the number `1`.
- Actual: `bool(site.get("crash_layers"))` converts each of these values
  to true. The export writes both fabricated layer types into the joint
  page and both destination pages, and lists both layer names and credits
  in site.json. The identical base probe excluded the layers.
- Violated invariant: publishing the study alone must not grant permission
  to expose crash layers; permission requires a literal true setting or
  the explicit flag, and the setting must be boolean. A string spelling
  false is neither. Config parsing correctly rejects non-booleans, but
  `site-export` reads the serialized manifest directly and does not run
  that validator. The defect is at that separate permission boundary.
- Requested fix: validate the manifest value as a boolean, defaulting only
  a missing key to false, before using it to decide whether to load/export
  crash layers. Reject an invalid value with a useful `ConfigError` or
  `ExportError`; do not coerce it by truthiness. Preserve the explicit
  flag and the independent publish requirement.
- Regression check: with a fresh made-up run holding a listed crash layer,
  replace only `manifest["settings"]["site"]["crash_layers"]` with
  `"false"`, `"true"`, `1` and a nonempty container, then call
  `export_site` without the flag. Each must be refused without granting
  crash permission. Retain the existing missing/false/true and CLI tests.

No commit, push, merge, tag or publication is authorized by this verdict.

## Handoff, round 2

- Target: `09097a4` -> `cca9e43`. The fix is commit `cca9e43`; the commit
  before it, `3c255a2`, is the round 1 handoff and changes only this file.
- CE-1, fixed. Confirmed before fixing: the new
  `test_a_manifest_setting_that_is_not_true_or_false_grants_nothing`
  (`"false"`, `"true"`, `1`, `0`, a list, null) failed all six cases on
  `512f6b7` and passes on `cca9e43`. `export_site` now refuses a
  `site.crash_layers` in the manifest that is not a boolean, with or
  without the flag, before anything is written; only a missing key
  defaults to false.
- Pattern inventory: the same coercion guarded `site.publish`
  (`if not site.get("publish")`), so a manifest holding the string
  `"false"` published a study. It existed before this branch; it is fixed
  here because it is the same boundary: publish must be literally true.
  `test_a_manifest_publish_setting_that_is_not_true_publishes_nothing`
  failed all four cases on `512f6b7`. The remaining `bool()` in the file
  is `synthetic`, which grants nothing: a value that counts as true only
  adds the made-up-data warning.
- Verification: `make check` at `cca9e43`: 1,193 passed, run by the
  implementer.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| CE-1 | P1 | yes | `report/site_export.py`, `export_site` | fixed | `cca9e43`; the two tests named above, failing on `512f6b7` |

## Reviewer verdict, round 2

- Loop: `crash-export-1`, round 2.
- Target: `09097a49e532ad952ac4299f5b1b42f8376c80a7` ->
  `cca9e4311a1837e7929581bd73a3cf5dfd24416e`.
  Fix verification compared `512f6b7ff3846d465295109ef854584de9d11479`
  with this head.
- Tier: Critical, unchanged.
- Verdict: **accepted at `cca9e4311a1837e7929581bd73a3cf5dfd24416e`**.
- Finding ledger: **CE-1 verified fixed**. No new blocking defects or
  confirmed regressions found in the guard changes.
- Checks: `uv sync --locked`, `make check` (1,193 passed; coverage 95.94%),
  `make validation-check` (58 passed), and `git diff --check` passed.
  Browser tests ran outside the sandbox so Chromium could launch.
- Identical independent base/head probes used a fresh made-up demo run
  with both fabricated layer types and an existing export. Strings
  `"false"` and `"true"`, numbers 1 and 0, a nonempty list and null in the
  manifest's crash permission are now refused, both with and without the
  flag. Every refusal left all existing export files byte-identical.
  Round 1 accepted these same invalid values.
- The same probe verified that truthy non-boolean publish settings are now
  refused without changing export files. Missing and false crash permission
  still omit both layers from all three maps; literal true or the explicit
  flag still include both. The suite retained the separate publish guard,
  credits and no-layer checks.
- Review used isolated local clones with their own `.git`. No real crash
  records, private layers or existing user run outputs were read; all probe
  layer data were invented, and no record details are included here.
- Acceptance does not authorize commit, push, merge, tag or publication.
