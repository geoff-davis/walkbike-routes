# Review: schools-area-from-destinations

## Current state

- Status: complete, accepted at `8810bed`
- Next action: none
- Review target: `7d6b519` -> `8810bed` (accepted, round 1)
- Open findings: none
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

## Review, round 1

- Loop: `schools-area-from-destinations-1`, round 1, Small tier.
- Target: `7d6b519..8810bed` (`8810bedf66a40e550e7615b26b574594f8134eac`); handoff read from `e8ee794`.
- Verdict: **accepted at `8810bed`**. No findings.
- The public config loads with `local=False`: its area is exactly `source: destinations` plus `buffer_m: 1000`, with no `place` or `boundary_file`. Replacing only that area block with the base block makes the parsed YAML identical to base; all destinations, grouping, presets and other settings are unchanged. The new comment describes destination areas and the routing margin without retaining the old study-area description.
- Synthetic destination-area assembly passed for all 11 schools, substituting a made-up polygon for external limiting outlines while exercising the real fallback buffering for other destinations. No boundary or private layer file was opened. The settled 1 km margin was not re-reported.
- Independent detached snapshot: `uv sync --locked` passed (the offline cache was incomplete, so locked dependencies were downloaded). `make check` passed: lint, format, types; 1,060 tests passed, 21 deselected, 94.63% coverage. Three existing multiprocessing fork warnings. `git diff --check 7d6b519..8810bed` passed. Validation checks not repeated for this config-only change.
- Privacy exclusions: `tests/test_env_file.py` ignored; the 21 parameterized config, forecast and recorded-crash cases that load companion private YAML files deselected. No `.env`, `*.local.yaml`, repository data/output, or real records read. The implementer's private full-run/home-count comparison was not independently inspected; acceptance covers the committed config and synthetic checks.
- Implementer tree unchanged apart from this review entry. Snapshot removed after the verdict. Acceptance authorizes no commit, push or merge.
