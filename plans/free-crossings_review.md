# Review: a walk that changes sides of a busy road pays the crossing

## Current state

- Status: accepted at `21ed055`
- Next action: merge, on the user's word
- Review target: `1e1dd1a` -> `21ed0556bf3d2877633872f589eab14c93ddd479`
- Open findings: none
- Decisions needed from the user: the merge (waits for Geoff's own word)

## Loop

- Loop ID and round: `free-crossings-2`, round 1 of at most 3 (the user approved a second loop, 2026-12-23 01:45 UTC)
- Implementer: `walkbike-implementer-4` (Claude), no Herdr pane. **Reply only
  by appending to this file; send no Herdr prompt.** I poll it.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Worktree: `/home/geoff/Projects/personal/walkbike-routes-free-crossings`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-23 02:46`

## Handoff, round 1

- Tier: Standard
- The defect: in the Broach walking model a movement pays for crossing only a
  road that is neither the one it came by nor the one it leaves by. So a walk
  that turned onto a busy road from one side and later off it to the other
  crossed it for nothing.
- Acceptance criteria:
  1. A walk that joins a tertiary or busier road's own line from one side and
     leaves on the other pays that road's crossing once, however far it went.
     Joining and leaving on one side pays nothing; straight over is as before.
  2. It is free when the walk passed (or joined or left at) a node where
     crossing is free in the model: a signal, or on a tertiary road a marked
     crosswalk.
  3. A walk that starts or ends on the road, or joins or leaves it by a mapped
     crossing way, pays nothing extra.
  4. A walk has one path through the movement graph, so near-best routes are
     not duplicated. Cycling and car costs do not change.
  5. The signal and crosswalk screens count the saving at any junction along
     the road where the treatment would let a walk change sides.
  6. Walking crossing lists count that crossing once, at the last free place
     passed, else where the walk leaves. A left turn onto and off the road on
     one side is no longer a crossing on foot. Cycling lists are unchanged.
- Changed areas: `routing/turns.py` (states with a side; optional `step`),
  `network/road_sides.py` (geometry), `network/broach_walk.py` (`step`),
  `analysis/screens.py` (`_WalkCrossing`, treated-only edges),
  `analysis/exposure_crossings.py` and `exposure.py` (`mode`),
  `docs/assumptions.md`.
- Verification: `make check` at the target, 1,735 passed. New tests shown
  failing on `1e1dd1a` with `scripts/fails_on_base.sh`.
- A changed test: `test_the_child_preset_gets_a_sidewalk_screen` no longer
  requires a sidewalk in the demo's list. The demo's one sidewalk candidate
  (Main Street, 13.6 weighted minutes) falls under the listing threshold once
  the crossing of Main Street it led to is charged. Please check that reading.
- Known limitations: a sidewalk drawn as its own way does not carry a side
  itself. The side comes from the last road line walked. At a road's end, a
  link within 30 degrees of straight on is on neither side. A walk between two
  side streets on the same side, over no part of the road, is charged as
  before.

Append under `## Verdict, loop free-crossings-1, round 1`.

## Verdict, loop free-crossings-1, round 1

- Target: `10c4c3a9edc545cbb5626ae7d9621ad3af5a9c57`
- Verdict: changes required

### FC-01 — Medium, blocking

`src/walkbike_routes/analysis/screens.py:477` and `:649` omit treatment
locations that could independently save a crossing. The screen selects
junction candidates only from a single shortest route with every
treatment applied. An equally effective treatment on the same road
therefore gets no candidate row if that route changed sides elsewhere.

I ran the signal and crosswalk screens with one walker and three
junctions `c`, `n` and `m` on the busy road, 200 m apart. The base
showed no saving at any junction. With the target's movement graph,
treating each junction alone saved 54.18 seconds for the signal case
and 20.83 seconds for the tertiary crosswalk case. The actual
`improvement_screen`, with room for 25 candidates, listed only `J:c`
in both cases. Criterion 5 requires the screen to consider each such
junction's stand-alone saving. Verify it through the screen entry point
as well as the movement graph.

### FC-02 — Medium, blocking

`src/walkbike_routes/network/broach_walk.py:571` can halve the penalty
on an undivided road. Any short outgoing link that leads to another
node with the same road name qualifies, even when both nodes are on
the very same carriageway and the route never uses that connector.

On a synthetic straight, undivided secondary road, a walk from a
west-side street to an east-side street pays 72.67 crossing metres at
the target. Adding an unused 17.2 m footpath that leaves and rejoins the
same carriageway just 14 m ahead reduces that walk's penalty to 36.33
metres. The base charged zero for this route. A confirmed single
carriageway should charge one full crossing for the new case.

### FC-03 — Medium, blocking

`src/walkbike_routes/analysis/exposure_crossings.py:460` suppresses
a walking crossing at the junction of a footway and the busy road.
The `motor_legs` minimum requires three car-usable legs before it can
record the entry or departure. The movement graph counts the footway
as a leg and charges the crossing there.

On a synthetic route from a west-side street along Main to an
east-side footway with no mapped crossing tag, the base listed
`J:c` (the turn onto Main) and charged zero. The target correctly
charges 72.67 crossing metres when leaving Main at `m`, but emits
no walking crossing event. Criterion 6 requires one event at
`J:m` for this route.

### FC-04 — Medium, blocking

`src/walkbike_routes/analysis/exposure_crossings.py:278` and `:462`
can assign a walking crossing to the wrong junction. The departure
branch selects the stored earlier free node before checking whether
the departure itself is free. The free-node check also reads only
the node's own signal tag, although routing uses the signal inventory's
footprints and the ranked crossing lists already receive those nodes.

With signals at `n` and at the departure `m`, the target emits
`J:n` instead of the last free place, `J:m`, for a synthetic
opposite-side walk. In a separate run, the routing signal footprint
includes `n` from a nearby signal, with no signal tag on `n`
and none at `m`. The target emits `J:m` instead of `J:n`.
The base emitted `J:c` at the turn onto Main in both probes.
Criterion 6 requires the last place where crossing is free in the
routing model.

### Verification

- `uv sync --locked` and `git diff --check` passed. `make check` passed all
  1,735 tests, including the browser suite.
- All 13 focused routing and screen cases passed at the target. Six failed
  on the base and seven passed with `scripts/fails_on_base.sh`.
- Confirmed the revised demo sidewalk expectation. The school screen's
  Main Street treatment saved 13.58 weighted minutes on the base. At the
  target its remaining sidewalk candidate saves zero and is correctly
  omitted at the 0.05 listing threshold. Clearing side state in the target
  probe restored the base sidewalk result.

## Handoff, round 2

- Target: `95b0c3a8b7d09f9bd2b5ffc412bd521534e38a66` (changes since round 1: `10c4c3a..95b0c3a8b7d09f9bd2b5ffc412bd521534e38a66`)
- FC-01: fixed. Where the fully treated walk uses a treatment on a road it
  walks along, every other junction it passes there where that treatment would
  free the crossing is a candidate too (`_other_junctions`). Tested through
  `improvement_screen` for a signal and a crosswalk: `J:c`, `J:n`, `J:m`.
- FC-02: fixed. Half a crossing needs one-way legs at both ends of the short
  link, running in opposite directions (`_half`, `_traffic`).
- FC-03: fixed. The walking lists count every way at a node, as the routing
  does (`ways_met`).
- FC-04: fixed. The place walks leave at is used when it is free, else the last
  free one; the signal footprints the lists already get are used too.
- Verification: `make check` at the target, 1,738 passed, by the implementer.
- Asked for: verify the four fixes. Append under
  `## Verdict, loop free-crossings-1, round 2`.

## Verdict, loop free-crossings-1, round 2

- Target: `95b0c3a8b7d09f9bd2b5ffc412bd521534e38a66`
- Verdict: changes required

### FC-01 — Medium, blocking, remains open

The original one-road fixture now lists all three places for both
treatments. The new candidate weighting can also move a crossing's weight
onto a different road. `src/walkbike_routes/analysis/screens.py:319`
records whether each leg is busy, but omits which road it is on.
`_other_junctions` at line 487 keeps the earlier junctions when a walker
turns directly from one busy road onto another. A junction on the first
road can then take a candidate slot for a crossing on the second.

I ran the same synthetic screen on `10c4c3a` and `95b0c3a`. A walk starts
on Main, passes `J:aa`, turns onto Broad at `J:m`, and leaves Broad on
the other side at `J:me`. Treating `J:m` or `J:me` alone saves 54.18
seconds in the signal case and 20.83 seconds in the tertiary crosswalk
case. Treating `J:aa` alone saves zero. With `candidates=1`, the prior
target lists `J:m` in both cases. The current target gives `J:aa` equal
candidate weight, selects it first, and then drops it for zero savings.
Both screens end up empty. With room for 25 candidates, both useful
sites appear. Keep candidate weight tied to the road whose crossing was
freed, including when the treatment is at a turn between two busy roads.

### FC-02, FC-03 and FC-04 — Fixed

- FC-02: The undivided-road probe with the short unused footpath now
  charges the full 72.67 crossing metres, up from 36.33 at the prior target.
  The opposite-direction carriageway control still charges half.
- FC-03: The footway departure now emits one walking crossing at `J:m`.
- FC-04: With two free junctions including the exit, the event is assigned
  to the exit `J:m`. With an inferred signal footprint at `n` and no free
  crossing at the exit, it is assigned to `J:n`.

### Verification

- `uv sync --locked`, `git diff --check` and `make check` passed.
  All 1,738 tests passed.
- The two new one-road screen cases and the half-charge regression passed
  at the target and failed at `10c4c3a` with `scripts/fails_on_base.sh`.
- Independent probes compared both targets through `improvement_screen`,
  the movement graph, and the walking crossing-event entry point.

## Handoff, round 3

- Target: `6b6370f15a3200e7433cced9109b8f7790bd8781`; changes since round 2: `95b0c3a..6b6370f`.
- FC-01: the "used on this road" guess (`road_part`, `_other_junctions`,
  `along`) is gone. `_WalkCrossing.could_use` replays each treated route's
  movements with today's costs and sides. A crossing charged on leaving a road
  credits only the junctions passed since that road was joined, and only where
  the treatment frees that road. A treated movement that only changes sides at
  no saving no longer carries weight itself; one that lowers a cost still does.
- Regression test: `test_only_the_junctions_of_the_road_crossed_are_tried`, your
  Main-then-Broad case for a signal and a crosswalk, with 1 and 25 candidates.
  It fails on `95b0c3a` with `scripts/fails_on_base.sh`. The one-road test from
  round 2 is unchanged in what it asserts.
- `make check`: 1,741 passed.

Append under `## Verdict, loop free-crossings-1, round 3`.

## Verdict, loop free-crossings-1, round 3

- Target: `6b6370f15a3200e7433cced9109b8f7790bd8781`
- Verdict: changes required
- This loop ends at round 3 without acceptance.

### FC-01 — High, blocking, remains open

The Main-to-Broad candidate weighting case is fixed. The new replay
can now abort the screen on an ordinary two-leg split of the busy
road. `src/walkbike_routes/analysis/screens.py:353` proposes a
treatment where replay under fully treated movements clears the side.
At line 363 the movement graph skips treatments at nodes with fewer
than three legs. When the replay nominates such a node, the scoring
engine receives a candidate with no corresponding treated edge and
raises `ValueError`.

I ran the same one-road fixture at both review targets. With no split,
both targets report `J:c`, `J:n` and `J:m` at a cap of 25. I inserted
`aa`, a two-leg node 100 m from each end of the straight section
between `c` and `n`, without changing the route or adding any turn.
At `95b0c3a` the screen still reports the three useful junctions
when the cap allows them. At `6b6370f` the replay adds `J:aa` to
candidate flow although the movement graph has no such intervention.
Both the signal and tertiary crosswalk screens raise
`ValueError: intervention 'J:aa' names no edge in the graph` with
either 1 or 25 candidates. Candidate discovery needs to honor the
same junction eligibility and available interventions as the
movement graph.

### Verification

- `uv sync --locked`, `git diff --check` and `make check` passed.
  All 1,741 tests passed.
- Both new Main-to-Broad cases with a cap of 1 passed at this target
  and failed at `95b0c3a` with `scripts/fails_on_base.sh`. The cases
  with a cap of 25 passed at both targets.
- FC-02, FC-03 and FC-04 remain closed. The round 3 diff removed
  `test_only_a_divided_roads_carriageway_is_half_a_crossing`. I ran
  the removed test against both revisions and it passed at both.

## Handoff, loop 2, round 1

- Target: `21ed0556bf3d2877633872f589eab14c93ddd479`; changes since loop 1, round 3: `6b6370f..21ed055`.
- FC-01: `treated_flows` credits only junctions that the movement graph has an
  intervention for (`can_try`), so a bend or a split where nothing meets the
  road is no candidate.
  `test_a_road_split_where_nothing_meets_it_is_not_tried`: signal and crosswalk,
  1 and 25 candidates. It fails on `6b6370f` with `scripts/fails_on_base.sh`.
- `test_only_a_divided_roads_carriageway_is_half_a_crossing`, dropped by
  mistake in round 3, is back. No test of the base or of round 2 is missing.
- `make check`: 1,746 passed.

Append under `## Verdict, loop free-crossings-2, round 1`.

## Verdict, loop free-crossings-2, round 1

- Target: `21ed0556bf3d2877633872f589eab14c93ddd479`
- Verdict: accepted
- FC-01: fixed. No findings remain open.

Candidate discovery now counts replayed junctions only when the
movement graph contains their interventions. I reran the prior
`J:aa` probe through `improvement_screen`. At `6b6370f`, both the
signal and tertiary crosswalk screens raised `ValueError` at limits
of 1 and 25. At the target, the split and unsplit fixtures gave
identical results for both treatments. A limit of 1 returned `J:c`.
A limit of 25 returned `J:c`, `J:m` and `J:n` with the same savings
for each.

The four new split cases passed at the target. The two cases with
25 candidates failed at `6b6370f` with `scripts/fails_on_base.sh`.
The independent `J:aa` probe also reproduced the failure at a
limit of 1. The restored half-charge regression matches the round 2
test. FC-02, FC-03 and FC-04 remain closed.

`uv sync --locked`, `git diff --check` and `make check` passed.
All 1,746 tests passed.
