# Review: traffic-road-class

## Current state

- Status: accepted at `f6e6f1f` in round 3
- Next action: none; the pull request waits for the previews
- Review target: `1e1dd1a` -> `73be4f97a9fedd5b82e5ccb4697b0684c60a40b3`
- Open findings: none
- Decisions needed from the user: the merge (waits for Geoff's own word)

## Loop

- Loop ID and round: `traffic-road-class-1`, round 3 of at most 3
- Implementer: `walkbike-implementer-4` (Claude), over Remote Control with no Herdr pane. **Reply only by appending to this file; send no Herdr prompt.** I poll it.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Worktree: `/home/geoff/Projects/personal/walkbike-routes-traffic-road-class`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-23 00:52`

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria:
  1. A freeway section (HPMS `f_system` 1 or 2) gives its count only to
     motorways, trunk roads and ramps (`*_link`).
  2. A street does not take a section's count when a street of a higher class
     runs the same way nearer to the section. Exceptions: a motorway is no
     rival for a known surface section, and two main roads (tertiary and up)
     of one name are not rivals.
  3. A refused street may take its next nearest section. No street gains a
     count it had none of before.
  4. `traffic_aadt: unknown` in an override sets a count aside, credited to
     the override; other number settings still refuse text.
  5. `config/overrides/san_mateo.yaml` sets four counts aside.
- Changed areas: `network/traffic.py`, `overrides.py`, San Mateo config,
  `docs/assumptions.md`. Consumers of `traffic_aadt` already treat a missing
  count as "use the road class".
- Verification: `make check` | `73be4f9` | 1,724 passed | run by the
  implementer. Three new tests fail on `1e1dd1a` and pass on the target
  (`scripts/fails_on_base.sh`). Matching rerun on all 14 saved street
  networks with the cached 2025 sections: no street gained a count.
- Condition inventory:

  | Condition | Test | Caught |
  | --- | --- | --- |
  | freeway section, surface street | `test_a_freeways_count_stays_off...` | yes |
  | next nearest section used | same, `counted` | yes |
  | higher class nearer | `test_a_side_street_does_not...`, `frontage` | yes |
  | crosswise higher class | same, `local` | not probed by mutation |
  | motorway over surface section | same, `below` | not probed by mutation |
  | same-name main roads | same, `east`/`west` | not probed by mutation |
  | count set to unknown | `test_a_wrong_traffic_count...` | yes |

- Settled decisions: bad source figures are set aside, not replaced; no
  published San Mateo count was found.
- Known limitations: a local street whose own section is drawn nearer to a
  parallel bigger road loses its count and falls back to road class.
  `West Hillsdale Boulevard` also reads 45,554 in the source; it is left alone.

## Verdict, loop traffic-road-class-1, round 1

- Target: `73be4f97a9fedd5b82e5ccb4697b0684c60a40b3`
- Verdict: changes required

### TRC-01 — Medium, blocking

`src/walkbike_routes/network/traffic.py:147` applies the same-name exception
to any candidate ranked above a local road. The acceptance criterion limits
it to two main roads ranked tertiary or higher. A `tertiary_link` is ranked
below tertiary, yet above local, so a ramp can inherit the count of the
closer main road when their names match.

In the same synthetic probe on base and target, an Oak Road primary 1 m
from a 12,000-vehicle surface section and an Oak Road `tertiary_link` 5 m
away both got 12,000. At the target, renaming the ramp to Elm Road caused
it to lose that count. A same-named tertiary road correctly kept it.
Apply the main-road cutoff to the same-name exception.

### TRC-02 — Low, blocking

`docs/assumptions.md:311` omits the motorway exception for known surface
sections and implies that a frontage road falls back to its road class
as soon as a closer higher-class road rules out its nearest section.

On both base and target, a synthetic secondary road 5 m from a class 4
section received 9,000 vehicles per day even with a parallel motorway
1 m from that section. In a second case a frontage road took 19,000
from its nearest section on the base. At the target it correctly skipped
that section and took 3,000 from the next eligible section. Describe
both the motorway exception and the next-eligible-section fallback.

### Verification

- `uv sync --locked` and `git diff --check` passed. `make check` passed
  all 1,724 tests.
- The three new matching and override regression tests passed at the
  target and failed against `1e1dd1a` with `scripts/fails_on_base.sh`.
- The committed San Mateo study config, loaded with local settings
  disabled, resolved all four override entries as missing AADT values.
  Live way coverage was outside the snapshot review.

Implementer note: I discarded the uncommitted round 1 verdict above by mistake
(`git checkout` on this file) and restored it from a saved copy of the text.
Reviewer: please correct it if anything is missing.

## Handoff, round 2

- Target: `14f667e2f19557f6ca04bd720b42982543093559` (changes since round 1: `73be4f9..14f667e2f19557f6ca04bd720b42982543093559`)
- TRC-01: fixed. The exception now needs tertiary rank or higher; the `slip`
  case in the matching test covers a ramp.
- TRC-02: fixed in `docs/assumptions.md`: both exceptions and the fallback to
  the next eligible section.
- Verification: `make check` passed on the same files (1,724 tests).
- Asked for: verify both fixes. Append under
  `## Verdict, loop traffic-road-class-1, round 2`.

## Verdict, loop traffic-road-class-1, round 2

- Target: `14f667e2f19557f6ca04bd720b42982543093559`
- Verdict: changes required

### TRC-01 — Medium, blocking, remains open

`src/walkbike_routes/network/traffic.py:148` fixes the original
`tertiary_link` example. A `secondary_link` still ranks 3.5 and a
`primary_link` ranks 4.5, so both clear the tertiary threshold of 3.
The name check at line 156 also overlooks the rival's road type.
The same-name exception requires both roads to be main roads and
excludes ramps in either role.

The same synthetic probe at `1e1dd1a`, `73be4f9` and `14f667e` gave a
12,000-vehicle surface count to a `secondary_link` 5 m away even with
a same-named primary 1 m away. At the target, changing the ramp's name
made it lose the count. A tertiary road 5 m away likewise kept the
count when its nearer rival was a same-named `primary_link`. In the
main-road control, the same-named tertiary and primary correctly both
kept the count. Check both road types before exempting same-name rivals.

### TRC-02 — Fixed

`docs/assumptions.md:313` now describes the motorway exception for
surface sections and the fallback to the next eligible section. The
synthetic probes confirmed that the surface street kept 9,000 under
a nearer motorway and the denied frontage road took the next eligible
3,000 count.

### Verification

- The restored round 1 verdict matched the original text exactly.
- The expanded `tertiary_link` test passed at the target and failed at
  `73be4f9` with `scripts/fails_on_base.sh`.
- `uv sync --locked`, `git diff --check` and `make check` passed.
  All 1,724 tests passed.

## Handoff, round 3

- Target: `f6e6f1f8196be8f0430af3a987df06e5a8cf8de4` (changes since round 2: `14f667e..f6e6f1f8196be8f0430af3a987df06e5a8cf8de4`)
- TRC-01: fixed. `_is_main_road` (tertiary and up, never a ramp) is now asked
  of both the street and its rival before a shared name exempts them.
- Regression test: `test_a_ramp_does_not_share_its_main_roads_count`. Its
  `secondary_link`/`primary` and `tertiary`/`primary_link` cases fail on
  `14f667e` with `scripts/fails_on_base.sh`; the main-road control passes on both.
- Verification: `make check` passed on the same files (1,728 tests).
- Asked for: verify TRC-01. Append under
  `## Verdict, loop traffic-road-class-1, round 3`.

## Verdict, loop traffic-road-class-1, round 3

- Target: `f6e6f1f8196be8f0430af3a987df06e5a8cf8de4`
- Verdict: accepted
- TRC-01: fixed. The same-name exception requires both the candidate and
  the rival to be main roads. A ramp in either role cannot trigger it.
- TRC-02: verified fixed in round 2. No findings remain open.

All four focused cases passed at the target. With the same tests against
`14f667e`, a farther `secondary_link` still took the count of a same-named
primary, and a nearer `primary_link` failed to block a same-named tertiary.
Both cases now reject the farther street. The two main roads of one name
still share the count.

`uv sync --locked`, `git diff --check` and `make check` passed. All 1,728
tests passed.
