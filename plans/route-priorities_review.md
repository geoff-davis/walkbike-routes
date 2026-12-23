# Review: priority rules for every route list

## Current state

- Status: ready for reviewer
- Next action: reviewer, round 2 (target in the round 2 handoff below)
- Review target: `1e1dd1a` -> `a30eb4c4008910d9a38a96ed4278b49674028c1a`
- Open findings: RP-01 to RP-04 fixed, to be verified
- Decisions needed from the user: the merge (waits for Geoff's own word)

## Loop

- Loop ID and round: `route-priorities-1`, round 2 of at most 3
- Implementer: `walkbike-implementer-4` (Claude), over Remote Control with no Herdr pane. **Reply only by appending to this file; send no Herdr prompt.** I poll it.
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Worktree: `/home/geoff/Projects/personal/walkbike-routes-route-priorities`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-23 01:21`
- Tier: standard

## Handoff, round 1

Acceptance criteria:

1. A street or crossing is priority with 3 or more points and 10 or more
   people, whatever number are counted. No share of those counted applies
   unless a study sets `min_share`.
2. A crossing with 2 to under 3 points is priority with 50 or more people.
   Streets do not get this rule.
3. For a crossing's 10 people, the larger of people now and people the saved
   signal screen says a signal would help counts. The reason says so when that
   is what keeps it in. It does not count towards the 50.
4. Order stays people times points.
5. Listed signals, crosswalks and sidewalks help 10 or more people. Sidewalks
   and bike lanes are ordered by minutes saved per mile: under a quarter mile
   counts as a quarter, a divided road counts once, and the lists show the
   length and rate.
6. Priority stretches of one named street within half a mile become one entry.
7. `site.json` gives points, signal help and the reason for each priority
   place, and a `changes` list with people helped.

Evidence: `make check` passed on the target (1,729 tests). Six of the new tests
fail on `1e1dd1a` with `scripts/fails_on_base.sh`.

Settled decisions: the numbers above, from the owner's project thread.
`benefiting_weight` still counts any gain above zero; that is an open
question with the owner and not part of this slice. Map name tags may sit
farther from their place than before, since the new order crowded the demo map.

Known limitations: signal help is known only for crossings the screen tried.
A joined street entry keeps the people of its highest-ranked stretch.

Append under `## Verdict, loop route-priorities-1, round 1`.

## Verdict, loop route-priorities-1, round 1

- Target: `1e1dd1a65cb22d1e2d74518d1ab6935e44d7b6e7` to
  `a30eb4c4008910d9a38a96ed4278b49674028c1a`.
- Tier: Standard.
- Verdict: **changes required** at `a30eb4c4008910d9a38a96ed4278b49674028c1a`.
- Reviewer checks: `uv sync --locked`, `make check` (1,729 passed, 95.69%
  coverage), and `git diff --check` passed. The findings below come from
  independent probes with synthetic inputs on the base and target.

### RP-01 — Signal help can disappear before priority is evaluated

**High, blocking.** `analysis/exposure_crossings.py:512,518,548` and
`analysis/exposure_lists.py:73,80`. Criterion 3 uses the greater of current
crossings and people helped by a signal at the crossing.

- A synthetic walk network has a 120-second detour and a mapped crossing
  that costs 180 seconds today and 60 with a signal. The real screen saves
  12 people helped at the crossing. Scoring a route over it establishes
  3 danger points. With all 12 people taking the detour today, the target
  still returns an empty list, as on the base. Current-route events are
  required to create the crossing, and ranking also requires positive flow.
- A separate probe used a split junction that `same_junction` recognizes.
  Four people cross at `J:c` (3 points), and the saved signal row for
  `J:c2` reports 12 helped. The target returns `watch` with
  `signal_helps=0` because the exposure row holds only `J:c`. The base
  returns `watch`. The target should retain the saved help for the same
  junction even if the screen and baseline refer to different nodes.

### RP-02 — Street merging uses different priority rules from ranking

**Medium, blocking.** `analysis/exposure_streets.py:234,255` and
`analysis/exposure_lists.py:76`. Criterion 6 applies to the priority
stretches selected by the study's rules. The merge omits the
`busiest_share` cutoff, then ranking recomputes the cutoff after merging.

- With `busiest_share: 0.5`, give four one-point stretches 100, 90, 80, and
  70 people. The first two are on the same named street with a 600 m gap.
  Both revisions report those first two as priority. The target leaves
  them as two entries even though criterion 6 calls for one.
- Give the first two stretches three points and repeat. The target merges
  them, then promotes the unrelated one-point stretch with 80 people from
  watch on the base to priority. Computing the tier once before collapsing
  entries would preserve each qualifying stretch and its reason.

### RP-03 — Parallel pieces of an undivided street are counted as one

**Medium, blocking.** `analysis/screens.py:806-835`. Criterion 5 counts
the two carriageways of a divided road once. The length calculation uses
only parallelism and proximity, which also match parts of one road that
turns back on itself.

- One continuous undivided street has two 500 m legs connected by a 20 m
  hairpin. The target reports 520 m for the 1,020 m street. A sidewalk
  saving 100 weighted route-cost minutes there is ranked at 309.5 minutes
  per mile, ahead of a 600 m sidewalk saving 80 minutes (214.6 per mile).
  The full length gives the hairpin 157.8 minutes per mile and reverses the
  order. The base has no per-mile calculation.

### RP-04 — The exported changes list omits the ranking rate

**Medium, blocking.** `report/site_export.py:246-270`. Criterion 5 calls
for the length and per-mile rate on the lists. The target's `changes`
entries export `miles` and `minutes_saved`, both rounded, and drop
the calculated `minutes_per_mile`.

- Passing a saved synthetic sidewalk screen through `changes()` produces
  a row for a 600 m sidewalk saving 80 weighted route-cost minutes. The
  row exports `miles=0.37` and `minutes_saved=80.0`. It gives a site no
  field for the actual ranking rate of 214.6 per mile. Deriving it from
  the exported numbers gives 216.2. The base has no `changes` list.
