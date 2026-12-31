# Review: route-map-crash-layers

## Current state

- Status: ready for reviewer
- Next action: review round 1
- Review target: `51ade6467c27ad4b7bef2b353789d5e0a6e9a7b2` -> `c39bd4f34b690e5f31e012c841b2325854e70b05`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-map-crash-layers-1`, round 1 of at most 3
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
