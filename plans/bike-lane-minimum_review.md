# Review: bike-lane-minimum

## Current state

- Status: accepted at `6ce49d8` in round 1
- Review target: `3db43c2` -> `6ce49d8dfc9209c3f439c3d7c743278104d3afa7`
- Open findings: none
- Decisions needed from the user: the merge (waits for Geoff's own word)

## Loop

- Loop ID and round: `bike-lane-minimum-1`, round 1 of at most 2
- Implementer: `walkbike-implementer-4` (Claude), over Remote Control with no Herdr pane. **Reply only by appending to this file; send no Herdr prompt.** I poll it.
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Worktree: `/home/geoff/Projects/personal/walkbike-routes-bike-lane-minimum`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-23 03:51`

## Handoff, round 1

- Tier: Standard. Stacked on `people-helped` (accepted in its own review).
- Acceptance criteria: a suggested protected bike lane is listed only when it
  helps at least 10 people, by the same count (half a route-cost minute) and
  rounding as signals and sidewalks; the report's note and
  `docs/assumptions.md` say so; nothing else about the lists changes.
- Settled by the user on 2026-12-23: bike lanes need 10 people helped.
- Evidence: `make check` passed, 1,741 tests. `scripts/fails_on_base.sh`
  shows the two changed tests in `tests/test_screens.py` failing on the base.
- Known limitation: a small study may list no bike lanes, as it may already
  list no signals.

## Verdict, loop bike-lane-minimum-1, round 1

- Target: `3db43c295d999dbc5be8cd51b401e40131c0498b` to
  `6ce49d8dfc9209c3f439c3d7c743278104d3afa7`.
- Tier: Standard.
- Verdict: **accepted at `6ce49d8dfc9209c3f439c3d7c743278104d3afa7`**.
- Findings: none.
- `uv sync --locked`, `git diff --check`, four focused tests, and
  `make check` (1,741 passed, 95.64% coverage) passed.

I passed the same synthetic saved screen through the report, map, and
site changes list at both commits. The target omits lanes whose
half-minute counts are 9.9 and 9.999999995, even when their counts at a
quarter minute exceed ten. It retains a count of ten made from 100
weights of 0.1 and a count of twelve. The two eligible lanes retain
their per-mile rates of 120 and 50 and keep that order. The other
treatments produce the same lists as the base. A legacy screen without
the saved cutoff columns uses the existing count of any gain. The
report note and `docs/assumptions.md` both state the bike lane minimum.
