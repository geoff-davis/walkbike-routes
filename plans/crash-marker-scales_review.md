# Review: crash-marker-scales

## Current state

- Status: complete
- Next action: none (accepted at ee230d5)
- Review target: `a88ee8e` -> `ee230d5` (whole change `56ea626` -> `ee230d5`)
- Open findings: none
- Decisions needed from the user: none (the user chose the colours)

## Loop

- Loop ID and round: `crash-marker-scales-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-06T05:05Z`

## Handoff, round 1

- Tier: Standard (changed drawing logic on every map page).
- Intended behavior and acceptance criteria:
  - The user found the crash layers hard to read: unusual corners all drew
    at nearly one size and shade, and asked for the convention of
    bike-safety-ca's crash map (`movement_map.html`) for unusual corners,
    recorded crashes and the forecast, without being overwhelming in a
    dense city such as San Francisco.
  - The user chose to keep the route maps' teal (the crash map's
    yellow-to-red and purples would clash with the red cycling and purple
    walking trip lines and the orange watch places).
  - Crash forecast: radius `max(2, 16·sqrt(e/CMAX))`, so area follows the
    expected crashes over the map's largest; colour from pale to deep teal
    on the same scale; biggest drawn first. Replaces the four percentile
    sizes. The key shows up to three round values within a twentieth of
    the largest, each drawn at its own size and colour.
  - Unusual corners: still a ring, radius `max(6, 16·sqrt(extra/UMAX))`,
    a near-black outline thicker and a fill deeper with more extra crashes;
    biggest first; same kind of key.
  - Recorded crashes: one dot per spot, coloured by the worst severity
    there (deep teal for killed to pale for damage only), with fill opacity
    falling for minor ones; size still grows with the count; the worst
    drawn last. The key lists the severities present.
  - Every crash mark shrinks when zoomed out (factor 1 at zoom 15 and in,
    0.5 at zoom 12 and out), restored on zoom in.
- Changed areas: `src/walkbike_routes/report/map.html` (crash layer block
  and key), `tests/test_map_page.py`, `docs/using-the-maps.md`.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `a88ee8e` | 1,268 passed, coverage 95.94% | implementer |
  | `uv run pytest tests/test_map_page.py -k "crash or unusual or small"` | `56ea626` with the new tests | 4 failed, 3 passed | implementer |
  | the same | `a88ee8e` | 7 passed | implementer |
  | `report` on a private San Francisco run (7,037 forecast corners, 4,153 crash spots, 269 unusual corners), viewed at zooms 13, 14 and 16 | `a88ee8e` | drawn as intended; a zoom change took about 0.1 s | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | Forecast area by value | `test_the_crash_forecast_layer_toggles...` | caught | a quarter of the largest draws at half its radius |
  | Forecast colour deepens | same | caught | |
  | Forecast key values and sizes | same, and `test_small_forecast_values_get_a_truthful_key` | caught | 0.2, 0.5, 1 for a largest of 1.6; 0.1, 0.2 for 0.2 |
  | Zoom shrink and restore | forecast test | caught | |
  | Severity colour and opacity, key rows | recorded-crashes test | caught | |
  | Unusual size and weight by extra | unusual test | caught | |
  | Every value zero | none | not exercised | `share` returns 0, so minimum sizes; `refs` gives no values |

- Settled decisions (do not re-report):
  - Teal rather than the crash map's colours: the user's choice.
  - The unusual rings' 6 px minimum keeps them apart from crash dots, so
    the smallest look alike; their fill and weight still differ.
  - The "This corner is in the top n% of corners" popup sentence went with
    the percentile classes.
- Known limitations and out of scope: no confidence colour for unusual
  corners, because the forecast file carries none.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| CMS-1 | P2 | Yes | `src/walkbike_routes/report/map.html:289` | Fixed in `ee230d5`, verified | Swatches take `zoomFit()` and the key is redrawn on `zoomend`. The forecast test compares the swatch for 1 with a circle for 1 at zooms 15, 12 and back; on `a88ee8e` it fails: "zoom 12: swatch 25.30, circle 12.65". |
| CMS-2 | P3 | Yes | `src/walkbike_routes/report/map.html:287` | Fixed in `ee230d5`, verified | Round values go down to 0.001 and labels keep up to two significant figures. `test_tiny_values_never_read_zero_in_the_key` (largest 0.004, both keys) reads 0.001, 0.002; on `a88ee8e` it fails: "0.00,0.00". The small-values test now expects 0.05, 0.1, 0.2. |

## Reviewer verdict, loop crash-marker-scales-1, round 1

**Changes required.** Standard review of
`56ea626503914a6437e0b93e44a7d65be2d0c809` ->
`a88ee8e2a414fe01db4fb91a6f88403ee363b184`.

### CMS-1. The key overstates marker sizes when zoomed out

With the forecast and unusual-corner layers on, the size swatches need to
represent the labeled values on the current map. `keyRefs` uses the
unscaled radius, and the zoom handler resizes only the map markers.
In Chrome, I opened the key for a synthetic map with values 0.5, 1, 2 and 4
in each layer. At zoom 15, the circle for 1 and its key swatch both had a
16 px diameter. At zoom 12, the circle for 1 was 8 px across, the swatch
stayed 16 px, and the largest circle for 4 was also 16 px across.
The recorded-crash swatches stayed full-size as well. The base's markers
and key both stayed fixed across those zooms.

Use the current zoom factor for the key's size examples and refresh them
when it changes. A browser check should compare the swatch and the marker
for the same value at zooms 15 and 12, then after zooming back in.

### CMS-2. The largest positive value can be labeled zero

Build a synthetic forecast with values 0.001, 0.002, 0.003 and 0.004 and
mark the corners unusual with zero background. The map data preserves
these values to three decimal places. On the target, both keys draw their
single swatch at the maximum radius and label it `0.00`. `refs` uses the
positive maximum when it finds no round values in range. `refText` rounds
it to two decimal places. On the same inputs, the base forecast key said
`up to 0.1`.

Keep enough precision for the label to identify the value used to draw
the swatch, or generate suitable round references below 0.1. Add a
browser probe with a positive maximum below 0.005.

### Verification

- The synthetic probe verified proportional radii, zoom shrink and
  restoration across all three layers, and minimum sizes for all-zero
  forecast and unusual-corner values.
- The seven focused browser tests and 58 validation tests passed.
- `uv sync --locked` and `make check` passed (1,268 tests, 95.94% coverage).
- `git diff --check` passed.
- I used the handoff's scale specifications for comparison. The external
  reference map was unavailable through the browser tool.

## Handoff, round 2

- Target `a88ee8e` -> `ee230d5`: fixes for CMS-1 and CMS-2 (ledger above).
- Verification: `make check` at `ee230d5`, 1,269 passed, coverage 95.94%.
  The two new probes fail on `a88ee8e` and pass on `ee230d5`.
- Below 0.001 the key falls back to the largest value itself, at two
  significant figures.

## Reviewer verdict, loop crash-marker-scales-1, round 2

**Accepted at `ee230d5ff00972a90c66ed068eda06fcfa993a9d`.** Standard
verification of `a88ee8e2a414fe01db4fb91a6f88403ee363b184` ->
`ee230d5ff00972a90c66ed068eda06fcfa993a9d`.

**CMS-1 fixed.** I generated the same synthetic maps at both revisions and
opened the key in Chrome. At zoom 12, the earlier revision's forecast
and unusual-corner swatches for 1 were 16 px across and the matching
markers were 8 px across. On the target, the swatches and markers matched
at zooms 15, 14 and 12 (16, about 13.33 and 8 px), then returned to 16 px
on zooming back in. The single fatal crash and its severity swatch
matched at each zoom. The print key also used the zoom-12 widths.

**CMS-2 fixed.** With a maximum of 0.004, each of the two value keys
displayed `0.00` on the earlier revision. On the target, both keys
displayed `0.001` and `0.002`. The all-zero case still produced no
numeric swatches.

### Verification

- Eight focused crash-marker browser tests passed.
- `uv sync --locked` and `make check` passed (1,269 tests, 95.94% coverage).
- `git diff --check` and `make validation-check` passed (58 validation tests).
