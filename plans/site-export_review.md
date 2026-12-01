# Review: site-export

## Current state

- Status: awaiting review, round 1
- Next action: reviewer
- Review target: `5eb9189` -> `bc4bab4`
- Open findings: none yet
- Decisions needed from the user: none

## Loop

- Loop ID and round: `site-export-1`, round 1 of at most 3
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
