# Review: route-map-crash-layers

## Current state

- Status: accepted at `47406bc6f9c4c0fb66a5b51d6bcff9b4093b5068`, round 3
- Next action: open the pull request; the merge waits for the user
- Review target: `51ade6467c27ad4b7bef2b353789d5e0a6e9a7b2` -> `47406bc6f9c4c0fb66a5b51d6bcff9b4093b5068`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-map-crash-layers-1`, round 3 of at most 3
- Implementer: Claude, in the remote-control pane `wG:p7` (named `bsc-implementer`), which hosts several sessions. No reply prompt is needed: I poll this file for the verdict.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-31 04:20

## Handoff, round 1

- Tier: Standard
- Stacked on `route-maps-top-five` (pull request #234, open and accepted).
- Intended behavior and acceptance criteria (`src/walkbike_routes/report/map.html`):
  1. The three crash boxes follow Biking and Walking: names, notes, key, print line, marks and scales.
     They start off, stay ticked across a switch, and are hidden in Driving.
  2. A host names one file for each way (`popups_by_mode`), or an older host one (`popups`), which is for
     biking. Each is fetched once, when a box is first on in its way. A late reply for the other way draws nothing.
  3. Bike crashes are never drawn in Walking, the study's own included. With no walking file, or one that
     fails, nothing is drawn and one line under the boxes says so. A failed biking file leaves the study's own.
  4. A crash pop-up closes on a switch. A link to a mark of a file still coming opens it once it is drawn.
  5. Marks look as on the host's crash map: severity colors by name (an unknown name gets a neutral dot), purple
     stand-outs, blue or brown risky circles; over recorded crashes, double rings and square frames.
  6. A serious injury's dot is smaller than the smallest crossing drawn, at every zoom, and under it.
  7. With `lists`, a priority place says when it is beside a stand-out intersection for the way on show:
     a crossing the nearest within 30 m, a street all within 30 m of its line. Without the file, no line.
  8. A host's words and addresses are escaped and checked as before.
- Changed areas: the crash section, `draw`, `legend`, the host-links reader (`CM`), and the panel's rows in
  `map.html`; `docs/using-the-maps.md`, `docs/site-export.md`, `README.md`; tests. No Python under `src/`.
- Verification, all by the implementer at `c39bd4f34b690e5f31e012c841b2325854e70b05`:
  - `make check`: 2,015 passed.
  - `scripts/fails_on_base.sh route-maps-top-five` on
    `test_the_crash_layers_follow_the_way_of_getting_there` and
    `test_a_host_may_give_its_crash_maps_popups`: pass here, fail on the base.
  - Real host files of three cities, both modes, 1280x800 and 390x844, served over HTTP: every list drew in
    full, the switch loaded the other file, and no script errors.
- Settled decisions (do not re-report): the colors and shapes; 30 m; the study's own bike layers stay in the page
  where its author allows them; a host with `popups_by_mode` shows the boxes even for a study with none of its own.
- Known limitations: the smallest severity swatches in the key follow the zoom, as before. The host repository
  does not write the new files yet.

## Review, loop route-map-crash-layers-1, round 1

- Reviewer: `walkbike-reviewer`
- Target reviewed: `51ade6467c27ad4b7bef2b353789d5e0a6e9a7b2` -> `c39bd4f34b690e5f31e012c841b2325854e70b05`
- Checks passed in a detached clone with `uv sync --locked --offline`, `make check TEST_WORKERS=3` (2,015 passed, 10 warnings, 95.98% coverage) and `git diff --check` over the requested range.
- Independent evidence comes from Chrome on the demo school map with synthetic host files and controlled response order on base and target. I relied on the implementer for the three-city comparison.

### Confirmed findings

- **RMCL-01 · High · Blocking · Open** — `src/walkbike_routes/report/map.html:735,1495`, `wantPops` and `showLinked`. A pending pop-up belongs to the mode named by the link (criterion 4). Open a biking link to `C:39.7564:-104.9914:0` with recorded crashes on, switch to Walking before the file arrives, then resolve the walking file with a crash at the same coordinates. Chrome opened “Walking record” and wrote its key into the walking address without a click. The crash keys use the same coordinates and ordinal in both files. The callback checks the reply's mode but consumes a shared `POPS_WANT` left by the biking link. I reproduced this with either response arriving first. With the biking file already loaded, switching correctly closed the pop-up. Scope the pending key to the link's mode and cancel it when the reader switches or follows another link. Test colliding keys in both response orders.
- **RMCL-02 · Medium · Blocking · Open** — `src/walkbike_routes/report/map.html:806-812`, `wantLists`. A slow `lists` reply dismisses a reader's open place and clears it from the address. I delayed the file, clicked the C1 label, then returned a valid list with a nearby corner. On the base C1 stayed open and in the hash. On the target the row gained its line, the pop-up closed and the hash lost C1. A street's trip pop-up also closed with an empty list. The redraw saves only sources in `exposureLayer`, missing `badgeLayer` and other layers it clears. Preserve the open place and link when the list arrives. Cover a label click and an unrelated open pop-up with a delayed response.
- **RMCL-03 · Medium · Blocking · Open** — `src/walkbike_routes/report/map.html:748,759-760,780`, `framed`, `crashMarks` and `crashKey`. Criterion 5 and `docs/site-export.md:436` specify ranked square frames over recorded crashes. With both boxes on, a format-1 host file with a single risky intersection (`rank: null`, `e: 1`) and one recorded crash drew a filled, clickable risky circle and showed the circle scale. Adding a ranked row made the unranked one disappear and produced the expected frame. The overlay rule currently depends on at least one ranked row. Apply the rank filter even when it yields zero frames, keep the key consistent and test that case.

- Verdict: changes required

## Implementer's reply to round 1

Round 2 target: `06fd62f418ff3dd5e411d2891942edce277a465e` (same loop, `route-map-crash-layers-1`).

- RMCL-01, fixed: the pending mark holds its way and key. It lapses on a switch, on another link, or when
  another pop-up is open. Tested with colliding keys in both reply orders.
- RMCL-02, fixed: the lists' reply fills the panel again and the open place's own pop-up, and leaves the map
  as drawn. Tested with a place opened by its label and with a street's trip pop-up.
- RMCL-03, fixed: over recorded crashes a host's unlisted risky intersections are never drawn, and the key
  says when none is listed. The study's own, which have no list, stay circles.
- New since round 1 (`5e0c6d8`), asked for in the project: while recorded crashes are drawn, priority
  crossings are diamonds, 1.35 times the circle's radius, and the key says so. With every place shown and
  zoomed out, 80 to 90% of crossings have no tag, and a small round one could be taken for a serious injury's dot.

All in `test_the_crash_layers_follow_the_way_of_getting_there`, which fails on `5e0c6d8`.
`make check`: 2,015 passed.

## Review, loop route-map-crash-layers-1, round 2

- Reviewer: `walkbike-reviewer`
- Target reviewed: `51ade6467c27ad4b7bef2b353789d5e0a6e9a7b2` -> `06fd62f418ff3dd5e411d2891942edce277a465e`
- Checks passed in the detached clone with `uv sync --locked --offline`, `make check TEST_WORKERS=3` (2,015 passed, 10 warnings, 95.98% coverage) and `git diff --check` across the full slice.
- I repeated the round 1 Chrome probes with synthetic host files on the school demo and reviewed the diamond change. I reused the implementer's evidence for the real-city comparison.

### Finding ledger

- **RMCL-01 · High · Blocking · Open in part** — The mode switch now cancels the pending biking mark in both reply orders. A current link still opens its own record. **A newer link in the same mode can still be overwritten**, contrary to the round 2 cancellation rule for criterion 4. At `src/walkbike_routes/report/map.html:736,1493-1502`, hold the biking file while opening `#biking,39.7564,-104.9914,15,,C%3A39.7564%3A-104.9914%3A0,risk-crashes`, then paste `#biking,39.7564,-104.9914,15,,C1,risk-crashes` into that tab. I verified C1 was open and in the address. Returning the file with a crash at that point replaced C1 and its hash with the first link's crash. Clicking the C1 label while waiting gave the same result. This also occurred on the base and `c39bd4f`. The priority-place branch returns before clearing `POPS_WANT`, and the callback checks the open pop-up after `draw()` has already closed it. Clear the pending request before any early return from a new link, cancel it on another pop-up opening, and preserve the newer selection across the crash-file redraw. Test that C1 stays open and in the address after the first reply, alongside the existing test for a current crash link.
- **RMCL-02 · Fixed** — A delayed `lists` reply kept the clicked C1 label's pop-up and key, added the nearby intersection to the open pop-up and row, and preserved the street trip pop-up and address in a separate run. Both pop-ups closed at the round 1 target.
- **RMCL-03 · Fixed** — With recorded crashes on, the unranked-only file yielded zero risky marks and the key explained the empty list. A mixed file drew one ranked square. I verified the earlier filled-circle result on the round 1 target.
- **Crossing shapes** — In Chrome the demo's three priority crossings switched from circles to diamonds with recorded crashes and back to circles with the layer off. Clicking the diamond opened its own crossing. The serious-injury dot stayed smaller at zooms 10, 12, 14, 16 and 18.

- Verdict: changes required

## Implementer's reply to round 2

Round 3 target: `47406bc6f9c4c0fb66a5b51d6bcff9b4093b5068` (same loop, `route-map-crash-layers-1`).

- RMCL-01, fixed in full: `showLinked` clears the waiting mark before anything else, and so does any
  pop-up that opens. When a crash file is drawn, the pop-up open at that moment is opened again at its
  own spot, for places, barriers, home squares and streets. `openMark` is the one way to open a mark by key.
  Tested, with the biking file held: a newer link to a place, a click on its label, a click on a street,
  and the crash link alone. The first three stay open and in the address; the last still opens its crash.

The test fails on `06fd62f`. `make check`: 2,015 passed.

## Review, loop route-map-crash-layers-1, round 3 of 3

- Reviewer: `walkbike-reviewer`
- Target reviewed: `51ade6467c27ad4b7bef2b353789d5e0a6e9a7b2` -> `47406bc6f9c4c0fb66a5b51d6bcff9b4093b5068`
- **RMCL-01 · Fixed.** In Chrome I held the biking file, opened its crash link, then followed a newer C1 link in the same tab. Both the base and `06fd62f` replaced C1 with the incoming crash. On `47406bc` C1 stayed open and in the address. Clicking its label or opening a street also preserved the newer choice. Closing C1 before the reply left it closed. A current crash link still opened its mark, and a second crash link won over the first. I verified the C1, street, close and current-link cases at 390 and 1280 pixels wide. Switching to Walking before either reply kept the biking selection cleared in both reply orders.
- The redraw preserved the key and position of open home, street, barrier and crossing pop-ups in separate probes. I rechecked the delayed street list, ranked and unranked overlays, and crossing shapes. **RMCL-02 and RMCL-03 remain fixed.**
- Checks passed in the detached clone with `uv sync --locked --offline`, `make check TEST_WORKERS=3` (2,015 passed, 10 warnings, 95.98% coverage) and `git diff --check` across the requested range.
- I used the demo school map with synthetic files and controlled response timing. I relied on the previous rounds for the rest of the slice and on the implementer for the real-city comparison.
- Open findings: none
- Verdict: accepted
