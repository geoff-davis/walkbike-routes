# Review: map-defaults

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `901a277` -> `9f2b9c5`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `map-defaults-1`, round 1 of at most 3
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
