# Review: area-default

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `116a5f7` -> `07c959c`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `area-default-1`, round 1 of at most 3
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
