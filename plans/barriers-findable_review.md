# Review: barriers-findable

## Current state

- Status: complete, accepted at `d515447`
- Next action: none
- Review target: `5e1602c` -> `d515447`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `barriers-findable-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-03 23:26`

## Handoff, round 1

- Tier: Standard (changed map-page logic: which barriers a run shows)
- Part one of issue #73 (make time-saving changes easy to find). The
  all-destinations barrier list is a later slice.
- Intended behavior and acceptance criteria:
  - A run at a shorter time limit has no barriers of its own (`r.screen`
    is empty). The map now shows the barriers of the same mode and preset at
    the full limit (`screenOf(r)`, via `fullRun(r)`): drawn on the map, in
    the key and in the panel, and the Barriers checkbox is shown whenever
    there are any. A run with its own barriers is unchanged.
  - When the barriers come from the full limit, the panel says so under each
    barrier heading: "Worked out at the full N-minute limit, so the trips
    counted here are those up to N minutes."
  - Each barrier row in the panel is a `tr[data-go]` with the tag
    `b:<treatment key>:<rank>` ("Show on the map"); clicking it opens that
    barrier's popup, through the same `PLACE` table and handler the risk
    lists use. Ranks are per treatment, so the key includes the treatment.
- Changed areas: `src/walkbike_routes/report/map.html` (`treatments` now
  takes the list; new `fullRun`, `screenOf`, `screenTag`; draw, panel,
  key and checkbox visibility use `screenOf`); `tests/test_map_page.py`.
- Pattern inventory: every `r.screen` use in map.html (draw, checkbox
  visibility, panel, key, `treatments`) now goes through `screenOf`;
  `grep -n 'r\.screen' map.html` leaves only `screenOf` itself and the
  `S===r.screen` test for the note. The existing "Barriers are worked out at
  the full limit only" summary note (panel, shorter limits) is unchanged.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `uv run pytest tests/test_map_page.py -k full_limits_barriers` | `d515447` | 1 passed | implementer |
  | same, with map.html from `5e1602c` | base map | failed: "the Barriers checkbox is hidden" | implementer |
  | `make check` | `d515447` | 1157 passed | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | shorter limit, full limit has barriers | new test (demo maps open on bike at 5 min) | caught on base | checkbox, note, rows, click |
  | shorter limit, no barriers anywhere (all-destinations page) | new test, `none` branch | exercised | checkbox stays hidden |
  | full-limit run with its own barriers | existing EXERCISE smoke test | exercised | every mode, limit and layer, a row clicked |

- Settled decisions (do not re-report): barriers stay worked out at the full
  limit only (no new computation per limit); the checkbox stays off by
  default.
- Known limitations and out of scope: the all-destinations barrier list
  (adding up savings across destinations) is the next slice of #73.

## Reviewer verdict, round 1

- Loop: `barriers-findable-1`, round 1.
- Target: `5e1602cbfe33f046f1c373e262b1e2159197a616` ->
  `d515447b95f4dd7d06ac03b494c76c743d490ab6`.
- Tier: Standard, unchanged.
- Verdict: **accepted at `d515447b95f4dd7d06ac03b494c76c743d490ab6`**.
- Findings: none. No blocking defects or confirmed regressions found.
- Reviewed committed changes in isolated local clones with their own `.git`;
  no private layers or existing run outputs were read.
- Checks: `uv sync --locked`, `make check` (1,157 passed; coverage 95.87%)
  and `git diff --check` passed. Browser checks ran outside the sandbox so
  Chromium could launch.
- Independent browser probes used fresh made-up demo maps with 5- and
  10-minute limits and both adult and child walking presets. The target
  passed for school, downtown and all destinations. The base probe failed
  because barrier rows were not clickable. The target probe checked every
  run and every barrier row, including matching each active popup's place
  and treatment, unique treatment/rank tags, the full-limit note once per
  treatment only when borrowing, key contents, checkbox visibility with
  and without barriers, and removal of barrier targets after toggling off.
- A preliminary rapid-click probe read a closed popup still fading out;
  checking each selected layer's active popup resolved that probe artifact.
  No product defect was found.
- Acceptance does not authorize commit, push, merge, tag or publication.
