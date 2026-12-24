# Review: compact-networks

## Current state

- Status: accepted at `e0c211ad96a29b0d9a018f52b43ba78f28519526`, round 3
- Next action: pull request; the merge waits for the user
- Review target: `ddd7ce676f825149392f4b5846611d88387c9170` -> `e0c211ad96a29b0d9a018f52b43ba78f28519526`
- Open findings: none blocking
- Decisions needed from the user: none

## Loop

- Loop ID and round: `compact-networks-1`, round 3 of at most 3, asked again of a second reviewer
- Implementer: a remote Claude session with no Herdr pane. It polls this file; send no prompt when done.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
  without a verdict: its service showed "This content can't be shown", a cybersecurity safety notice.
  The user approved this one further request.
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-24 19:43

## Handoff, round 1

- What the change is: a speed-up of the walking and cycling route calculations in this
  open-source city planning tool. It stores the street network's links in NumPy arrays and
  changes no results.
- Tier: Standard
- Base: `ddd7ce676f825149392f4b5846611d88387c9170` is `origin/main`, which now holds the speed-ups this branch builds on
  (#222, #224 and #225) and #223. Main was merged in without conflicts, and what the branch
  adds is unchanged by it.
- Intended behavior and acceptance criteria: read each network's links once, as arrays, and
  share the attributes of links that are alike, for less time and memory. Every output
  table must be exactly equal to the base's.
- Changed areas: `routing/links.py` and `routing/link_loops.py` (new), `cost_search.py`,
  `routes.py`, `turns.py`, `local.py`; `analysis/interventions.py`, `analysis/screens.py`;
  `choice/path_size.py`; `network/broach.py`, `network/broach_walk.py`; tests.
- Carried over from the other reviews: links come from each end of an undirected graph, and
  a cost that is no number is refused only on a link the search tries.
- Verification at the head, run by the implementer:
  - `make check` passed (1941 tests).
  - The new tests compare costs, routes, ties and totals with NetworkX's.
  - Downtown Los Altos on `27687ec`, the head before main was merged in, 1 worker, against the base code's run: the 57 files a
    run writes are the same bytes except `manifest.json` (time, commit, versions,
    `git_dirty`). That run made no site export; before the fixes the branch's export matched
    the base's too, apart from `manifest.json` and the `.render-cache` names that depend on it.
- Settled decisions: exact equality is the requirement; `--jobs` stays 3 by default.
- Known limitations: the study's own graphs must not change once their links are read
  (`links_of` keeps them).

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| CNET-03, absent cost | Medium | Yes | `analysis/screens.py` | fixed, verified | e0c211a; `test_flows_read_an_absent_treated_cost_as_networkx_does` |
| CNET-01 | High | Yes | `routing/turns.py` | fixed, verified | 3e6a93f; `test_a_junction_with_no_point_turns_nobody`, `test_a_heading_from_a_missing_point_is_unknown` |
| CNET-02 | High | Yes | `routing/link_loops.py` | fixed, verified | 3e6a93f; `test_an_empty_path_among_others_is_measured_as_alone` |
| CNET-03 | Medium | Yes | `analysis/screens.py` | fixed, verified | 3e6a93f; `test_flows_refuse_a_cost_that_is_no_number_only_on_a_link_the_search_tries` |

## Verdict, loop compact-networks-1, round 1

- Target: `ddd7ce676f825149392f4b5846611d88387c9170` -> `e13748e4ed0df7e0853c01f6701e41cba9c3e05c`
- Verdict: changes required
- All three findings below reproduced on the same synthetic inputs on the
  base and target. CNET-01 changes a row written by the study. CNET-02 and
  CNET-03 affect the routing and screening functions directly.

### CNET-01 · High · Blocking · A missing junction point adds a turn penalty

`src/walkbike_routes/routing/turns.py:271–278,320–330` includes a missing
endpoint point in the vectorized heading calculation. Both distances to
`None` are NaN, so the comparison selects the last endpoint of the line.
The scalar `heading_from` returns NaN for a missing point. Both Broach
models rely on an unknown heading counting as through.

I ran `study.analyze` on a synthetic school study with one bike trip from
a home on a-b through b-c-n. The residential street runs east from a through
b to c. A primary road runs north-south through c, with a cycleway continuing
east. All five links have their full 200 m LineStrings. The node table has a
row for c with null geometry. Both versions finish and write the same
physical route, `bc;nc`, to `school/bike-broach-2011/routes.parquet`.

| Column | Base | Target |
| --- | ---: | ---: |
| `turn_cost_s` | 0.0 | 25.58620689655173 |
| `generalized_cost_s` | 301.2344734337675 | 326.82068033031925 |

A smaller reproduction uses `edges, nodes = _net()` in `tests/test_broach.py`
and sets `nodes.loc[nodes.node_id == "c", "geometry"] = None` before calling
`_moves(edges, nodes).movement("b", "c", "n")`. The base gives `through` and
the target gives `left`. Preserve the scalar unknown-heading rule by skipping
missing points in the batch or masking their results to NaN.

### CNET-02 · High · Blocking · An empty route can make the compiled batch write past its array

`src/walkbike_routes/routing/link_loops.py:53–65` allocates one fewer link
slot per path than the number of nodes. An empty path contributes zero nodes
and zero links, so it incorrectly subtracts a slot needed by another route.
The loop still writes every link at line 62. The later accumulation at
lines 73–75 uses the resulting bounds.

I gave the public `trace_routes` function a `PathTree` with two attached
origins, paths `{"a": ["a", "z"], "z": []}`, and a single 5 m link a-z with
travel time and generalized cost of one second. The base returned lengths
`[5.0, 0.0]`. With `NUMBA_BOUNDSCHECK=1` and a fresh Numba cache, the target
raised `IndexError: index is out of bounds`. The batch allocated zero slots
for one link. The control with `["z"]` for the second path succeeded on
both. The built-in tree builder uses that singleton form. The empty form
also worked in the base API and the compiled loop needs safe bounds for it.
Size the array by the sum of `max(len(path) - 1, 0)` or handle empty paths
before packing. Test a mixed batch against individual `measure_path` results.

### CNET-03 · Medium · Blocking · An unused street can abort treated-flow scoring

`src/walkbike_routes/analysis/screens.py:597–599` converts every
`treated_cost_s` with `float` before checking reachability. This violates
the handoff's rule that an invalid cost is refused only on a link the
search tries. Use a directed graph with a-z costing one second, an origin
of weight 5 at a, and destination z. Add a disconnected x-y with
`treated_cost_s=pd.NA`. The base's `treated_flows` returns `{"az": 5.0}`
and the target raises `TypeError`. A null or nonnumeric string on x-y
also reproduced the failure. A numeric cost on x-y gives the same flow
on both commits. The separate `generalized_cost_reduction_screen` probe
correctly ignored the unused bad cost on both commits. Defer conversion
errors to the tried-link check here too, with a test covering both a
disconnected link and one the search reaches.

### Verification

`uv sync --locked`, `git diff --check ddd7ce6..HEAD`, and
`nice make check TEST_WORKERS=2` passed in the detached snapshot. All 1,941
tests passed. Pytest used a temporary directory inside the snapshot.

All 344 CSV and Parquet tables from four paired demo studies matched byte
for byte. These covered the standard presets, all presets with three workers,
child and sidewalk profiles, a nearest group, and shorter limits. A separate
96-case comparison of directed and undirected synthetic graphs also matched
for treated flows and intervention benefits, including ties, zero-cost links,
multiple destinations, and physical time limits. The null-junction study in
CNET-01 was an additional case.

## Handoff, round 2

- Target: `ddd7ce676f825149392f4b5846611d88387c9170` -> `3e6a93f6fee8e944942d25624968c6b785383a25`
- One new commit, 3e6a93f:
  - CNET-01: a missing point's heading is NaN in the batch, as in `heading_from`.
  - CNET-02: the room for links is counted path by path, so an empty one takes none away.
  - CNET-03: `treated_flows`, and `_check_near`, read a cost that `float` refuses as NaN and
    raise its original error only if the search tries that link.
- Evidence: the four new tests fail on `e13748e` and pass now. `make check` passed (1,945).
- Downtown Los Altos is running again on the branch shared-treatments, which contains this
  head; its comparison with the base is added to this record before the branch is pushed.

## Verdict, loop compact-networks-1, round 2

- Target: `ddd7ce676f825149392f4b5846611d88387c9170` -> `3e6a93f6fee8e944942d25624968c6b785383a25`
- Verdict: changes required
- Open blocker: CNET-03, missing cost attribute. The three nonnumeric
  values tested in round 1 now pass on disconnected links.

### CNET-03 · Medium · Blocking · Partially resolved

At `src/walkbike_routes/analysis/screens.py:605`, `treated_flows` still reads
`attrs["treated_cost_s"]` for every street before the search starts.
A missing key raises during that lookup, before `number_or_nan` can defer
validation. An edge that the search never visits can still abort the result.

I ran the same probe on the exact base and target. Use a directed graph
with a single edge a → z, physical ID `az`, both costs 1.0, weight 5 at a
and destination z. Add a disconnected x → y with physical ID `xy`,
`generalized_cost_s=1.0` and **omit** its `treated_cost_s` attribute.
The base returns `{"az": 5.0}`. This target raises `KeyError: 'treated_cost_s'`.
Removing x → y or explicitly setting its treated cost to 1.0 gives the same
flow on both. The controls with `pd.NA`, `None`, and a nonnumeric string on
the disconnected edge now all return the correct flow too.

The base's NetworkX weight lookup defaults an absent field to 1.0. I also
checked a reachable case with a direct a → z cost of 3, a → b cost of 1 and
an unpriced b → z. The base puts all five units on a → b → z. The target
raises the same key error. Giving b → z an explicit cost of 1 restores the
base's flow on both. Preserve the default for an absent key when loading the
treated weights, for example with `attrs.get("treated_cost_s", 1.0)`. Cover
both the disconnected component and the accessible alternative in a test.

### Verified fixes

- **CNET-01 resolved.** The synthetic missing-point school study again writes
  zero turn cost and 301.2344734337675 seconds of generalized cost for
  `bc;nc`. All five of that study's CSV and Parquet tables matched the base
  byte for byte.
- **CNET-02 resolved.** With Numba bounds checking enabled and a fresh cache,
  `trace_routes` returned lengths `[5.0, 0.0]` on both commits for the mixed
  two-node and empty paths, and for the singleton control. On the target,
  all 341 batches of zero to four paths drawn from empty, singleton,
  one-link and two-link paths matched individual `measure_path` calls.
- **CNET-03 conversion cases verified.** The target ignores untried nonnumeric
  values and raises the conversion error when it reaches the bad link.
  The nearby-search check also passed the disconnected and reachable
  `pd.NA` controls.

### Verification

`uv sync --locked`, `git diff --check ddd7ce6..HEAD`, and
`nice make check TEST_WORKERS=2` passed in the detached snapshot. All 1,945
tests passed. Pytest used a temporary directory inside the snapshot.
All 344 CSV and Parquet tables across the four paired demo studies matched
byte for byte, bringing the total with the junction study to 349. All 96
paired directed and undirected synthetic cases matched for treated flows
and intervention benefits.

## Handoff, round 3

- Target: `ddd7ce676f825149392f4b5846611d88387c9170` -> `e0c211ad96a29b0d9a018f52b43ba78f28519526`
- One new commit, e0c211a, `_treated_cost` in `analysis/screens.py`: a link without a
  treated cost counts as 1, as NetworkX's weight lookup does. I also found and fixed the
  neighboring case: NetworkX skips a link whose cost is `None`, which 3e6a93f refused when
  the search reached it.
- Evidence: the new test covers the disconnected link and the reachable alternative, for
  both cases. It fails on `3e6a93f` and passes now; the base's `treated_flows` returned the
  same flows on the same graphs. `make check` is running on this head; its result
  is added to this record.
- `_check_near` is unchanged: the base read every link's cost there before searching, so an
  absent one raised the same key error.
- Known limitation: the base counts a node reached only over a link of infinite treated cost
  as reached, and this branch doesn't. `screen_graph` takes treated costs from the networks'
  own `generalized_cost_s`, which are finite, or adds a movement's cost to one.

## Verdict, loop compact-networks-1, round 3

- Target: `ddd7ce676f825149392f4b5846611d88387c9170` -> `e0c211ad96a29b0d9a018f52b43ba78f28519526`
- Verdict: accepted
- CNET-01, CNET-02 and CNET-03 are resolved. I ran the same synthetic
  probes on the exact base and head.

### Fix verification

- **CNET-03.** The disconnected x → y probe now returns `{"az": 5.0}` on
  both commits for an omitted cost, `None`, `pd.NA`, and nonnumeric text.
  In the reachable alternative, both commits send all five units via
  a → b → z when b → z has either an omitted cost or an explicit cost of 1.
  Setting its cost to `None` closes the link and sends all five directly
  via a → z. The target still refuses a reachable `pd.NA` or nonnumeric
  string. The near-search check also ignored an isolated `pd.NA` and raised
  when the search reached it. All 64 paired flow cases mixing omitted,
  closed, zero-cost and finite links with multiple destinations matched.
- **CNET-01.** All five tables from the missing-point school study were
  byte-identical. Route `bc;nc` again has zero turn cost and a generalized
  cost of 301.2344734337675 seconds.
- **CNET-02.** With Numba bounds checking enabled and a fresh cache, the
  empty-path and singleton controls both gave `[5.0, 0.0]` metres on both
  commits. All 341 mixed batches on the target matched the scalar measures.

### Verification and scope

All 349 paired CSV and Parquet tables across five synthetic studies matched
byte for byte. The 96 directed and undirected graph comparisons also matched
for treated flows and intervention benefits. `uv sync --locked`,
`git diff --check ddd7ce6..HEAD`, and `nice make check TEST_WORKERS=2` passed
in the detached snapshot, with 1,947 tests passing.

I confirmed the handoff's positive-infinity limitation in a direct call to
`treated_flows` at `analysis/screens.py:604–607`. With a single a → z link
priced at positive infinity and weight 5 at a, the base assigns 5 to az and
the target returns an empty mapping. This is non-blocking for the reviewed
study outputs because the walking and cycling network builders validate
finite link costs. The verdict covers those study inputs.

## After the review

- Downtown Los Altos on `ad2868e` (the branch shared-treatments, which contains this head),
  3 workers, against the original code's run: 57 files are the same bytes, and
  `manifest.json` differs only in its time, commit, numba version and `git_dirty`. No site export was made.
- `make check` passed on the accepted head (1,947 tests).
