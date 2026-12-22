# Review: traffic-road-class

## Current state

- Status: ready for reviewer
- Next action: reviewer, round 1
- Review target: `1e1dd1a` -> `73be4f97a9fedd5b82e5ccb4697b0684c60a40b3`
- Open findings: none yet
- Decisions needed from the user: the merge (waits for Geoff's own word)

## Loop

- Loop ID and round: `traffic-road-class-1`, round 1 of at most 3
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
