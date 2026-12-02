# Review: area-wording

## Current state

- Status: complete, accepted at `c28d6af`
- Next action: none
- Review target: `22c1a6a` -> `c28d6af`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `area-wording-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-02 07:18 UTC`

## Handoff, round 1

- Tier: Small (message and docstring wording only; no guard added, removed or loosened)
- Intended behavior and acceptance criteria:
  - No error message or report line under `src/` says "study area". Errors
    that a config author meets name "the config's area", the `area`
    section they can change (issue #40 direction).
  - A report from a run made before the `homes_counted` column says
    "Of the N <unit> counted:" instead of "in the study area".
  - Every condition that raised before still raises, with the same exception type.
- Changed areas: error strings in `download/geofabrik.py`, `demand/jobs.py`,
  `network_flows.py`, `study_car.py`, `layers.py`; docstrings in
  `download/area.py` and `download/geofabrik.py`; `report/tables.py`
  `who_line` fallback and `counted_words` docstring; the three tests that
  matched the old strings.
- Pattern inventory: `grep -rn "study area" src/` at head leaves only
  `config_models.py:55`, which deliberately says readers never need a
  "study area" explained. Class and function names (`StudyArea`,
  `study_area`) are internal and unchanged. `validation/RESULTS.md`
  describes a fixed 6 x 6 km experiment and is out of scope.
- Verification: `make check` | `c28d6af` | 1094 passed, coverage 95.85%,
  lint/format/mypy passed | no skips | walkbike-implementer
- Settled decisions (do not re-report): "the config's area" wording; the
  old-run fallback "counted" (such runs counted every home loaded).
- Known limitations and out of scope: retiring the `area` section itself (#40).

## Review, round 1

- Loop: `area-wording-1`, round 1, Small tier.
- Target: `22c1a6a..c28d6af` (`c28d6af0321db1d250c6cf9e54eead5d5c66e2c5`); handoff read from `2852964`.
- Verdict: **accepted at `c28d6af`**. No findings against the stated error/report-output criteria.
- Reviewed all changed error strings and the old-run fallback. Manual diff inspection and AST comparison ignoring string contents found identical program structure across all seven changed source files; guard predicates, raise sites and exception types are unchanged. The only report behavior change is the requested fallback wording.
- Synthetic report probes passed: legacy rows without homes_counted say `Of the 10 people counted:` and retain the 40% share; modern no-area rows retain their no-area explanation, and populated-area rows retain their own area wording.
- A whitespace-aware scan of runtime string literals found no remaining `study area` phrase. Inventory qualification: besides the intentional Area class docstring, the internal Geofabrik module docstring still says `study` then `area` across a line break. This is not an error or report line and does not defeat the stated acceptance criteria; no finding is raised for that internal prose.
- Independent detached snapshot checks: `uv sync --locked --offline` and `make check` passed (lint, format, types; 1,070 tests passed, 22 deselected, 94.68% coverage). Three existing multiprocessing fork warnings. `make validation-check` passed, 58 tests. `git diff --check 22c1a6a..c28d6af` passed.
- Privacy exclusions: `tests/test_env_file.py` ignored; the 21 earlier companion-private-YAML parameter cases plus `test_a_site_export_leaves_the_crash_layers_out` deselected. No `.env`, `*.local.yaml`, repository data/output, private source files or real records read. Probes used only made-up in-memory summary rows.
- Implementer tree unchanged apart from this entry. Review snapshot removed after the verdict. Acceptance authorizes no commit, push, merge or publication.
