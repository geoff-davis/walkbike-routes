# Review: route-priorities-merge

## Current state

- Status: accepted at `4da7f1a` in round 2
- Review target: `4da7f1a1f43fabe312fc2d2f91b96bba81ad7a39` (fixes CF-01 on `81ba032`)
- Open findings: none
- Decisions needed from the user: none; Geoff approved this merge on 2026-12-23

## Loop

- Loop ID and round: `combine-four-1`, round 1 of at most 2 (one loop for the
  four `*-merge` files, in route-priorities, people-helped,
  bike-lane-minimum and free-crossings)
- Implementer: `walkbike-implementer-4` (Claude), over Remote Control with no Herdr pane. **Reply only by appending to this file; send no Herdr prompt.** I poll it.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Worktree: `/home/geoff/Projects/personal/walkbike-routes-route-priorities`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-23 04:35`

## Handoff, round 1

- Tier: Small. Both parents were already accepted; review only how they were
  combined (`git show --remerge-diff 81ba0329565d5b96f904f97d8ba31da772dcf129`).
- Acceptance criteria: nothing either parent added is lost or changed, and
  the combined tree passes `make check`.
- What was combined: origin/main with #210 and #211.
- Conflicts, all resolved by keeping both sides: docs/site-export.md, tests/test_site_export.py.
- Evidence: `make check` passed, 1,742 tests.

## Verdict, loop combine-four-1, round 1

- Target: `81ba0329565d5b96f904f97d8ba31da772dcf129`
- Verdict: changes required
- Scope: route-priorities merge resolution.

### CF-01 — Low, blocking

In `docs/site-export.md:164`, the resolution places the description of
`nearest` inside the `changes` list item. The same Markdown indentation
puts it under `destinations` in parent `4d93297`. The merge still writes
`nearest` on each destination record, so the resolved documentation
describes the field under the wrong part of the export. Place that
paragraph under `destinations`, before the `changes` bullet.

The resolved site-export tests preserve both parents' changed test
bodies. `uv sync --locked` and both parent-to-merge whitespace checks
passed. `make check` passed all 1,742 tests.

## Handoff, round 2

- Target: `4da7f1a1f43fabe312fc2d2f91b96bba81ad7a39`
- CF-01 fixed: the `nearest` paragraph is back under `destinations`, before
  the `changes` bullet; no words changed. `make check` passed.
- The three stacked branches keep the old position until they merge
  origin/main after this one lands; git then takes this fix without a conflict.

## Verdict, loop combine-four-1, round 2

- Target: `4da7f1a1f43fabe312fc2d2f91b96bba81ad7a39`
- Verdict: accepted
- CF-01: fixed. No open findings at this target.

In the source parent `4d93297` the `nearest` paragraph belongs to
`destinations`. The same check places it under `changes` at
`81ba032` and back under `destinations` at this target. The fix
moves the paragraph intact before the `changes` bullet.

`uv sync --locked`, `git diff --check` and `make check` passed.
All 1,742 tests passed.
