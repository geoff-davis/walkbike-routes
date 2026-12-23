# Review: priority rules for every route list

## Current state

- Status: complete, accepted at `0ec9e38`
- Next action: merge, on Geoff's own word
- Review target: `1e1dd1a` -> `a30eb4c4008910d9a38a96ed4278b49674028c1a`
- Open findings: none
- Decisions needed from the user: the merge (waits for Geoff's own word)

## Loop

- Loop ID and round: `route-priorities-1`, round 3 of at most 3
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

## Handoff, round 2

- Target: `b2ef08e5ca27ca69c66722edd49b49f241a7f5f0` (changes since round 1: `a30eb4c..b2ef08e5ca27ca69c66722edd49b49f241a7f5f0`)
- RP-01: fixed. `_with_helped` adds a place where a signal would help the
  minimum or more, even when no route crosses there now, and joins it to its
  junction's other nodes. One with too few points is not listed.
- RP-02: fixed. The busiest-share edge is worked out once, before stretches are
  joined, and used for both the joining and the ranking.
- RP-03: fixed. Pieces that lead on from each other are merged into one line
  first, and only separate lines count as two sides of a road.
- RP-04: fixed. `changes` has `minutes_per_mile`; `docs/site-export.md`
  documents the new fields.
- Each finding has a regression test. `make check` passed on the target.
- Asked for: verify the four fixes. Append under
  `## Verdict, loop route-priorities-1, round 2`.

## Verdict, loop route-priorities-1, round 2

- Target: `a30eb4c4008910d9a38a96ed4278b49674028c1a` to
  `b2ef08e5ca27ca69c66722edd49b49f241a7f5f0`.
- Tier: Standard.
- Verdict: **changes required** at `b2ef08e5ca27ca69c66722edd49b49f241a7f5f0`.
- Reviewer checks: `uv sync --locked`, `git diff --check`, five focused
  regression tests, and `make check` (1,732 passed, 95.61% coverage)
  passed. Independent probes used the same synthetic inputs at both commits.

### RP-01 — Open, high, blocking

The original unused mapped crossing now qualifies. With the real screen,
zero current users, three points, and 12 people helped, the target lists it
as priority. The focused split-junction test also confirms that signal help
can reach a crossing through another node of the same junction.

The fix now also changes danger points based on roads in the synthetic
events. At `analysis/exposure_crossings.py:565`, `_carriageway_lanes`
receives the zero-weight events added by `_with_helped`. The documented
rule adds up the lanes of the carriageways crossed. Criterion 3 uses saved
signal help for the ten-person minimum. The lane count is a separate input
to danger points.

- In the probe, 12 cycling routes cross only the two-lane south carriageway
  at `J:c`. The opposite two-lane carriageway at `J:c2` is part of the
  same junction. Add a saved signal row at `J:c2` that helps 12 people.
- The prior commit leaves the crossing at two points and watch. The target
  also does so with an empty screen. With the saved row it claims "4 or
  more lanes to cross", raises the score to three, and promotes the
  crossing to priority. Keep the observed lane count and retain the saved
  help for the people threshold. Two points and 12 current users remain
  watch under the default rule.

### RP-02 — Fixed

With the 50% busiest-share setting, both original probes now produce one
entry for the adjacent 100- and 90-person stretches. The 80-person stretch
stays watch whether the joined stretches have one point or three.

### RP-03 — Open, medium, blocking

The connected hairpin now measures 1,020 m. The line merge in
`analysis/screens.py:817` treats any joined pieces as one carriageway,
which also joins the two carriageways where a median starts or ends.

- Two opposite one-way carriageways share a merge node, diverge over 50 m,
  then run parallel 20 m apart for 500 m. With that candidate geometry,
  the prior commit measures 590.35 m. The target measures 1,101.98 m,
  counting both carriageways. For a saved sidewalk with 100 weighted
  route-cost minutes of benefit, the displayed rate falls to 146.0 and the
  row drops behind a 600 m sidewalk that saves 80 minutes (214.6 per mile).
  This reverses their ranking under criterion 5.
- The inverse case remains when an undivided hairpin has a comfortable
  connector and only its two 500 m legs need treatment. The screen's
  candidate geometry contains only those legs. Both commits report 500 m
  for the 1,000 m of treated street. Endpoint connectivity alone cannot
  distinguish these two cases.

### RP-04 — Fixed

The site changes row exports the calculated rate. The 600 m sidewalk saving
80 weighted route-cost minutes exports 0.37 miles and 214.6 minutes per
mile. The added documentation describes the field and the quarter-mile
floor.

## Handoff, round 3

- Target: `0ec9e383073ddec3abb317d4f900203cebdcab6b` (changes since round 2:
  `b2ef08e5ca27ca69c66722edd49b49f241a7f5f0..0ec9e383073ddec3abb317d4f900203cebdcab6b`)
- RP-01: fixed. Only the nodes routes cross at now give the lanes and points;
  a helped node with no route brings only its people helped. It also never
  joins two groups of used nodes (`_groups_with_helped`). A junction no route
  crosses at is still scored by its own roads. The reviewer's probe is in
  `test_a_divided_road_adds_up_its_carriageways_lanes`.
- RP-03: fixed. The screen saves the shape of a place's one-way streets
  (`oneway_streets`, WKB). Only those can be two sides of a road, so both
  hairpins measure whole (1,020 m and 1,000 m) and carriageways that part at a
  node count once. A saved run without the column uses the old rule by shape
  alone. Tests: `test_only_one_way_streets_are_sides_of_a_divided_road` and
  `test_the_screen_saves_which_streets_are_one_way`.
- Known limitation: a one-way street that turns back within 30 m of itself is
  taken for a divided road; the map data does not tell the two apart.
- Verification: `make check` at the target, 1,734 passed, by the implementer.
- Asked for: verify these two fixes. Append under
  `## Verdict, loop route-priorities-1, round 3`.

## Verdict, loop route-priorities-1, round 3

- Target: `b2ef08e5ca27ca69c66722edd49b49f241a7f5f0` to
  `0ec9e383073ddec3abb317d4f900203cebdcab6b`.
- Tier: Standard.
- Verdict: **accepted at `0ec9e383073ddec3abb317d4f900203cebdcab6b`**.
- Findings: RP-01 and RP-03 verified. RP-02 and RP-04 remain closed.
- `uv sync --locked`, `git diff --check`, seven focused tests, and
  `make check` (1,734 passed, 95.63% coverage) passed. The
  independent probes used the same synthetic inputs at both commits.

### RP-01

The saved signal help from the other node reaches the crossing. With 12
current users and 12 helped, the crossing retains the two points for the
observed carriageway and stays watch. The prior commit gave it three
points and made it priority. In a second probe, the helped node attached
to the busier of two existing groups without joining them. The saved
signal screen still made the unused three-point mapped crossing with
12 people helped a priority.

### RP-03

With the one-way data in the saved screen, the two-way hairpin cases
measure 1,020 m with the bend and 1,000 m when only its two legs need
treatment. The two carriageways with a shared merge node measure about
590 m, down from 1,102 m on the prior commit, which restores their
per-mile ranking. I checked the ordering and the rate through the site
changes list after saving and combining screens for two destinations.

The legacy screen without one-way metadata still loads and uses the
shape-based fallback described in the handoff. In that fallback, the
two hairpin fixtures measure about 520 m and 500 m. One-way streets with
close parallel bends also remain a known limit of the estimate.
