# Review: scipy-screens

## Current state

- Status: accepted at `532da540b8b55202962c177124a531085bc4796f`, round 2
- Next action: pull request; the merge waits for the user
- Review target: `ff0a54d751fda5543527735f69721ebc419d9fba` -> `532da540b8b55202962c177124a531085bc4796f`
- Open findings: none blocking
- Decisions needed from the user: none

## Loop

- Loop ID and round: `scipy-screens-1`, round 2 of at most 3
- Implementer: a remote Claude session with no Herdr pane. It polls this file; send no prompt when done.
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-24 18:09

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria: Use SciPy's compiled Dijkstra for the improvement screens' costs-only searches, with the same costs as NetworkX. Every output table must be exactly
  equal to the base's.
- Changed areas: src/walkbike_routes/analysis/interventions.py, src/walkbike_routes/analysis/screens.py, src/walkbike_routes/routing/cost_search.py, tests/test_cost_search.py
- Verification at the head, run by the implementer:
  - `make format` changed nothing; `make check` passed (1842 passed).
  - New module `routing/cost_search.py`; its tests compare the costs with NetworkX's. There is no old behavior to fail on the base.
  - Downtown Los Altos on this branch alone (1 worker), against the base code's run of
    2026-12-24: the 57 files a run writes are the same bytes except `manifest.json`, which
    differs in the time written, the commit, `git_dirty` (the earlier run's checkout had
    edited configs) and, where added, the Numba version. This run made no site export, so
    the `site/` and `.render-cache/` files were not compared for this branch.
  - All the speed-up branches combined (not this one alone): Los Altos and Sunnyvale
    schools exports matched the base's too, apart from `manifest.json` and the
    `.render-cache` folder names and first-line hashes, which depend on it.
- Settled decisions: exact equality is the requirement; `--jobs` stays 3 by default.
- Known limitations: timings were taken on the combined branches only.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| SS-01 | High | Yes | `routing/cost_search.py`, `analysis/interventions.py` | fixed, verified | b48ec88; `test_a_screen_keeps_the_two_costs_of_an_undirected_views_link`, and undirected views in the parity test |

## Verdict, loop scipy-screens-1, round 1

- Target: `ff0a54d751fda5543527735f69721ebc419d9fba` to
  `b23dfe1907022169e72d2b958cd9fbe671cfb390`.
- Tier: Standard.
- Verdict: **changes required** at `b23dfe1907022169e72d2b958cd9fbe671cfb390`.
- Checks: `uv sync --locked`, `git diff --check`, and `make check`
  (1,842 passed, 95.76% coverage) passed. All 31 demo Parquet tables,
  the summary CSV, maps, and reports matched the base byte for byte.
  Paired probes matched exactly on 200 screen tables and 50 local search
  decisions across 100 synthetic graphs.

### SS-01 — High, blocking, open

`routing/cost_search.py:32-35` and `analysis/interventions.py:232-254`.
An undirected NetworkX view can expose a different cost from each end of
a street. The baseline reads the adjacency from the destination. The
compiled search copies the first edge's cost to both directions. This
violates exact table equality even for an intervention changing zero links.

I ran the same probe on both revisions. Add `home -> school` at 60 and
`school -> home` at 120 to an `nx.DiGraph`, both with physical edge ID
`block`. Pass `road.to_undirected(as_view=True)` to
`generalized_cost_reduction_screen` with destination `school`, origin
`home` of weight 10, 60 cost units per minute, and `{"unchanged": []}`.
The base returns zero people benefiting and zero minutes saved. The target
reports 10 benefiting and 10 weighted minutes saved. Reversing the two
costs and halving the cost of `block` gives five weighted minutes saved
on the base and zero on the target. Preserve each direction's attributes
when building the cost arrays, and cover the empty intervention in a test.

## Handoff, round 2

- Target: `ff0a54d751fda5543527735f69721ebc419d9fba` -> `532da540b8b55202962c177124a531085bc4796f`
- Two new commits:
  - b48ec88 (SS-01): the search now holds its links as the adjacency gives them, an
    undirected graph's once from each end with that end's attributes. The screens build
    their costs in that order.
  - 532da54, found by the implementer: the compiled search needs every cost up front, so a
    cost that is no number, or a refused treatment, stopped a screen even on a link no
    route reaches. Such a link is now refused, with its original error, only where the
    search reaches its start, as on the base. If several are bad, the one nearest the
    destination is named.
- Evidence: your probe gives 0.0 and 5.0 minutes on the base and on this head. The new
  screen tests pass on the base's code and fail on the commit before each fix. `make check`
  passed (1,856).
- Known limitation: `_check_near` in `analysis/screens.py` still reads `generalized_cost_s`
  of every link with `float`. Only the study's own graphs reach it, whose costs are numbers.
- Downtown Los Altos on this head is running again; its comparison with the base is added to
  this record before the branch is pushed.

## Verdict, loop scipy-screens-1, round 2

- Target: `ff0a54d751fda5543527735f69721ebc419d9fba` to
  `532da540b8b55202962c177124a531085bc4796f`.
- Tier: Standard.
- Verdict: **accepted at `532da540b8b55202962c177124a531085bc4796f`**.
- Findings: SS-01 verified and closed. No open findings.
- `uv sync --locked`, `git diff --check`, 42 focused tests, and
  `make check` (1,856 passed, 95.80% coverage) passed.

I repeated the same probes on the base, round 1, the first fix and this
target. The undirected view now matches the base at zero weighted minutes
saved for an empty intervention and five for the half-cost treatment.
Round 1 returned ten and zero. With the first fix alone, disconnected
invalid costs still raised. This target matches the base for all four
invalid cases on disconnected, reachable and newly connected links,
including the error types and messages.

All 300 screen tables across 150 synthetic graphs and 50 local search
decisions on directed graphs matched the base exactly. The demo's 31
Parquet tables, CSV, maps and reports matched byte for byte. Only
`manifest.json` differed.

## After the review

- Downtown Los Altos on the accepted head, 1 worker, against the base code's run: the
  57 files a run writes are the same bytes except `manifest.json` (time, commit, versions,
  `git_dirty`). No site export was made.
