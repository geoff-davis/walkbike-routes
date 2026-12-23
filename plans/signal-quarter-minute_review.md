# Review: signal-quarter-minute

## Current state

- Status: complete, accepted at `ddd911a`
- Next action: merge, on the user's word
- Review target: `37ebb20db6d923911b22106ca6428443ce58101f` -> `ddd911ab01bf6d97cc75cc6fbc386628bb4f6654` (branch `signal-quarter-minute`)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `signal-quarter-minute-1`, round 1 of at most 3
- Implementer: `walkbike-implementer-4` (Claude), no Herdr pane: write the verdict in this
  file, which is polled; no prompt back is needed
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-23 05:57

## Handoff, round 1

- Tier: Standard (a minimum changes)
- Intended behavior and acceptance criteria: a signal, walking or cycling, counts as helping
  the people it saves at least a quarter of a route-cost minute, as a marked crosswalk already
  does; sidewalks and bike lanes keep half a minute. The minimum of 10 people is unchanged. Every
  help text and doc that states the minimums agrees. Runs already saved are listed the new
  way by `report` and `site-export`, without routing. No route, flow or saved screen changes.
- Changed areas: `screens.HELPED_MINUTES_BY_KIND`; its readers are `people_helped` (priority
  lists, site export, report tables, map) and `scoring._signal_helps` (the crossing minimum in
  the danger lists). Words: `text.CROSSING_BAR` (renamed from `CROSSWALK_BAR`), `map.html`
  twice, `docs/assumptions.md`, `docs/site-export.md`, `docs/methods/{barriers,risk}.md` and
  their packaged copies.
- Verification: `make check` on this tree, 1,775 passed; the four tests below fail on the base
  (`scripts/fails_on_base.sh`).
- Condition inventory:

  | Condition | Test | Caught | Note |
  | --- | --- | --- | --- |
  | signals use a quarter minute in the lists | `test_signals_and_crosswalks_help_at_a_quarter_minute_and_ten_split_people_are_ten` | yes | |
  | the danger lists' crossing minimum too | `test_a_signal_helps_those_it_saves_a_quarter_minute` | yes | |
  | the 23 s in the docs is the preset's, between the two minimums | `test_a_signal_on_a_middling_road_can_pass_its_minimum_in_the_adult_model` | yes | |
  | sidewalks keep half a minute | `test_people_helped_are_those_who_save_half_a_minute` | not a regression test | passes on both |

- Settled decisions: the user chose a quarter minute for signals and half for sidewalks and bike
  lanes.
- Known limitations: signals on roads under 10,000 vehicles a day save an adult rider about
  12 s and still do not count; that is intended. A short bike lane has a similar ceiling, set by its
  length; out of scope here.

## Verdict, loop signal-quarter-minute-1, round 1

- Target: `ddd911ab01bf6d97cc75cc6fbc386628bb4f6654`
- Verdict: accepted
- Findings: none.

I compared the base and target with the same synthetic saved walking
and cycling screens. A signal that helped 12 people by a quarter minute
and 3 by half a minute was unlisted at the base. At the target, both
modes listed it with 24 people helped across two destinations in the
report table, map data and site export. At each destination, the
crossing scoring input used 12. A second signal with eight people
helped across the destinations remained below the listing minimum.
The controls used the half-minute counts for sidewalk and bike lane,
the quarter-minute count for crosswalk, and the anyone-helped
fallback for screens without threshold columns. The help text and
the documentation use the same minimums.

`uv sync --locked` and `git diff --check` passed.
The single `nice -n 10 make check TEST_WORKERS=2` run passed all 1,775
tests.
