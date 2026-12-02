# Review: screen-words

## Current state

- Status: complete, accepted at `2a3ff8f`
- Next action: none
- Review target: `5bae664` -> `2a3ff8f`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `screen-words-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-02 22:37 UTC`

## Handoff, round 1

- Tier: Standard (changes saved screen columns and the run format; no
  guard loosened)
- Context: slice 3 of `plans/render-split_plan.md`; closes #61 (SR1 from
  the score-at-report review).
- Intended behavior and acceptance criteria:
  - The barriers screen saves places as data: `place_kind`,
    `place_streets` (list), `place_near`, `section_count`; the treatment
    as its key (`bike_lane`, `signal`, `sidewalk`, `crosswalk`); the
    best part as `best_part_id`, `best_part_kind`, `best_part_streets`,
    `best_part_near`, `best_part_section_count`,
    `best_part_minutes_saved`. No label, treatment or best-part words are
    saved. `report` words them (`screens.place_label`, `best_part_label`,
    `treatment_label`, label helpers in `places.py`).
  - `summary.csv` has no `homes_counted` column; `text.homes_counted`
    makes it from `manifest["settings"]`, and `map.with_homes_counted`
    inserts it where it was.
  - Map treatment colours are keyed by treatment key (each screen row
    carries `"key"`), so rewording a treatment keeps its colour.
  - `RUN_FORMAT = 3`; older folders refused, no fallbacks.
  - `WATCH_NOTE`, README and `docs/assumptions.md` no longer describe
    exposure tables written by `run`; README says the rules are current
    defaults plus `exposure_overrides`.
- Verification:
  - `make check` | `2a3ff8f` | 1123 passed | walkbike-implementer.
  - `make validation-check` | 58 passed | walkbike-implementer.
  - Golden (implementer, demo): `report.md` differs only in the reworded
    watch note; each `map.html` differs only by the added `"key"` fields
    and the colour table keyed by key (same colour per treatment:
    bike_lane and sidewalk #111, crosswalk #6a3d9a, signal #b2182b);
    `summary.csv` has no `homes_counted`; manifest `run_format` 3.
  - Golden (implementing agent): demo plus two variants (nearest group,
    two walk presets, `shorter_limits_min: [10]`, publish; and a child walk
    preset bringing in the sidewalk treatment): site.json byte-identical;
    241 screen rows (88, 37, 116), 9 best parts, all with the same label,
    treatment, best-part words and numbers as before.
- Tests: `tests/test_render_from_run.py` (routing stubbed to fail: new
  treatment, junction, street, span and homes-counted wording appear from
  `report` and `site-export`; run files hold no such words and are
  unchanged); a place-label unit test; screen, study and site-export tests
  updated.
- Settled decisions (do not re-report): manifest `sources` credit lines
  stay written by `run` (they depend on layer columns and validation/
  reads them); data-like strings (`access_role`, `travel_time_band`,
  `weight_unit`) stay.
- Known limitations: `barrier_sections` now returns `cross_streets` as a
  list, so a name containing ";" stays whole.

## Reviewer verdict, round 1

- Loop: `screen-words-1`, round 1.
- Target: `5bae66405e1af04ac7c015992555bc7f6050c340` ->
  `2a3ff8ff88ec9f2049b84298472a819b5d439198`.
- Tier: Standard, unchanged.
- Verdict: **accepted at `2a3ff8ff88ec9f2049b84298472a819b5d439198`**.
- Findings: none. No blocking defects or confirmed regressions found.
- Reviewed committed source and tests in an isolated local clone with its
  own `.git`; no private layers or existing run outputs were read.
- Checks: `uv sync --locked` passed with a temporary uv cache. `make check`
  passed lint, formatting and type checks; its test run had 1,110 passes and
  13 browser failures because Chromium could not run in the sandbox. The
  same browser smoke probe failed identically on the base commit. Re-running
  `uv run --locked pytest -q tests/test_map_page.py` outside the sandbox passed
  all 13 tests, including every mode/layer and shorter-limit rendering.
  `make validation-check` passed, including all 58 validation tests.
- Independent base/head probe: built the made-up demo with a nearest group,
  a shorter limit of 10 minutes and site publishing enabled. Both builds,
  reports and site exports succeeded. `site.json` was byte-identical; all
  four maps had identical embedded data after removing the added treatment
  keys. `report.md` differed only in the intended watch-note correction.
  Both had 37 screen rows. The base saved screen wording and
  `homes_counted`; the target saved neither, as required.
- Acceptance does not authorize commit, push, merge, tag or publication.
