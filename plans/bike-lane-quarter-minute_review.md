# Review: bike-lane-quarter-minute

## Current state

- Status: complete, accepted at `d80ce0e`
- Next action: joins pull request 217 if the user says yes
- Review target: `a5919f864f643fef889482c7d910d81dc9212e87` -> `d80ce0e52f802668a9c391d34a063050e46d7352` (branch `bike-lane-quarter-minute`)
- Open findings: none
- Decisions needed from the user: whether to make this change at all; it joins pull request
  217 only if they say yes

## Loop

- Loop ID and round: `bike-lane-quarter-minute-1`, round 1 of at most 3
- Implementer: `walkbike-implementer-4` (Claude), no Herdr pane: write the verdict in this
  file, which is polled; no prompt back is needed
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-23 06:06

## Handoff, round 1

- Tier: Standard (a minimum changes)
- Base: the head of pull request 217 (`signal-quarter-minute`: its slice accepted at
  `ddd911a`, then its review record). The target is the tree 217 would have with this added.
- Intended behavior and acceptance criteria: a protected bike lane counts as helping the people
  it saves at least a quarter of a route-cost minute, like signals and marked crosswalks; only
  sidewalks keep half a minute. Both minimums of 10 people are unchanged. Every help text and doc that
  states the minimums agrees. Saved runs are listed the new way without routing.
- Changed areas: `screens.HELPED_MINUTES_BY_KIND`, read by `people_helped`. Words:
  `text.LOWER_BAR` (renamed from `CROSSING_BAR`), `map.html` twice, `docs/assumptions.md`,
  `docs/site-export.md`, `docs/methods/barriers.md` and its packaged copy.
- Verification: `make check` on this tree, 1,775 passed; both tests below fail on the base
  (`scripts/fails_on_base.sh`).
- Condition inventory:

  | Condition | Test | Caught |
  | --- | --- | --- |
  | bike lanes use a quarter minute, sidewalks half | `test_all_but_sidewalks_help_at_a_quarter_minute_and_ten_split_people_are_ten` | yes |
  | the words are checked with the table of minimums | `test_the_words_match_the_minimum_for_each_kind` | yes |

- Settled decisions: a quarter minute for signals and crosswalks, half for sidewalks.
- Known limitations: a lane too short to save a quarter minute still does not count, however busy;
  that is intended.

## Verdict, loop bike-lane-quarter-minute-1, round 1

- Target: `d80ce0e52f802668a9c391d34a063050e46d7352`
- Verdict: accepted
- Findings: none.

On the same synthetic saved screens, the base omitted a protected
bike lane because its half-minute count was six across two destinations.
The target lists it with 24 people helped by at least a quarter minute
in the report table, map data and site export. A second lane with eight
people helped at the quarter-minute threshold is omitted. The controls
used half-minute counts for sidewalks, quarter-minute counts for
signals and marked crosswalks, and the anyone-helped fallback for old
screens without threshold columns. The report and map help and the
documentation use the same treatment minimums.

`uv sync --locked` and `git diff --check` passed. The single
`nice -n 10 make check TEST_WORKERS=2` run passed all 1,775 tests.
