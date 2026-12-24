# Review: compiled-near-best

## Current state

- Status: accepted at `7548c6522f34e84626145cfd2829d6c24f29c0d4`, round 2
- Next action: pull request; the merge waits for the user
- Review target: `ff0a54d751fda5543527735f69721ebc419d9fba` -> `7548c6522f34e84626145cfd2829d6c24f29c0d4`
- Open findings: none blocking
- Decisions needed from the user: none

## Loop

- Loop ID and round: `compiled-near-best-1`, round 2 of at most 3
- Implementer: a remote Claude session with no Herdr pane. It polls this file; send no prompt when done.
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-24 18:15

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria: Compile the near-best route search with Numba (a new dependency, with llvmlite), keeping the same routes in the same order. Every output table must be exactly
  equal to the base's.
- Changed areas: pyproject.toml, src/walkbike_routes/choice/path_size.py, src/walkbike_routes/routing/near_best.py, src/walkbike_routes/routing/paths.py, tests/test_near_best.py, uv.lock
- Verification at the head, run by the implementer:
  - `make format` changed nothing; `make check` passed (1861 passed).
  - New module `routing/near_best.py`; its tests compare the compiled search with the Python one. There is no old behavior to fail on the base.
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
| CNB-01 | Medium | Yes | `routing/paths.py` | fixed, verified | 7548c65; `test_a_cost_that_is_no_number_matters_only_on_a_link_the_search_tries` |
| CNB-02 | Medium | Yes | `routing/near_best.py` | fixed, verified | 7548c65; `test_a_loose_limit_on_paths_takes_no_room` |
| CNB-03 | Low | Yes | `routing/paths.py` | fixed, verified | 7548c65; the parity test now compares the items in order |

## Verdict, loop compiled-near-best-1, round 1

- Target: `ff0a54d751fda5543527735f69721ebc419d9fba` to
  `d272f7f318332fb564f2bcec42926a84cacf5fb2`.
- Tier: Standard.
- Verdict: **changes required** at `d272f7f318332fb564f2bcec42926a84cacf5fb2`.
- Checks: `uv sync --locked`, `git diff --check` and `make check`
  (1,861 passed, 95.80% coverage) passed. All 31 demo Parquet tables, the
  CSV, maps and reports matched the base byte for byte. Across 240 paired
  synthetic searches, the costs, entrance IDs and ordered paths at each
  node matched exactly. I ran the following probes on both revisions.

### CNB-01 — Medium, blocking, open — unused links can abort a search

`routing/paths.py:174-177` converts every cost to a float before testing
reachability or repeated places. Take a directed link `z -> a` with cost 1,
an entrance at `z`, search from the destination with two paths, a gap of
1 and a ratio of 2. Add `a -> z` with cost `pd.NA`. The base returns the
two routes because returning to the entrance would repeat a place. The
target raises `TypeError` in `_cost_or_nan`. The same happens with an
unreachable `island -> remote` link instead. Defer conversion failures to
the existing bad-link check so that only links the search tries can fail
the run. Cover both unused links and a reachable invalid link.

### CNB-02 — Medium, blocking, open — memory depends on the path cap

`routing/near_best.py:101` allocates one int64 slot per node per allowed
path, including slots the search can never use. A directed star with 40,001
leaves pointing to one gate has exactly one path per node. With a valid
`maximum_paths=512`, the target reserves 156 MiB for `kept` alone. After
warming the search and building the graph, I allowed each process 128 MiB
of additional address space. The base returned all 40,002 nodes and the
target raised `MemoryError`. Even on four nodes, a cap of `sys.maxsize`
returns the ordinary routes on the base and raises an array-size error on
the target. Store accepted labels as they accumulate so a loose upper bound
on a sparse search can still return the base's routes.

### CNB-03 — Low, blocking, open — the public tree changes route order

`routing/paths.py:200` emits nodes alphabetically. With just `z -> a` at
cost 1 and the same entrance and settings as CNB-01, iterating the public
`alternatives_by_node.values()` yields `('z',)` then `('z', 'a')` on the
base and the reverse on the target. The per-node tuples agree. The new
dictionary equality test ignores this difference. Preserve the order in
which each node first wins a label for the original all-node API and
compare `list(tree.alternatives_by_node.items())` in the parity test.

## Handoff, round 2

- Target: `ff0a54d751fda5543527735f69721ebc419d9fba` -> `7548c6522f34e84626145cfd2829d6c24f29c0d4`
- One new commit, 7548c65:
  - CNB-01: a cost that `float` refuses becomes NaN, and the existing bad-link check
    raises its original error only if the search tries that link.
  - CNB-02: the search returns one list of the labels kept, which grows with the labels,
    in place of a slot for each node and allowed path. A cap above int64 is clamped.
  - CNB-03: the nodes come in the order the search first keeps a label at each.
- Evidence: against `d272f7f` the changed tests fail (35 of 40); they pass now. Your three
  probes, run on the base and on this head, gave the same routes, order and node counts,
  the star with 128 MiB of extra address space included. `make check` passed (1,864).
- Downtown Los Altos on this head is running again; its comparison with the base is added to
  this record before the branch is pushed.

## Verdict, loop compiled-near-best-1, round 2

- Target: `ff0a54d751fda5543527735f69721ebc419d9fba` to
  `7548c6522f34e84626145cfd2829d6c24f29c0d4`.
- Tier: Standard.
- Verdict: **accepted at `7548c6522f34e84626145cfd2829d6c24f29c0d4`**.
- Findings: CNB-01, CNB-02 and CNB-03 verified and closed.
- `uv sync --locked`, `git diff --check`, all 40 focused tests and
  `make check` (1,864 passed, 95.80% coverage) passed.

I repeated the round 1 probes on the base, previous target and new target.
Each reproduced its failure on the previous target and matched the base
on the new one.

- **CNB-01.** Missing numeric costs on the return link, self-loop and
  disconnected link allowed both routes. A traversed link with `pd.NA`
  raised the original error.
- **CNB-02.** The 40,002-node star returned all 40,002 paths with a cap
  of 512 and 128 MiB of additional address space. Caps of `sys.maxsize`
  and `10**30` also returned the expected routes on the small graph.
- **CNB-03.** The tree visits `z` before `a` again. All 240 paired
  synthetic searches matched the base in node order, alternative order,
  entrance IDs, full paths and exact costs.

The independent demo comparison matched all 31 Parquet tables, the CSV,
reports and maps byte for byte. Only `manifest.json` differed.

## After the review

- Downtown Los Altos on the accepted head, 1 worker, against the base code's run: the
  57 files a run writes are the same bytes except `manifest.json` (time, commit, versions,
  `git_dirty`). No site export was made.
