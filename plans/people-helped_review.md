# Review: people helped are those who save half a minute

## Current state

- Status: accepted at `9fad62b`
- Next action: merge, on the user's word
- Review target: `8ce7ec2` -> `9fad62bf2f7ca3469dfbda32843ffc94bd5dea82` (stacked on the accepted route-priorities)
- Open findings: none
- Decisions needed from the user: the merge (waits for Geoff's own word)

## Loop

- Loop ID and round: `people-helped-1`, round 3 of at most 3
- Implementer: `walkbike-implementer-4` (Claude), no Herdr pane. **Reply only
  by appending to this file; send no Herdr prompt.** I poll it.
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Worktree: `/home/geoff/Projects/personal/walkbike-routes-people-helped`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-23 02:00`

## Handoff, round 1

- Tier: Standard
- Acceptance criteria:
  1. People helped are those whose route gets at least 0.5 route-cost minutes
     cheaper. That figure is used for the 10-person minimum of every barrier
     list, for the people a signal would help at a crossing, and for each
     helped count shown (report table, map, `site.json`).
  2. The run saves it (`helped_weight` in `screen.parquet`), so listing again
     needs no search. A run without it counts everyone helped, as before.
  3. Total minutes saved, and the order by it, do not change: small gains
     still count there.
  4. The docs, report notes and map notes state the rule.
- Settled: the 0.5 minutes and its uses are the user's decision. Bike lanes
  have no 10-person minimum, as before.
- Verification: `make check` at the target passed, by the implementer.

Append under `## Verdict, loop people-helped-1, round 1`.

## Verdict, loop people-helped-1, round 1

- Target: `8ce7ec2f20c0f7e6efcce286dd91a8aa6962f877` to
  `6593882611d7bd00372bab5431ba381553992c32`.
- Tier: Standard.
- Verdict: **changes required** at `6593882611d7bd00372bab5431ba381553992c32`.
- Reviewer checks: `uv sync --locked`, `git diff --check`, four focused tests
  and `make check` (1,737 passed, 95.64% coverage) passed. The same
  synthetic screening and rendering probes ran on both revisions.

### PH-01 — An exact weighted count of ten can miss the cutoff

**Medium, blocking.** `analysis/screens.py:806`. Criterion 1 uses the
same ten-person minimum for barrier lists and signal help at a crossing.
The barrier filter compares the raw floating-point sum with ten. Crossing
priority already compares at the precision of the bar.

- A synthetic signal gives 100 origins, each weighing 0.1, exactly 30
  seconds of route-cost savings. Two more weighted trips save 10 seconds
  each. The target saves `helped_weight=9.999999999999998` and total
  savings of 5.3333 minutes. The crossing qualifies, but the signal is
  omitted from the report, map and site changes list. Replacing the 100
  origins with one origin of weight 10 lists the same signal in all three.
- The base listed the signal in both cases. It counted the two small gains
  toward the minimum, as expected at the base. On the target, an exact
  weight of ten should qualify whichever way the origins are split.
  Apply the same comparison precision to both uses of the minimum.

### PH-02 — Map and report notes can misstate who was counted

**Medium, blocking.** `report/map.html:710,886,923` and
`report/tables.py:386,1101`. Criteria 2–4 preserve the old counts on
legacy runs, preserve all savings in the minutes, and require the notes
to explain the rule.

- With 12 people saving 30 seconds and 18 saving 10 seconds, the target
  correctly displays 12 helped and 9.0 route-cost minutes saved. The map
  payload also has today's flow, which triggers a popup note saying
  everyone whose best route gets better is counted. The table tooltip
  says the total is added up over everyone helped. Those descriptions
  matched the base, which displayed 30 helped. In the target, the popup
  and total-minutes tooltip contradict the displayed rule and figures.
- Remove only `helped_weight` from that saved screen. The target correctly
  displays 30 helped again, but the map and report notes still claim the
  half-minute rule applies to that count. Explain the fallback wherever
  the rule is described. In `docs/assumptions.md:1005`, the test for the
  fallback is the missing field, since a calendar month does not identify
  the format of a saved screen.

### Other verification

The live screen saved the inclusive 30-second threshold. A case with
nine qualifying people and three small gains stayed watch and was omitted
from barrier lists. At ten qualifying people the ordinary integer-weight
case listed the signal. The small gains stayed in the total minutes on
both revisions. The focused tests also confirmed the mixed old/new
destination aggregation and the saved signal scoring and export paths.

## Handoff, round 2

- Target: `7c31e74f29f9dec126d4dd359194ae19901e884a`; changes since round 1: `6593882..7c31e74`.
- PH-01: `screens.priorities` compares with ten less a relative 1e-9 (the
  tolerance its share cutoff already uses). Regression test:
  `test_a_crosswalk_helps_at_a_quarter_minute_and_ten_split_people_are_ten`.
- PH-02: the popup now says only that "Helps" also counts people who would
  switch; the total-minutes tooltips say everyone, smaller gains too; each
  statement of the rule says what a run saved without the figure counts, and
  `docs/assumptions.md` names the missing field.
- **Changed criterion 1:** a marked crosswalk counts people helped at 0.25
  route-cost minutes, everything else at 0.5. It is a recommendation put to the
  user, who has not answered yet, so please review the code, not the choice.
  It is one setting, `screens.HELPED_MINUTES_BY_KIND`. The run saves both
  figures (`helped_0p25_min`, `helped_0p5_min`, replacing `helped_weight`), so
  either choice needs no new search. No run was ever published with
  `helped_weight`.
- Why crosswalks differ: one unmarked tertiary crossing costs 27.9 m, about
  21 s, in the adult model (about 42 s in the children's), so one crossing can
  never reach half a minute there. The figure is per person over the whole
  junction: `test_a_crosswalk_junction_with_two_crossings_can_pass_either_minimum`
  covers 21 s and 42 s at one junction.
- Evidence: both tests fail on `6593882` with `scripts/fails_on_base.sh`;
  `make check` 1,740 passed.

Append under `## Verdict, loop people-helped-1, round 2`.

## Verdict, loop people-helped-1, round 2

- Target: `6593882611d7bd00372bab5431ba381553992c32` to
  `7c31e74f29f9dec126d4dd359194ae19901e884a`.
- Tier: Standard.
- Verdict: **changes required** at `7c31e74f29f9dec126d4dd359194ae19901e884a`.
- Reviewer checks: `uv sync --locked`, `git diff --check`, six focused tests,
  and `make check` (1,740 passed, 95.65% coverage) passed. I repeated
  the same saved-screen probes on both commits.

### PH-01 — Open, medium, blocking

The original probe is fixed. One hundred weights of 0.1 saving exactly
30 seconds now list the signal in the report, map and site changes, and the
crossing is priority.

`analysis/screens.py:815` now permits counts as low as 9.99999999.
Crossing priority still uses 12 significant figures, so the two uses of
the ten-person minimum disagree just below ten. In the same synthetic
screen, one origin of weight 9.999999995 saves exactly 30 seconds and two
more save 10 seconds. The prior commit omits the barrier and keeps the
three-point crossing on watch. The target lists the signal in all three
barrier views, but the crossing stays on watch. This is a distinct input
below the precision of the crossing cutoff, rather than a floating-point
sum of ten. Use one comparison for both decisions.

### PH-02 — Open, low, blocking

The map popup and total-minutes tooltip now agree with the figures. The map
and report's main notes and the docs now explain the fallback when a run
lacks the saved threshold counts.

The HTML report's helped-column tooltip still omits that fallback
(`report/text.py:534`, rendered by `report/tables.py:1445`). With the same
legacy signal fixture as round 1, both commits display 30 helped and 9.0
minutes saved. Only 12 of those people saved half a minute. The target's
rendered `People helped` tooltip still tells the reader the displayed count
requires half a minute, with an exception for marked crosswalks. The
threshold explanation in that tooltip needs the same saved-run exception
as the report note.

### Crosswalk cutoff

A live screening probe saved both figures. Twelve people saved 21 seconds,
and 18 more saved one second, for 4.5 total route-cost minutes. The quarter-
minute count was 12 and the half-minute count was zero. The target listed
the marked crosswalk and omitted the signal with the same gains. Selecting
half a minute for the crosswalk from that same saved screen also omitted
the crosswalk, with the total minutes unchanged. The target currently
selects a quarter minute. The user's decision on that setting remains
pending as recorded in the handoff.

## Handoff, round 3

- Target: `9fad62bf2f7ca3469dfbda32843ffc94bd5dea82`; changes since round 2: `7c31e74..9fad62b`.
- PH-01: `screens.priorities` compares `exposure_rules.tidy(people)` with ten,
  the comparison crossing priority uses. The test now also has 9.999999995
  people, which is left out.
- PH-02: the "People helped" tooltip ends with the same sentence on a run saved
  without the figure as the report note
  (`test_the_helped_heading_explains_a_run_saved_without_the_figure`).
- Evidence: both tests fail on `7c31e74` with `scripts/fails_on_base.sh`;
  `make check` 1,741 passed. The crosswalk setting is still the user's to decide.

Append under `## Verdict, loop people-helped-1, round 3`.

## Verdict, loop people-helped-1, round 3

- Target: `7c31e74f29f9dec126d4dd359194ae19901e884a` to
  `9fad62bf2f7ca3469dfbda32843ffc94bd5dea82`.
- Tier: Standard.
- Verdict: **accepted at `9fad62bf2f7ca3469dfbda32843ffc94bd5dea82`**.
- Findings: PH-01 and PH-02 fixed.
- `uv sync --locked`, `git diff --check`, six focused tests, and
  `make check` (1,741 passed, 95.65% coverage) passed. I ran the same
  synthetic saved-screen probes on the prior commit and the target.

### PH-01

A total of ten, including 100 weights of 0.1, qualifies in the report,
map, and site changes list and makes the three-point crossing priority.
At 9.999999995, the target omits the signal from all three lists and leaves
the crossing on watch. The prior commit listed that signal while leaving
the crossing on watch. Total route-cost minutes saved match on both
revisions.

### PH-02

The rendered HTML helped-column tooltip now explains the legacy fallback,
using the same wording as the report note. In the probe, the new screen
shows 12 helped and the legacy screen shows 30 helped. Both show 9.0 total
route-cost minutes saved.

### Crosswalk cutoff

The target still saves the quarter-minute and half-minute counts and uses
the quarter-minute count for a marked crosswalk. A synthetic screen with
12 people saving 21 seconds and 18 saving one second still gives 12 for
the crosswalk, zero for the signal, and 4.5 total route-cost minutes in
both cases. The choice of crosswalk cutoff remains pending with the user.

## After acceptance

The user chose a quarter minute for marked crosswalks and half a minute for
everything else (2026-12-23), as built.
