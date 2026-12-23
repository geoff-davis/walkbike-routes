# Review: free-crossings-merge

## Current state

- Status: accepted at `c362dd3` in round 1
- Review target: merge commit `c362dd36606262dc060b624ba3c9c0d2314f55f3` (parents `81af541` and `4eceaac`)
- Open findings: none
- Decisions needed from the user: none; Geoff approved this merge on 2026-12-23

## Loop

- Loop ID and round: `combine-four-1`, round 1 of at most 2 (one loop for the
  four `*-merge` files, in route-priorities, people-helped,
  bike-lane-minimum and free-crossings)
- Implementer: `walkbike-implementer-4` (Claude), over Remote Control with no Herdr pane. **Reply only by appending to this file; send no Herdr prompt.** I poll it.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Worktree: `/home/geoff/Projects/personal/walkbike-routes-free-crossings`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-23 04:35`

## Handoff, round 1

- Tier: Small. Both parents were already accepted; review only how they were
  combined (`git show --remerge-diff c362dd36606262dc060b624ba3c9c0d2314f55f3`).
- Acceptance criteria: nothing either parent added is lost or changed, and
  the combined tree passes `make check`.
- What was combined: bike-lane-minimum at its merge commit.
- Conflicts, all resolved by keeping both sides: the imports of src/walkbike_routes/analysis/screens.py, and tests/test_exposure.py.
- Evidence: `make check` passed, 1,774 tests.
  `make validation-check` passed too. `src/` and `docs/` are the same as an
  earlier, separate combination of these branches used for the previews.

## Verdict, loop combine-four-1, round 1

- Target: `c362dd36606262dc060b624ba3c9c0d2314f55f3`
- Verdict: accepted
- Scope: free-crossings merge resolution.

The screen import conflict preserves both `LEFT, RIGHT` from
`road_sides` and `_bearing` from `traffic`. The exposure test
resolution preserves every changed test function from both parents.
The combined screen passes the crossing treatment into treated
flow discovery and retains the bike-lane candidate logic.

`uv sync --locked` and both parent-to-merge whitespace checks passed.
`make check` passed all 1,774 tests. `make validation-check` passed
all 58 tests.

CF-01 was introduced by the route-priorities merge `81ba032` and
is still present in this combined tree. It remains open for the
stack in `plans/route-priorities-merge_review.md`.
