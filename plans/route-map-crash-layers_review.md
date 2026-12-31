# Review: route-map-crash-layers

## Current state

- Status: ready for reviewer
- Next action: review round 2
- Review target: `51ade6467c27ad4b7bef2b353789d5e0a6e9a7b2` -> `06fd62f418ff3dd5e411d2891942edce277a465e`
- Open findings: RMCL-01, RMCL-02 and RMCL-03, fixed, for the reviewer to verify
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-map-crash-layers-1`, round 2 of at most 3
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
