# Review: schools-area-from-destinations

## Current state

- Status: awaiting review, round 1
- Next action: reviewer
- Review target: `7d6b519` -> `8810bed`
- Open findings: none yet
- Decisions needed from the user: none

## Loop

- Loop ID and round: `schools-area-from-destinations-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-01 00:07`

## Handoff, round 1

- Tier: Small (one config value; no code, guard or contract changes)
- Follows #44 (`area.source: destinations`), part of issue #40.
- Intended behavior and acceptance criteria:
  - `config/los_altos_schools.yaml` takes its area from its destinations
    (`source: destinations`, `buffer_m: 1000`) in place of a named place
    with a 5 km buffer.
  - The config still loads and validates; no key that `destinations`
    refuses (`place`, `boundary_file`) is left in the `area` block.
  - The comment says what the area is, without naming a study area.
- Changed areas: `config/los_altos_schools.yaml` only.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `8810bed` | 1083 passed | implementer |
  | a full run of this config with its private local layers | `8810bed` | completed; every school counted the same homes as a run with the old area, and the ranked places matched apart from where some street segments are split | implementer |

- Settled decisions (do not re-report): a 1 km margin, the value
  `docs/adapting.md` suggests; the old area is not kept as a comment.
- Known limitations and out of scope: error messages in the download code
  still say "study area" (issue #40). Run outputs are private and are not
  part of this review.
