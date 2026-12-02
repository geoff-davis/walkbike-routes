# Review: area-wording

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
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
