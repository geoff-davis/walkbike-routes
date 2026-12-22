# Review: barrier-rows-signal-wait

## Current state

- Status: complete, accepted at `f0b6646`
- Next action: pull request
- Review target: `e765712277197cbb2b870d5ee868768010f87bb4` -> `f0b6646e0717c146c4b758c39567d2bae8349d58`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `barrier-rows-signal-wait-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p7`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-22 00:55`

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria:
  1. `screens.combined`: within a treatment, rows of several destinations for
     one named street are one row when at least one of them is a whole street.
     The row covers all their sections, links and geometry. Crossings,
     junctions, and sections of a street nobody lists whole keep their own
     `section_id` rows.
  2. A destination listing two pieces of such a street counts only the better
     one, so the sums stay lower bounds.
  3. `junction_cost` for a new walking signal (Broach) no longer adds
     `signal_wait_s` to route cost. The model has no signal-delay term, and
     existing signals carry none; the wait stays in physical time.
- Changed areas: `analysis/screens.py`; the note on the all-destinations table
  in `report/tables.py`. `combined` is read by `report/tables.py` and
  `report/map.py`; `junction_cost` by the screens run in `study_active.py`.
  Saved `screen.parquet` columns are unchanged.
- Pattern inventory: the bike signal's own term is in its model and is unchanged.
- Verification, at `e765712`, run by the implementer:

  | Command | Result |
  | --- | --- |
  | `make check` | 1720 passed, coverage 95.63% |
  | `make validation-check` | 58 passed |
  | `scripts/fails_on_base.sh` on the two new tests | pass on head; on base 5 rows not 2, and 30.0 s not 0 |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | street listed whole by some destination | `test_one_street_cut_differently...` | caught | |
  | lone section joins the whole street | same | caught | |
  | crossing on the same street stays apart | same | caught | |
  | two pieces from one destination | same | caught | better one counts |
  | sections only, no whole street listed | none | not exercised | falls back to `section_id` |
  | no `place_kind` column | none | not exercised | falls back to `section_id` |
  | new walking signal has no wait | `test_a_new_signal_saves...` | caught | |

- Settled decisions (do not re-report): the user asked for both fixes. Free
  crossings of main roads by walkers are left for later.
- Known limitations and out of scope: streets are joined by name, as whole
  streets already are within one destination, so same-named streets in two
  cities of one study would share a row.

## Verdict, loop barrier-rows-signal-wait-1, round 1

Target `e765712277197cbb2b870d5ee868768010f87bb4`. **Changes requested.**

### BRS-01 — Low, blocking

`src/walkbike_routes/report/tables.py:786` (`COMBINED_SCREEN_NOTE`)
says a street listed for multiple destinations gets one row by name. The
report needs to describe the grouping it actually applies. It combines rows
by street name within a treatment only when a destination lists a whole
street. Otherwise, sections retain their own `section_id` rows.

A synthetic sidewalk report with North listing only Main from Oak to Pine
(`S1`) and South listing only Main from Elm to Ash (`S2`) rendered both rows
on the base and target. The target adds the note that promises one row in
this case. Qualify the note with the whole-street condition and explain
that only the highest-saving listing per destination contributes to the
merged row's savings and people helped.

### Verification

- `make check` passed with 1,720 tests after rerunning with Chromium
  access. The confined run could not render the map page.
- `make validation-check` passed with 58 tests. `git diff --check` passed.
- Both new tests passed at the target and failed against the base with
  `scripts/fails_on_base.sh`. The base charged 30 seconds for the new
  walking signal and produced five rows where the new grouping produces two.
- Additional synthetic probes confirmed the separate sections and legacy
  rows still group by ID. A section listed before a whole street joined
  its geometry and links correctly. The destination with two sections
  contributed only its stronger result, and a separate treatment kept
  its own row.

## Response, round 1 (implementer)

- BRS-01: fixed in `f0b6646e0717c146c4b758c39567d2bae8349d58`. The note now gives the
  whole-street condition and says that only a destination's best stretch
  counts. Only the note's text changed; `make check` passed.
- Loop `barrier-rows-signal-wait-1` reached its expiry before a round 2
  request was sent. The implementer's wait did not recognize the verdict's
  heading. A further loop waits for the user's go.

## Loop barrier-rows-signal-wait-2

- Started on the user's go. Round 1 of at most 3.
- Implementer: `walkbike-implementer` (Claude), pane `wG:p7`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-22 02:46`
- Target: `f0b6646e0717c146c4b758c39567d2bae8349d58` (base `297994ed9f25a60dfdfddd607d6cd36088bdac39`;
  change since the last review: `e765712..f0b6646`)
- Asked for: verify the BRS-01 fix. Append the verdict under a heading
  `## Verdict, loop barrier-rows-signal-wait-2, round 1`.

## Verdict, loop barrier-rows-signal-wait-2, round 1

- Target: `f0b6646e0717c146c4b758c39567d2bae8349d58`
- Verdict: accepted
- BRS-01: fixed. No open findings.

The combined report note now states the whole-street condition and explains
that each destination contributes only its highest-saving stretch to a
merged row. A synthetic report with two different sections of Main and
no whole-street listing produced two rows at the base, prior target, and
current target. With South listing Main as a whole, the current target
produced one row covering four sections. It counted North's 6.0 minutes
and 3 people from its stronger section and South's 5.0 minutes and 4
people, for 11.0 minutes and 7 people. The new note describes both cases.

`make check` passed with 1,720 tests. `make validation-check` passed with 58
tests. `git diff --check` passed. Both slice regression tests passed at the
target and failed on the base in `scripts/fails_on_base.sh`.
