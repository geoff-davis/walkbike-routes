# Review: small-fixes

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `8dc7a63` -> `65d939c`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `small-fixes-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08T15:45Z`

## Handoff, round 1

- Tier: Small
- Intended behavior and acceptance criteria:
  - #115: in the route map's headline "Can get there" figure, the counted
    total after "of" uses `few()`, so a positive total under 0.5 reads
    "fewer than 1", never "of 0". Totals of 0.5 and above are unchanged
    (`few()` falls back to `num`).
  - #110: the top note of `config/oakland_schools.yaml` credits the grades
    to OUSD's 2026-27 GIS layer, matching the school-list note; entrances and
    drop-off points stay credited to OpenStreetMap and imagery. Comment only.
- Changed areas: `src/walkbike_routes/report/map.html` (one call in
  `figures()`), `tests/test_map_page.py` (one new test),
  `config/oakland_schools.yaml` (comment).
- Pattern inventory: other `num(` calls in map.html format counts of
  places, streets or crossings (whole numbers) or are `few()`'s fallback;
  the only weighted total formatted with `num` was this one.
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `uv run pytest tests/test_map_page.py -k counted_total_under_half` | 8dc7a63 + new test | fails: "a 0 total is shown" |
  | same | 65d939c | passes |
  | `make check` | 65d939c | 1400 passed, coverage 95.63% |

- Settled decisions: "fewer than 1 of fewer than 1" is the intended reading
  for a tiny area; the share stays as computed.
- Known limitations and out of scope: none.
