# Review: terminology

## Current state

- Status: complete
- Next action: none; accepted at 6f9fb75
- Review target: `db56c36` -> `6f9fb75` (fix in `601c71b..6f9fb75`; stacked on share-links, PR #114)
- Open findings: none (TM-3 deferred to #115)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `terminology-1`, round 3 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-06 19:37`

## Handoff, round 1

- Tier: Standard (reader-facing wording across maps, reports and docs; a new
  required `short_name` field on presets; a units change in one map figure)
- Intended behavior and acceptance criteria:
  - Terms agreed by the owner with bikesafetyca.org, used in reader-facing
    text everywhere (map.html, text.py, tables.py, exposure_rules.py
    reasons, method pages, README, docs):
    - crash-model layer "Risky intersections"; its figure "Expected bike
      crashes per 10 years" (value / years of crash data x 10, also used for
      circle size and key), "at a corner like this", "from crashes recorded
      in <years>"; "Corners with unusually many crashes"; "Recorded cyclist
      crashes"; credit unchanged, "the crash model on bikesafetyca.org".
    - "weighted trips" (was "expected trips"); "traffic danger points" (was
      "Risk points"); "Where routes meet traffic danger"; "Longest trip
      counted" (was "Time limit").
    - Avoided in reader text: forecast, predict/prediction, exposure/exposed,
      safe/unsafe as a verdict, "expected" except the crash figure, "risk" as
      a rider's own risk.
  - R5: every preset has a required `short_name` (unique per mode, at most
    30 characters), used in menus, run notes, tables and headings; the full
    title stays in hover notes, Model details and the method page.
  - R8: trip figures under 0.5 read "fewer than 1" (tier reasons included).
  - R10: barrier part note "Its biggest single section: <street> near
    <street>, saving N route-cost minutes on its own" (`text.biggest_section`).
  - R11: banner is one line, "Draft: still being checked; treat every figure
    as provisional."
  - Unchanged: config keys, JSON fields, link layer tokens, module and
    function names, so old configs and links work.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | 4662995 | 1285 passed | implementer |
  | `make validation-check` | 4662995 | 58 passed | implementer |
  | grep of src, docs, README, tests for the old terms | 4662995 | remaining hits are identifiers, keys, tokens, code comments, operator log/config messages, citations and proper names (e.g. "Safe Routes to School") | implementer |

- Known effects: renamed doc headings change their anchors (the guide's
  "#2-where-routes-meet-risk" is now "#2-where-routes-meet-traffic-danger";
  the map's guide link and docs/site-export.md are updated; external links
  to old anchors land at the top of the page). On phones the layer labels
  use short forms ("Traffic danger", "Cyclist crashes", "Unusual corners")
  so the crash layers fit one row. The no-limit option is "Every trip".
- Settled decisions (do not re-report): the term choices above, made by the
  owner and the sister site.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| TM-1 | P2 | Yes | map.html, map.py, tables.py | fixed | 601c71b, 6f9fb75; tests named in rounds 2 and 3 |
| TM-2 | P3 | Yes | `src/walkbike_routes/analysis/exposure_rules.py` | fixed | 601c71b; test_a_flow_under_half_of_one_never_shows_as_a_decimal |
| TM-3 | P3 | No | `src/walkbike_routes/report/map.html` (headline total) | deferred | #115 |

Status is one of: open, fixed, deliberately unchanged, deferred, withdrawn.
Each non-blocking finding names its recommended home. A deferred finding
names its issue number; it is not deferred until it has one.

## Reviewer verdict, loop terminology-1, round 1

**Changes required.** Standard review of
`db56c3651164c5655fbf5aa2ed5ac055dd0e84b3` ->
`46629955569eca417da37488ba5bbb240d669678`.

| ID | Severity | Blocking | Location | Status |
| --- | --- | --- | --- | --- |
| TM-1 | P2 | Yes | `src/walkbike_routes/report/map.html:476` | Open |
| TM-2 | P3 | Yes | `src/walkbike_routes/analysis/exposure_rules.py:318` | Open |

### TM-1. Positive trip figures below 0.5 still show as zero or decimals

R8 requires these figures to read “fewer than 1”. With a synthetic
`expected_weight` of 0.2, the target's Model details row and both report
summary tables display `0`. The demo itself supplies a street with
0.36 weighted trips. Its pop-up displays `0.4`, via `edgePopup` at
`map.html:356`. The base produced the same numbers under the earlier
labels.

Apply the sub-half-trip formatting to the map's Model details and
street pop-ups and to the report's Weighted trips cells
(`tables.py:544` and `tables.py:860`). Check the other reader-facing
trip figures that still use the general number formatter. Exercise
positive fractional values and a true zero.

### TM-2. Some tier explanations still use decimal counts below 0.5

With one traffic danger point, 0.2 weighted trips, a minimum of 5, and a
busiest-share threshold of 6, the target's Watch reason first says
“fewer than 1” and then repeats the same flow as “this has about 0.2”.
With a fractional threshold of 0.2 and actual flow of 0.1, the target
still says “about 0.1” at `_beside` (`exposure_rules.py:401`). The base
printed those decimals as well. Both are reader-facing flows under the
R8 cutoff. Keep the thresholds precise and apply the agreed wording
to the observed flow in both branches.

### Verification

- In Chrome, 2.4 modelled crashes over 2010–2021 displayed as 2.0 per
  10 years, with the source years in the pop-up and key. The map menu
  used “Adults, typical” and kept the full preset title for its hover note.
- All 14 shipped presets have unique short names per mode within 30
  characters. The model kind, objective, parameters, and title match
  the base for each preset.
- `uv sync --locked` and `make check` passed (1,285 tests, 95.93% coverage).
- `git diff --check` and `make validation-check` passed (58 validation
  tests).

## Handoff, round 2

- TM-1, accepted. New `few()` in map.html and `_trips()` in tables.py: a
  positive figure under 0.5 reads "fewer than 1", a true 0 stays "0", others
  keep their usual formatting. Used for the map's Model details rows
  (within-band, connected, weighted trips) and street pop-ups, and the
  report's summary table, comparison table (limit, counted-within, band and
  weighted-trips cells) and busiest-streets lists.
- TM-2, accepted. Beside the busiest bar the observed flow under 0.5 reads
  "(this has fewer than 1)"; `_beside` gives " (fewer than 1)" for any bar,
  or nothing when the bar is exactly 1 with no note. Bars keep their
  precise figures.
- Tests: `test_a_flow_under_half_of_one_never_shows_as_a_decimal` (both
  reviewer cases; fails with 4662995's exposure_rules.py),
  `test_trip_figures_under_half_of_one_read_fewer_than_1` (0.2, 0.36, 0,
  0.6, None), `test_the_map_shows_part_of_a_trip_as_fewer_than_1`.
- `make check` at 601c71b: 1288 passed.

## Reviewer verdict, loop terminology-1, round 2

**Changes required.** Standard review of
`db56c3651164c5655fbf5aa2ed5ac055dd0e84b3` ->
`601c71b46a0548039d711261ed91c2edf914464c`, verifying the fixes since
`46629955569eca417da37488ba5bbb240d669678`.

**TM-2 fixed.** The same busiest-share and fractional-threshold probes
now say “fewer than 1” for the observed flow and preserve the precise
thresholds.

**TM-1 still blocks (P2).** The original 0.2 case now reads “fewer than
1” in Model details, the street pop-up, and both report summary tables.
The street path still fails for positive flows close to zero or the
0.5 cutoff.

I stored 0.2, 0.004, 0.499, and 0.5 in a synthetic run's flow Parquet
and regenerated maps on both revisions. The serialized flow values
were 0.2, 0, 0.5, and 0.5. The target's street pop-ups read “fewer
than 1”, “0”, “0.5”, and “0.5”. The base read “0.2”, “0”, “0.5”, and
“0.5”. The browser formatter at `report/map.html:358` receives
values that `report/map.py:741` already rounded. The combined map's
serializer also rounds at `map.py:585`.

Preserve the distinction between zero, positive flows below 0.5, and
flows of at least 0.5 through serialization. Exercise those boundaries
by regenerating the map and reading the actual street pop-up.

The map's main and per-model “Can get there” figures (`map.html:446`
and `map.html:483`) also still show zero for a synthetic
`within_cap_weight` of 0.2. The corresponding
report cells use the new formatter, as do the map's within-band and
connected figures. Apply the same display treatment to the remaining
map counts for consistency.

### Verification

- The three targeted regression tests passed.
- `uv sync --locked` and `make check` passed (1,288 tests, 95.94% coverage).
- `git diff --check` passed for the full slice and fix range.
- `make validation-check` passed (58 validation tests).

## Handoff, round 3

- TM-1 (remaining), accepted. `map.flow_figure()` writes street flows to two
  places but keeps a flow strictly between 0 and 0.5 within [0.01, 0.49], so
  0.004 is 0.01 and 0.499 is 0.49, and `few()` shows "fewer than 1"; used by
  both serializers (per-run and combined). The map's main and per-model Can
  get there figures now use `few()`.
- Tests: `test_a_street_flow_under_half_of_one_stays_under_half_on_the_page`
  (0.004, 0.499, 0, 0.5, 2.456) and
  `test_part_of_one_person_able_to_get_there_reads_fewer_than_1` (0.2 in the
  panel; fails with 601c71b's map.html).
- `make check` at 6f9fb75: 1290 passed.

## Reviewer verdict, loop terminology-1, round 3

**Accepted at `6f9fb75e0a1b3ace23f32802f966177cd6475f61`.** Standard
review of `db56c3651164c5655fbf5aa2ed5ac055dd0e84b3` ->
`6f9fb75e0a1b3ace23f32802f966177cd6475f61`, verifying the fix since
`601c71b46a0548039d711261ed91c2edf914464c`.

**TM-1 fixed.** I regenerated the same synthetic run on both revisions
and opened the school and combined maps in Chrome. The prior revision
displayed street flows of 0.004 and 0.499 as 0 and 0.5. Both target maps
displayed “fewer than 1” for both values. The target preserved the
display for a true zero and 0.5. The main and per-model “Can get there”
figures both displayed a synthetic 0.2 as “fewer than 1”.

**TM-2 still passes.** The busiest-share and fractional-threshold cases
both use “fewer than 1” for the observed flow and preserve the thresholds.

**TM-3 (P3, non-blocking).** A synthetic study with one reachable home
of weight 0.2 inside a limiting area produced “fewer than 1 of 0
residents … (100%)”. The same run at the prior revision read “0 of 0
residents … (100%)”. The figure's counted-population
denominator still uses the generic whole-number formatter at
`src/walkbike_routes/report/map.html:446`. The map headline is the
appropriate place to make that denominator use the same population
formatting as the numerator. The trip-flow and “Can get there” fixes
pass independently.

### Verification

- Five focused formatting tests passed.
- `uv sync --locked` and `make check` passed (1,290 tests, 95.94% coverage).
- `git diff --check` passed for the full slice and the fix range.
- `make validation-check` passed (58 validation tests).
