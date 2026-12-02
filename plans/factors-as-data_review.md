# Review: factors-as-data

## Current state

- Status: complete, accepted at `c7176d9`
- Next action: none
- Review target: `5c18a29` -> `c7176d9`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `factors-as-data-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-02 20:16 UTC`

## Handoff, round 1

- Tier: Standard (refactor of scoring internals; adds a persisted column)
- Context: slice 1 of `plans/render-split_plan.md`.
- Intended behavior and acceptance criteria:
  - Street and crossing scoring produce factors as data:
    `exposure_factors.Factor(code, points, params)`. `factors_text()` is the
    only producer of the `risk_factors` sentences, and its output is
    identical to before for every case.
  - Street sections are grouped by `(name, risk_points, tuple of Factor)`
    instead of `(name, risk_points, risk_factors text)`; grouping results
    are unchanged.
  - Exposure tables (per destination, per limit, and all-destinations) gain
    a `factors` column: a JSON list of `{"code", "params", "points"}` in
    reading order. Every existing column is unchanged; readers are
    untouched.
- Changed areas: new `analysis/exposure_factors.py`; `exposure_streets.py`,
  `exposure_crossings.py` (`_crossing_points`, `_junction_points` return
  `(total, factors)`), `exposure_lists.py` (`factors_of` removed, `factors`
  column added); tests `tests/test_exposure_factors.py` (new, 16) and
  `tests/test_exposure_rules.py`.
- Verification:
  - `make check` | `c7176d9` | 1114 passed, 96% | walkbike-implementer.
  - `make validation-check` | `c7176d9` | 58 passed.
  - Golden: `walkbike-routes run --config config/demo.yaml` on `5c18a29`
    and `c7176d9`; all 12 exposure tables (304 rows) equal in every
    pre-existing column including geometry and column order; `report.html`
    byte-identical.
- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | street sentences unchanged | `test_exposure_factors.py` exact strings | caught | |
  | every crossing combination worded as before | same, against a copy of the old wording code | caught | bands -1..5, speeds, lanes, mode, marking, signal, counted, three point settings |
  | `factors` round-trips through parquet | same | caught | |
  | grouping by factors, not words | same | caught | fails if the key goes back to the text |
  | demo outputs unchanged | golden comparison | caught | |

- Settled decisions (do not re-report): `risk_factors` stays persisted
  until slice 2; zero-point factors are left out of the data, as they were
  left out of the text; params hold only what the wording needs
  (thresholds, stress level, band), not each place's actual speed or lanes.
- Known limitations and out of scope: nothing reads `factors` yet (slice
  2); moving scoring to `report` is slice 2.

## Review, round 1

- Loop: `factors-as-data-1`, round 1, Standard tier.
- Target: `5c18a29..c7176d9` (head
  `c7176d9f3db57b62e9f5df7b9d339e2bc1e5e8ae`).
- Verdict: **accepted at c7176d9**. No blocking or non-blocking findings.
- Reviewed the committed target in an independent local clone with its own
  `.git`; handoff read from `5eca582`. The scoring branches, factor ordering,
  zero-point omission, signal adjustment, structural grouping and persisted
  columns satisfy this slice's acceptance criteria.
- Independent base/head demo runs: all 12 exposure tables, 304 rows, are
  equal in every pre-existing column, including geometry and column order.
  Every new JSON factor list reconstructs its saved `risk_factors` sentence;
  `report.html` is byte-identical.
- Independent identical street-scoring probe on base and head: 13,824
  synthetic combinations of road class, lanes, count, speed, stress,
  sidewalk status, car access and movement type, evaluated in both modes
  with three point settings (82,944 results). Points and wording match.
- Snapshot checks: locked dependency sync; `make check` passed lint,
  formatting, type checks and 1,090 tests (94.70% coverage).
  `make validation-check` passed, including 58 tests. The 22 parameterized
  cases that load private-layer configs were deselected, and
  `tests/test_env_file.py` was excluded; no private-file behavior is certified
  by this verdict. No repository data, output, local YAML, environment files
  or actual count/trip/crash records were read. Demo outputs were generated
  solely from the made-up town in temporary directories.
- Review authorization covers this verdict and its reply only.
