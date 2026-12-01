# Review: map-defaults

## Current state

- Status: complete, accepted at `04d7da0`
- Next action: none
- Review target: `901a277` -> `04d7da0` (accepted, round 2)
- Open findings: none (MD1 fixed in `04d7da0`)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-defaults-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-01 19:44`

## Handoff, round 1

- Tier: Standard (new config setting and map behaviour; reason wording)
- Intended behavior and acceptance criteria (all asked for by the user):
  1. `b53f65b`: a study's optional `map: {mode, limit_min}` sets the view each map opens on. `mode` must be one of the study's modes; `limit_min` needs `mode` and must be that mode's limit or one of `shorter_limits_min` (walk and bike only). Unset, maps open as before (first mode, full limit). A run view in the address hash still wins. Both Los Altos configs open on bike at 10 minutes.
  2. `b53f65b`: terms with a definition (`.gl`) show it at once in one `#tipbox` on mouseover, focus or tap, instead of the browser's title tip; the title moves to `data-tip` on first show. Moving onto anything else hides it. The expected-trips definition now explains the figure using the run's decay curve title and median miles (passed in `D.curves`; a curve that is not shipped falls back to generic text).
  3. `9f2b9c5`: `tier_reason` no longer repeats the points bar ("priority needs 3") in every place's reason; the rule sentence (`fix_first_rule`) still states it once. With `busiest_share`, the busiest clause now reads "; about N … or more would put it among the busiest …".
- Changed areas: `config.py`, `config_models.py` (`MapStart`, `Study.map`), `report/map.py` (`_start`, `_curves`), `report/map.html`, `analysis/exposure_rules.py`, two configs, `docs/adapting.md`. Consumers: the per-destination and combined maps, the site export's `map.html`, the report's reasons.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `9f2b9c5` | 1092 passed | implementer |
  | `make validation-check` | `9f2b9c5` | 58 passed | implementer |
  | `test_a_map_opens_on_a_mode_and_one_of_its_limits`, `test_a_map_opens_on_the_studys_view_and_explains_expected_trips` | `901a277` | fail (no `MapStart`) | implementer |

- Condition inventory:

  | Condition | Test or probe | Result |
  | --- | --- | --- |
  | map unset | config test; existing browser tests | caught |
  | mode not in study | config test | caught |
  | limit not offered / limit without mode / unknown key | config test | caught |
  | opens on bike at 5 min (demo) and tip shows, then hides | browser test | caught |
  | hash view wins over start | not exercised | existing hash path runs first |
  | full-limit start (limit equals the mode's cap) | config test accepts; map picks the "" option | not exercised in browser |

- Settled decisions (do not re-report): the bar is stated once, not per place (user's request); the setting lives in the study config rather than a code-wide default, so other studies are unchanged.
- Known limitations: the existing behaviour of keeping the chosen limit when switching mode is unchanged (one browser test now resets it explicitly).

## Review, round 1

- Loop: `map-defaults-1`, round 1, Standard tier.
- Target: `901a277..9f2b9c5` (`9f2b9c55d7e8b0df5ab20fe00d22d5d4d3bf682d`); handoff read from `f0def6a`.
- Verdict: **changes requested at `9f2b9c5`**. One confirmed blocking finding; no hypotheses reported.

### MD1 — P2, blocking: defined terms open two overlapping tooltips

- Location: `src/walkbike_routes/report/map.html:104`–`:110`, interacting with the existing tooltip handler at `:395`–`:404`.
- Trigger: hover or focus a `.gl` term, such as the expected-trips definition.
- Violated criterion: a definition should appear in one `#tipbox`. The new handler moves the title into `data-tip` and shows `#tipbox`; the existing handler also matches that same `[data-tip]` element and shows `#tip`. Both boxes remain visible with identical text and different positions/sizes, so the older, higher-z-index box overlaps the new one.
- Evidence: Chromium on a synthetic demo map reported `tipbox` display `block`, `tip.hidden == false`, and identical text in both. Their rendered rectangles were 300 by 230 px and 320 by 220 px, overlapping at roughly x452–772/y324–554. The same generic probe on `901a277` reported one visible tooltip (`tip`), while head reported two (`tipbox`, `tip`). After a wheel event, base reported none visible; head still showed `tipbox`, since only the older handler implements wheel/scroll dismissal. This is a confirmed regression as well as an unmet single-box criterion.
- Requested fix: coordinate or consolidate the handlers so a defined term is served by one tooltip, retaining the existing notes for other controls. Preserve wheel/scroll dismissal for the active box. Add a browser regression asserting exactly one visible definition box on hover/focus and none after dismissal, rather than checking only that `#tipbox` opens.

### Verification and limits

- Independent detached snapshot at the exact target; implementation tree unchanged apart from this review entry.
- `uv sync --locked --offline` and `make check` passed: lint, format, types; 1,068 tests passed, 22 deselected, 94.68% coverage. Three existing multiprocessing fork warnings. `make validation-check` passed, 58 tests. `git diff --check 901a277..9f2b9c5` passed.
- Additional Chromium probes passed for full-limit default selection and an address-hash run overriding the configured opening view. Both public Los Altos configs load with `local=False` and bike/10 defaults; resetting only their MapStart field gives exact equality with parsed base settings. Unshipped decay-curve metadata safely falls back to generic text. The requested reason-wording changes and shipped-curve explanation tests passed in the suite.
- Privacy exclusions: `tests/test_env_file.py` ignored; the 21 earlier companion-private-YAML parameter cases plus `test_a_site_export_leaves_the_crash_layers_out` deselected. No `.env`, `*.local.yaml`, repository data/output, private source files or real records read. Browser probes used made-up demo outputs in temporary folders.
- Default-speed/route-choice behavior and the settled rule-bar wording decision were not re-reported. Base/head snapshots and probe artifacts removed after the verdict.

## Handoff, round 2

- MD1 fixed in `04d7da0`: the added `#tipbox`, its CSS and its handlers are removed, so defined terms use the page's existing `#tip` box (hover, focus, scroll and wheel dismissal unchanged). The expected-trips text from `b53f65b` is kept.
- Regression test: `test_a_map_opens_on_the_studys_view_and_explains_expected_trips` now counts visible `[role="tooltip"]` boxes after hovering the term (must be 1), then checks the box hides on a wheel event and on mouseout. Against `9f2b9c5`'s `map.html` it fails with `data-err="2 tips shown"`; at `04d7da0` it passes.
- Verification: `make check` at `04d7da0`, 1092 passed.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| MD1 | P2 | yes | `report/map.html` tooltip handlers | fixed | `04d7da0`; the browser test above |

## Review, round 2

- Loop: `map-defaults-1`, round 2, Standard tier.
- Target: `9f2b9c5..04d7da0` (`04d7da0ef16df3154a652f41f8d1beed234e8b6c`); handoff read from `fd11773`.
- Verdict: **accepted at `04d7da0`**. MD1 resolved; no new findings.
- The duplicate tooltip DOM/CSS/listeners are removed. Defined terms now use the existing `#tip` implementation alongside other control notes; the expected-trips explanation is retained. This implements the requested single-box behavior by consolidation.
- Identical synthetic Chromium probes on base and head: base showed two boxes on hover/focus and left `tipbox` after wheel/scroll; head showed only `tip` on hover/focus and none after wheel/scroll. Non-term control notes still showed one box and dismissed on mouseout. Titles moved into `data-tip` as intended. The updated expected-trips/default-view regression failed on base and passed on head.
- Independent detached snapshot checks: `uv sync --locked --offline` and `make check` passed (lint, format, types; 1,068 tests passed, 22 deselected, 94.68% coverage). Three existing multiprocessing fork warnings. `git diff --check 9f2b9c5..04d7da0` passed. Validation checks not repeated for this HTML/browser-test-only fix; round 1 passed 58 validation tests.
- Privacy exclusions applied from the start: `tests/test_env_file.py` ignored; the 21 earlier companion-private-YAML parameter cases plus `test_a_site_export_leaves_the_crash_layers_out` deselected. No `.env`, `*.local.yaml`, repository data/output, private source files or real records read. Browser probes used temporary made-up demo outputs only.
- Round-1 conclusions for config defaults, hash precedence, full-limit selection and reason wording remain valid; their implementation is unchanged. Implementer tree unchanged apart from this review entry. Base/head snapshots and probe artifacts removed after the verdict. Acceptance authorizes no commit, push or merge.
