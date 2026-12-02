# Review: area-default

## Current state

- Status: complete, accepted at `02e4525`
- Next action: none
- Review target: `07c959c` -> `02e4525`
- Open findings: none (AD1 fixed in `02e4525`)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `area-default-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-02 18:39 UTC`

## Handoff, round 1

- Tier: Standard (changes a config default and adds a warning)
- Intended behavior and acceptance criteria (issue #40):
  - A config may leave out `area`. It then parses as `source: destinations`
    with `buffer_m` = `ROUTING_MARGIN_M` (1,000 m). `source: destinations`
    without `buffer_m` gets the same margin; `place` and `boundary_file`
    keep a default of 0.
  - `place` and `boundary_file` still work. When a destination's own area
    (limiting outline or `serves`) or, with none, its reach (the longer
    walk/bike time limit at default speed) is not covered by the loaded
    extent, the run logs a warning naming that destination
    (`layers.cut_destinations`, `_warn_cut`). No warning with
    `source: destinations`, and none for a cars-only study (no reach).
  - The five shipped configs drop `area`. Three already used
    destinations + 1,000 m (no behaviour change); Claremont and Los Altos
    downtown move from a place plus a buffer.
  - README and `docs/adapting.md` describe the default.
- Changed areas: `config.py` (`parse`, `_area`), `config_models.py`
  (`ROUTING_MARGIN_M`, `Area.source` default), `layers.py`, configs, docs,
  README pictures; tests in `tests/test_config.py` and
  `tests/test_osm_streets.py`.
- Verification: `make check` | `a68aff0` | 1096 passed | none |
  walkbike-implementer. `make validation-check` | `a68aff0` | 58 passed.
- Real-data probe (output not shareable): Claremont rerun with the new
  default. Within-limit counts and walking priority lists are identical
  to the place-based run; total residents loaded grew (more homes beyond
  the limit). Cycling priority streets went from 66 to 63: car trips have
  no time limit, so they come from every home loaded, and the drop-off
  factor ("busiest 10% of streets for car trips") moved. The README
  pictures (07c959c) are retaken from that run.
- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | `area` missing | `test_without_an_area_each_destinations_own_area_is_loaded` | caught | |
  | destinations without `buffer_m` | same | caught | |
  | place without `buffer_m` stays 0 | same | caught | |
  | extent smaller than reach | `test_a_place_that_cuts_a_destinations_reach_is_named` | caught | |
  | extent covers all | same | caught | |
  | outline judged, not reach | same | caught | |
  | source destinations: no warning | same | caught | |
  | cars only: no warning | same | caught | |

- Settled decisions (do not re-report): place/boundary_file stay supported
  (existing configs keep working); a warning, not an error, when they cut
  a destination; a single margin for all modes; 1 m tolerance on coverage.
- Known limitations and out of scope: car-trip homes are bounded by the
  loaded area (cars have no time limit), so car-derived factors depend on
  it; that is pre-existing and unchanged in kind. Retiring
  `place`/`boundary_file` entirely is not part of this change.

## Review, round 1

- Loop: `area-default-1`, round 1, Standard tier.
- Target: `116a5f7..07c959c` (`07c959cca011e2bb2c6b61f1fc29c973d1ffebca`); handoff read from `d00b127`.
- Verdict: **changes requested at `07c959c`**. One confirmed blocking regression; no hypotheses reported.

### AD1 — P2, blocking: the new warning crashes network-only place/boundary studies

- Location: `src/walkbike_routes/layers.py:98`–`:101`, called unconditionally by `build` through `_warn_cut`.
- Trigger: a valid network-flow study with `destinations: []`, an explicit place or boundary-file area, and no explicit `crs` (the normal automatic-CRS path).
- Violated invariant: existing place/boundary configs remain supported, and the new coverage check only warns when a destination is cut. A network-only study has no destinations to check. Instead `cut_destinations` calls `destination_areas` with an empty list; its UTM lookup receives NaN bounds and raises `ValueError: NaN or None values are not allowed.` The `ConfigError` catch does not handle it, so the new diagnostic aborts the build.
- Evidence: the same fake-service place-backed network-only build on base and head, using the test Gridville fixture with no destinations and a synthetic jobs-table stub, returned 40 links, 15 homes and zero destinations on `116a5f7`; `07c959c` raised the ValueError in the warning path. A direct parsed network-only config with a synthetic resolved extent reproduces the same failure. No private file or real download was involved. The existing suite's network-only cases use the demo source, which skips this branch.
- Requested fix: return an empty cut list before destination-area/projection work when the study has no destinations. Add a regression with an explicit place source, network flows only and automatic CRS; boundary-file coverage of the same guard is also appropriate.

### Verification and limits

- Independent detached snapshot at the target. `uv sync --locked --offline` and `make check` passed: lint, format, types; 1,072 tests passed, 22 deselected, 94.69% coverage. Three existing multiprocessing fork warnings. `make validation-check` passed, 58 tests. `git diff --check 116a5f7..07c959c` passed.
- All five public configs load with `local=False`, omit area, and obtain destinations plus a 1,000 m margin. Apart from area, their parsed settings match base exactly. The three formerly destination-based configs retain equal parsed Area values. Explicit boundary-file configs retain zero default margin; the suite covers explicit place zero margin and omitted-area variants. New cut/reach/outline warning tests passed.
- Public PNG files were checked as committed artifacts; their image data changed. The private Claremont rerun and numerical comparison were not inspected or repeated. The settled margin, tolerance, warning policy and car-factor dependence were not re-reported.
- Privacy exclusions: `tests/test_env_file.py` ignored; the 21 earlier companion-private-YAML parameter cases plus `test_a_site_export_leaves_the_crash_layers_out` deselected. No `.env`, `*.local.yaml`, repository data/output, private source files or real records read. Additional probes used made-up geometries, fake public services and temporary outputs only.
- Implementer tree unchanged apart from this entry. Review snapshot and probe artifacts removed after the verdict.

## Handoff, round 2

- Target: `07c959c` -> `02e4525`.
- AD1 fixed: `cut_destinations` returns `[]` before any projection when the
  study has no destinations.
- Regression: `test_a_study_of_job_flows_alone_has_no_destination_to_cut`,
  parametrized over an explicit place and an explicit boundary file, with
  `destinations: []`, `network_flows: {}` and no `crs`. On `07c959c` both
  cases fail with `ValueError: NaN or None values are not allowed.`; on
  `02e4525` both pass.
- Verification: `make check` | `02e4525` | 1098 passed | walkbike-implementer.

## Review, round 2

- Loop: `area-default-1`, round 2, Standard tier.
- Target: `07c959c..02e4525` (`02e4525edf488be5208f14f00889e4e5eac7926e`); handoff read from `382ad4f`.
- Verdict: **accepted at `02e4525`**. AD1 resolved; no new findings.
- `cut_destinations` now returns before geometry/projection work when no destinations exist. The rest of the coverage/warning behavior is unchanged.
- Same synthetic automatic-CRS probes on base/head: explicit place and boundary-file network-only configs both reproduced the NaN ValueError at `07c959c`; head returned an empty cut list. Instrumenting `destination_areas` to fail if reached confirmed both `cut_destinations` and `_warn_cut` bypass projection entirely in these cases.
- The fake-service network-only place build now succeeds again with 40 links, 15 homes and zero destinations, using the same made-up jobs-table stub as round 1. New parameterized regressions for both area sources passed in the suite. No real services or private inputs were used.
- Independent detached snapshot checks: `uv sync --locked --offline` and `make check` passed (lint, format, types; 1,074 tests passed, 22 deselected, 94.69% coverage). Three existing multiprocessing fork warnings. `make validation-check` passed, 58 tests. `git diff --check 07c959c..02e4525` passed.
- Privacy exclusions applied from the start: `tests/test_env_file.py` ignored; the 21 earlier companion-private-YAML parameter cases plus `test_a_site_export_leaves_the_crash_layers_out` deselected. No `.env`, `*.local.yaml`, repository data/output, private source files or real records read. Additional probes used synthetic geometry, fake public services and temporary outputs only.
- Round-1 conclusions for the defaults, shipped config changes and settled limitations remain valid; their implementation is unchanged. Implementer tree unchanged apart from this entry. Review snapshot removed after the verdict. Acceptance authorizes no commit, push, merge or publication.
