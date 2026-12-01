# Review: site-export

## Current state

- Status: complete, accepted at `1ea5c83`
- Next action: none
- Review target: `5eb9189` -> `1ea5c83` (accepted, round 2)
- Open findings: none (SE1 and SE2 fixed in `1ea5c83`)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `site-export-1`, round 2 of at most 3 (Critical tier)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-01 02:11`

## Handoff, round 1

- Tier: Standard (a new public output format, a new command, new config keys).
  Raise it if the privacy guards warrant Critical.
- The format was agreed with bike-safety-ca, whose public site will read it,
  and approved by the user. `docs/site-export.md` is the contract.
- Intended behavior and acceptance criteria:
  - `walkbike-routes site-export --out <run>` writes `<run>/site/site.json`
    and `<run>/site/map.html`, and nothing else in `site/`.
  - It refuses (exit 2, `ExportError`, no `site/` folder) unless the run's
    manifest settings have `site.publish: true`.
  - `site.json` follows `docs/site-export.md`: `version` 1, `study`, `city`
    (`site.city`), `built`, `draft`, `synthetic`, `destinations` (id, name,
    `kind` from the new optional `category`), `priority` (each mode's first
    route model, walk then bike, worst first; joint lists when there are
    several destinations; each with mode, tag, where, why, people rounded,
    at), `credits` (manifest sources plus an "as provided" line), `files`.
  - The exported map has no crash forecast or recorded crashes, even when the
    run's own maps draw them (`site_map` passes empty crash fields).
  - The map template's data is in `<script id="map-data">` and its code in
    `<script id="map-code">`; maps otherwise behave as before (the headless
    map tests pass).
  - `Destination.category`, `LocalLayer.credit` and `Study.site` (`publish`,
    `city`) are accepted in configs. A local layer's credit is appended to its
    line in the sources.
  - `build_maps` output is unchanged apart from the script split
    (refactored to share `_inputs` and `_destination_data` with `site_map`).
- Changed areas: `__main__.py`, `config.py`, `config_models.py`,
  `report/map.html`, `report/map.py`, `report/site_export.py` (new), tests,
  `docs/site-export.md` (new), `docs/adapting.md`, `README.md`.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `bc4bab4` | 1088 passed | implementer |
  | `make validation-check` | `bc4bab4` | 58 passed | implementer |
  | new tests with `src/` at base | base src, head tests | collection error: no `walkbike_routes.report.site_export` | implementer |

- Condition inventory:

  | Condition | Test | Result |
  | --- | --- | --- |
  | refused without `site.publish`, CLI exit 2, no folder | `test_a_study_is_exported_only_when_its_config_says_publish` | caught |
  | format fields, files listed and written, separate script blocks | `test_the_export_names_its_files_and_says_what_it_is` | caught |
  | priority entries' keys, modes, order | `test_each_priority_place_says_where_why_how_many_and_for_which_mode` | caught |
  | crash layers drawn privately but left out of the export | `test_a_site_export_leaves_the_crash_layers_out` | caught |
  | local layer `credit` parsed | `test_a_local_layer_takes_a_credit` | caught |
  | credit appended in `sources()` | not exercised directly | – |
  | single-destination study (no joint lists) | not exercised directly | – |

- Settled decisions (do not re-report): the report is not exported in version
  1 (its links point at the run's other maps); `draft` is always true; crash
  layers are left out unconditionally (no override); `kind` in the JSON comes
  from `category`, because `Destination.kind` already means point or area.
- Known limitations and out of scope: map size work is a separate change.
  Whether any real study sets `publish` is the user's decision, not part of
  this change.

## Review, round 1

- Loop: `site-export-1`, round 1.
- Target: `5eb9189..bc4bab4` (`bc4bab4ab7d886ed610d4b093216e2e6501e1b42`); handoff read from `11db0df`.
- Tier raised to **Critical**: the new public-export opt-in is a privacy boundary. Exporting data outside the current opted-in manifest can carry prior private-run content into the public artifact. No publication action was performed in this review.
- Verdict: **changes requested at `bc4bab4`**. Two confirmed blocking findings; no hypotheses reported.

### SE1 — P1, blocking: stale joint lists bypass the current run's export boundary

- Location: `src/walkbike_routes/report/site_export.py:84` and `:88`.
- Trigger: run several destinations into a folder with `site.publish: false`, then rerun a single destination into the same folder with `site.publish: true`. Old `all-destinations/<mode>-<preset>/` lists remain on disk, but are absent from the new manifest.
- Violated invariant: the export must describe the current opted-in run, using the single destination's own priorities; prior private-run files are outside that scope. The regular map path already uses the manifest's listed files, but `priority` chooses a joint directory using `is_dir()` and reads any existing place file using `exists()`.
- Evidence: a synthetic two-destination, publish-false run left an old joint street list. After a publish-true, single-destination rerun, the old path was absent from the current manifest. A made-up sentinel label inserted in that prior list nevertheless appeared in `site/site.json` (one stale priority entry). The current map correctly used the single destination, so JSON and map also disagreed. A fresh single-destination output exported 19 legitimate priorities, confirming this depends on stale files, not lack of current data.
- Requested fix: select joint versus destination lists from current-run metadata and restrict every priority read to manifest-listed files. Add a same-folder multi-to-single rerun regression, with the earlier run not opted in, and assert the export contains only current destination priorities.

### SE2 — P2, blocking: the valid destination ID `NA` loses its priority entries

- Location: `src/walkbike_routes/report/site_export.py:43`.
- Trigger: export a fresh single-destination run whose ID is the literal `NA`.
- Violated invariant: destination identifiers remain text and the priority list includes that destination's current priority places. Specifying `dtype=str` alone does not disable pandas' default NA parsing. The ID becomes a missing value, `priority` turns it into the folder name `nan`, and silently returns an empty list.
- Evidence: a fully parsed synthetic NA-ID study, using relabeled demo destination/access-point tables, had 19 current priority places. `export_site` wrote zero priority entries, while its map preserved `NA` correctly. Feeding `priority` the same CSV with default NA parsing disabled returned all 19. Existing map/report summary readers explicitly preserve identifiers, so reuse that behavior here.
- Requested fix: read export summary identifiers with default NA conversion disabled (or reuse the existing summary reader), without changing numeric handling. Add a single-destination `NA` regression asserting its exported priority list matches its current place files.

### Verification and limits

- Independent detached snapshot at the exact target. `uv sync --locked --offline` passed. Final completed `make check`: lint, format, types passed; 1,064 tests passed, 22 deselected, 94.62% coverage. Three existing multiprocessing fork warnings. `make validation-check`: passed, 58 tests. `git diff --check 5eb9189..bc4bab4`: passed.
- Extra probes passed for fresh single-destination export, local credit propagation, and crash omission on both single and combined maps: patched crash readers would raise if reached, but were never called, and all three exported crash fields were empty/null. No crash records were used. Base/head map-refactor comparison found identical data across three synthetic demo maps; the map-code block was identical across them.
- Final-run exclusions: `tests/test_env_file.py` ignored; the previous 21 companion-private-YAML parameter cases plus the new `test_a_site_export_leaves_the_crash_layers_out` deselected. An initial check invocation included that new test, which creates/reads its own synthetic companion YAML, before I noticed the missing exclusion; I stopped that invocation and restarted with the corrected filter. No implementer-private files or real records were accessed. Crash omission was independently verified with in-memory instrumentation instead.
- All additional outputs and sentinel values were made up in temporary folders. The findings concern the new export contract; no preexisting-export regression is claimed because the base has no export API. Implementation tree unchanged apart from this entry. Snapshot and probe artifacts removed after the verdict.

## Handoff, round 2

- Target: `bc4bab4..1ea5c83`. Tier: Critical, as raised in round 1.
- SE1 fixed: `priority(out, summary, listed)` reads only files in the
  current manifest's `files`. It chooses the joint lists only when the
  current run listed a joint place file for that run, and otherwise reads the
  first destination's own lists. `export_site` builds `listed` the same way
  `map._inputs` does.
- SE2 fixed: `map.read_summary(out)` (factored out of `map._inputs`, which now
  calls it) reads identifiers as text with default NA parsing off, then
  `in_order`. `export_site` uses it.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `1ea5c83` | 1090 passed | implementer |
  | `make validation-check` | `1ea5c83` | 58 passed | implementer |
  | SE1 reproduction (demo: two destinations unpublished, then one published, same folder) | `bc4bab4` | export listed `S1` with 38 people from the stale joint list; the school's own street list had no priority places | implementer |
  | the 2 new tests with `src/` at `bc4bab4` | base src, head tests | import error: no `read_summary` (behavioural evidence is the row above, and round 1's SE2 probe) | implementer |

- New tests: `test_an_earlier_private_run_into_the_same_folder_is_not_exported`
  (same-folder multi-destination unpublished run, then a single published
  one; the export equals the destination's own current priority list);
  `test_a_destination_called_na_keeps_its_priority_places` (an `NA` id keeps
  its places; an unlisted file is not read).

## Review, round 2

- Loop: `site-export-1`, round 2, Critical tier.
- Target: `bc4bab4..1ea5c83` (`1ea5c833b256d6d0b74ae57958b4bb51ae4c178b`); handoff read from `33ad738`.
- Verdict: **accepted at `1ea5c83`**. SE1 and SE2 resolved; no new findings.
- SE1 verified: priority selection and every place-file read now depend on the current manifest's listed paths. The same synthetic unpublished multi-destination -> published single-destination rerun probe reproduced one stale private-run sentinel on `bc4bab4`; head exported zero such entries and its entire priority list exactly matched a fresh current single-destination run. Instrumenting `_read_places` confirmed every head priority read was manifest-listed.
- SE2 verified end to end with a fully parsed synthetic `NA`-ID study and relabeled made-up destination/access-point tables. The same export wrote zero priorities on `bc4bab4`, versus all 19 expected priorities on head. Head's list matched the fresh school study's priorities exactly. The shared summary reader preserves identifier text while retaining numeric parsing; map input behavior is unchanged by its extraction.
- Opt-in refusal still raised ExportError before creating `site/` in the synthetic unpublished run. Single-destination and combined export-map paths still left all crash fields empty/null, with instrumented crash readers never called. These probes used no crash input files or real records.
- Independent detached snapshot checks: `uv sync --locked --offline` and `make check` passed: lint, format, types; 1,066 tests passed, 22 deselected, 94.68% coverage. Three existing multiprocessing fork warnings. `make validation-check` passed, 58 tests. `git diff --check bc4bab4..1ea5c83` passed.
- Privacy exclusions applied from the start this round: `tests/test_env_file.py` ignored; the 21 earlier companion-private-YAML parameter cases plus `test_a_site_export_leaves_the_crash_layers_out` deselected. No `.env`, `*.local.yaml`, repository data/output, implementer-private files or real records read. All extra builds and sentinel values were synthetic and temporary.
- Implementation tree unchanged apart from this entry. Base/head snapshots and probe artifacts removed after the verdict. Acceptance authorizes no commit, push or merge.
