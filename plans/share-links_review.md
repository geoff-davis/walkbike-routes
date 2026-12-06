# Review: share-links

## Current state

- Status: complete
- Next action: none; accepted at a8a1b3a
- Review target: `e464a1c` -> `a8a1b3a` (fix in `ca223f0..a8a1b3a`)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `share-links-1`, round 3 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-06 19:08`

## Handoff, round 1

- Tier: Standard (changed link format and new reopening logic in the map page)
- Intended behavior and acceptance criteria:
  - R1: while a pop-up is open, slot 4 of the address holds its place's key;
    closing it empties the slot. Keys: a priority or watch place's tag and a
    barrier's `b:<key>:<rank>` (as before, so report links keep working),
    `h:<cell>` for a home square, `e:<edge>` for a street (trips,
    agreement, overlap), `f:`, `u:`, `c:` plus lat:lon for the crash
    forecast, unusual corners and recorded crashes.
  - A link with a key reopens that pop-up once its layer is drawn, on
    loading and when pasted over an open map (hashchange).
  - R2: slot 6 holds `osm` when the OpenStreetMap tiles are the background
    and is left off otherwise. A link with `osm` opens on the tiles; a link
    without it, including every older link, opens on the built-in streets.
    The Destination menu carries the background to the next page.
  - Older links (no slot 4 key, no slot 6) open as before; a link that
    lists layers still shows exactly those layers.
  - Offline pages (no tiles) ignore `osm`.
- Changed areas: `src/walkbike_routes/report/map.html` (linked, remember,
  popup open and close handlers, showBackground, showLinked, keys on the
  drawn layers, the Copy link button's title), `docs/using-the-maps.md`
  (Sharing), `tests/test_map_page.py`.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | 2cd4fc7 | 1278 passed, coverage 95.94% | implementer |
  | `pytest tests/test_map_page.py -k shared_link` with main's map.html | e464a1c map.html + new tests | 2 failed (open place not in the address; tiles link opens on built-in streets), 2 passed (the two built-in-streets cases) | implementer |

- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | linked priority place written and cleared on close | test_a_shared_link_reopens_the_open_place | caught on base | |
  | home square and street key written, reopened by pasted link | same test | new | |
  | `osm` link opens on tiles, writes `,osm` | test_a_shared_link_keeps_the_background[osm] | caught on base | tiles URL is a local file, no network |
  | link without slot 6 opens on built-in streets | same test, two cases | passes on both | regression guard |
  | older link and layer-list behaviour | existing link tests | pass | |
  | crash-mark keys reopen | not exercised by a test | | demo town has no crash layers |

- Settled decisions (do not re-report): background is a later slot so old
  links open; only `osm` is written, the built-in streets are the default.
- Known limitations and out of scope: a crash-mark key holds its
  coordinates, so a rebuilt study with moved marks will not reopen it (the
  view still opens). R3 to R11 come in later slices.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| SL-1 | P2 | Yes | `src/walkbike_routes/report/map.html` (showLinked) | fixed | ca223f0; test_a_link_names_one_crash_mark_and_nothing_else |
| SL-2 | P3 | Yes | `src/walkbike_routes/report/map.html` (crash keys) | fixed | ca223f0, a8a1b3a; same test |
| SL-3 | P2 | Yes | `src/walkbike_routes/report/map.html` (crash keys) | fixed | a8a1b3a; test_a_saved_crash_link_survives_rows_added_elsewhere |

Status is one of: open, fixed, deliberately unchanged, deferred, withdrawn.
Each non-blocking finding names its recommended home. A deferred finding
names its issue number; it is not deferred until it has one.

## Reviewer verdict, loop share-links-1, round 1

**Changes required.** Standard review of
`e464a1c9cc6c6f7ae0bed6b52f826107713acc70` ->
`2cd4fc74c76efdcdc6fa7e2aeb0b0cc0ef55d48e`.

| ID | Severity | Blocking | Location | Status |
| --- | --- | --- | --- | --- |
| SL-1 | P2 | Yes | `src/walkbike_routes/report/map.html:615` | Open |
| SL-2 | P3 | Yes | `src/walkbike_routes/report/map.html:310` | Open |

### SL-1. A pasted view inherits a crash pop-up from the previous view

On a map with Recorded crashes enabled, open a crash pop-up. Paste a
saved link that keeps Recorded crashes enabled and has an empty place
slot. On the target, the old pop-up stays open and its key is written
into the pasted address. The same happens when the pasted link names a
crash that the map no longer contains. The base also leaves the pop-up
visible in this probe, but has no place persistence. In the new share
format, the incoming link must determine the place and remain accurate
when its place slot is empty or names a missing mark.

`showLinked` redraws the changing layers and can reopen a match. The
crash layer groups persist across draws when enabled, so the previous
pop-up survives a link with no match. Close the previous pop-up while
applying a view before reopening its requested place. Cover the empty
and missing place slots while the same crash layer stays enabled.

### SL-2. Forecast marks at the same displayed coordinates reopen the wrong pop-up

The forecast reader accepts separate rows whose coordinates round to
the same six decimal places in the map payload. On the target, they share one
`f:lat:lon` key, and the lookup takes the first matching layer. In
Chrome, clicking the smaller marker above the larger one opened the rank
2 forecast. Pasting the resulting link opened rank 1. On the base, the
same click opened rank 2 and a supplied forecast key opened no pop-up.

Keep coordinates in the key and distinguish coincident rows so each
shareable pop-up identifies the right mark. Apply the same check to
unusual-corner rows, which also use coordinate-only keys.

### Verification

- A synthetic map opened and cleared forecast, unusual and recorded
  pop-ups. The target restored each uniquely identified pop-up from a
  pasted link.
- A local tile stub verified that the target loads the `osm` background,
  switches back to built-in streets when an older link is pasted, and
  keeps the named layers. The Destination menu carried `osm` to the
  next page, and the offline page ignored `osm`.
- `uv sync --locked` and `make check` passed (1,278 tests, 95.94% coverage).
- `git diff --check` and `make validation-check` passed (58 validation
  tests).

## Handoff, round 2

- SL-1, accepted. `showLinked` now calls `map.closePopup()` before applying
  the link, so a pasted view with an empty place, or a place not on the map,
  leaves no pop-up open and slot 4 empty, even with the same crash layer on.
- SL-2, accepted. Crash-model, unusual-corner and recorded-crash keys are
  now `<f|u|c>:<lat>:<lon>:<row>`, the row being the mark's index in the
  page's data, so rows that round to one place have distinct keys.
- Test: `test_a_link_names_one_crash_mark_and_nothing_else` puts two
  crash-model rows at one place, opens the rank 2 mark, replays its link and
  checks rank 2 reopens; then pastes the same view with an empty place and
  with `f:9:9:9` after opening a mark, and checks no pop-up and an empty slot.
  On 2cd4fc7's map.html it fails; on ca223f0 it passes.
- `make check` at ca223f0: 1279 passed.

## Reviewer verdict, loop share-links-1, round 2

**Changes required.** Standard review of
`e464a1c9cc6c6f7ae0bed6b52f826107713acc70` ->
`ca223f006e502e8b271b1b7165449cef2ee51e05`, verifying the fixes since
`2cd4fc74c76efdcdc6fa7e2aeb0b0cc0ef55d48e`.

- **SL-1 fixed.** With the same recorded-crash layer enabled, a pasted
  link with an empty or missing place now closes the prior pop-up and
  clears slot 4.
- **SL-2 fixed on the same map.** Clicking the smaller forecast mark and
  replaying its link correctly opens rank 2. The same check passed for
  two unusual-corner marks that round to identical coordinates.

| ID | Severity | Blocking | Location | Status |
| --- | --- | --- | --- | --- |
| SL-3 | P2 | Yes | `src/walkbike_routes/report/map.html:311` | Open |

### SL-3. Adding a separate crash mark invalidates links to unchanged marks

Crash keys now contain the row's absolute position in the layer array.
An unrelated row that sorts earlier changes the saved key even when the
selected mark's position and data are identical. This affects forecast,
unusual-corner, and recorded-crash links.

I built the same synthetic study on each revision, copied one link
from each crash layer, then rebuilt the maps with one new forecast
corner and one new recorded crash elsewhere. The new rows sort ahead
of the original linked rows. Links copied on `2cd4fc7` opened all three
original pop-ups on its rebuilt map. Links copied on `ca223f0` opened
none on its rebuilt map. In each case the map loaded with the right
layers and discarded the unmatched place slot.

Keep the key for a mark stable when rows at other locations are added,
removed, or reordered. Retain coordinate-based identity for a unique
mark and distinguish coincident marks within their own location.
Add a browser check that opens saved links after inserting an earlier
row at a different point.

### Verification

- Ran identical Chrome probes through the normal synthetic build and
  map pipeline at both revisions. The target passed the original
  round 1 reproductions on an unchanged map.
- `uv sync --locked` and `make check` passed (1,279 tests, 95.94% coverage).
- `git diff --check` passed for the full slice and the fix range.
- `make validation-check` passed (58 validation tests).

## Handoff, round 3

- SL-3, accepted. Keys are now `<f|u|c>:<lat>:<lon>:<k>`, where k is the
  mark's turn among rows at that same place in data order (0 for a unique
  place), computed once per layer (`placeKeys`). Rows added, dropped or
  reordered at other places leave a mark's key unchanged; coincident rows
  stay distinct (SL-2's test still passes).
- Test: `test_a_saved_crash_link_survives_rows_added_elsewhere`, for each of
  the three crash layers, opens a saved key `…:0.0004:0.0004:0` on a page
  whose data has a new row at another place sorting first, and checks that
  exactly the original mark reopens. On ca223f0's map.html: 3 failed. On
  a8a1b3a: passes.
- `make check` at a8a1b3a: 1282 passed.

## Reviewer verdict, loop share-links-1, round 3

**Accepted at `a8a1b3a9a9281dbdc19b7d0edf0167773d49a1a6`.** Standard
review of `e464a1c9cc6c6f7ae0bed6b52f826107713acc70` ->
`a8a1b3a9a9281dbdc19b7d0edf0167773d49a1a6`, verifying the fix since
`ca223f006e502e8b271b1b7165449cef2ee51e05`.

**SL-3 fixed.** I used the normal build and map pipeline with synthetic
crash inputs and copied five links in Chrome. The links covered a
forecast mark, an unusual corner, a recorded crash, and a second mark at
coincident displayed coordinates in each of the two forecast-derived
layers. Adding an earlier row elsewhere made the prior revision lose
three links and reopen the other two on the wrong mark. Removing an
earlier row elsewhere made the prior revision lose all five links.
The target preserved all five keys and reopened the intended marks
after both rebuilds.

**SL-1 and SL-2 still pass.** Pasting an empty or missing place while the
crash layer stays enabled clears the previous pop-up. Both coincident
pairs remain individually addressable on the unchanged map.

### Verification

- Eight focused share-link browser tests passed.
- `uv sync --locked` and `make check` passed (1,282 tests, 95.94% coverage).
- `git diff --check` passed for the full slice and the fix range.
- `make validation-check` passed (58 validation tests).
