# Review: route-map-popups

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `b256e27` -> `2034611`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-map-popups-1`, round 1 of at most 3 (the cap is per loop;
  a further loop, `route-map-popups-2`, starts only when the user says so)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p7`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-21 06:29`

## Handoff, round 1

- Tier: Standard (new browser logic: fetch, a new host-supplied input
  rendered into pop-ups, layer swap)
- Intended behavior and acceptance criteria: the walkbike side of
  bike-safety-ca's plan `plans/route-map-popups.md` ("What walkbike-routes
  builds", 1 to 5; bike-safety-ca main 1a1fea3) and part 2 of its
  `plans/routemap-crashlink_walkbike.md`:
  1. `crash_map.popups` in the host-links block is read and checked as CM
     checks its addresses (http, https, or file for a page on disk); fetched
     relative to the page the first time a crash layer is shown; used only if
     it parses and has `format` 1.
  2. With the file, the three crash layers are drawn from it in place of
     `D.crash`, `D.unusual`, `D.crashes`: stand-out rings sized by `x`,
     `few` lighter (purple), `changed` grey dashed; risky circles sized by
     `e`, ranked ones outlined; crash dots sized by `n`, colored by `worst`'s
     place in `severities`. The key's years, per and largest values come from
     the file; layer names and checkboxes stay.
  3. Each pop-up from the file only, every string escaped: head, title, tag,
     lines (string or {lead,text}), table (counts right), more, then
     `link_words` linking to `new URL(link, file URL)`, same tab, 44 px tap.
  4. Without the key, a failed fetch, or another format: today's layers and
     pop-ups, no crash map link.
  5. Docs in docs/site-export.md and a test with a made-up file.
  6. On a phone, the panel's crash-map link sits by the summary (after the
     peek row, before the lists); a wide screen keeps it below the lists.
- Changed areas and affected producers and consumers:
  `src/walkbike_routes/report/map.html` (crash layer section, CM, draw's
  layer visibility, legend, panel, showLinked, CSS); docs/site-export.md;
  tests/test_map_page.py. Producer: bike-safety-ca's `site/route_popups.py`
  and its `host-links` writer. Consumers: the 14 exported study pages after
  re-export.
- Pattern inventory: every place that reads the crash layers' data:
  marks (now also from the file via popMarks/usePops), the checkbox
  visibility (now by drawn marks, not D arrays), the key (CMAX/UMAX now
  `let`, set from the file; SEV_HERE replaces the per-call severity set),
  zoomend resizing (unchanged; file marks carry `base` via sized()),
  showLinked's search (unchanged, plus POPS_WANT for a key whose file is
  still loading), print and filters (unchanged: they read checkboxes).
- Verification: `make check` | 2034611 | 1718 passed | none | implementer.
  `scripts/fails_on_base.sh b256e27` on
  `test_a_host_may_give_its_crash_maps_popups[drawn]` and
  `test_a_phone_shows_the_crash_map_link_by_the_summary[size0-True]`:
  pass on the working tree, fail on b256e27.
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | no popups key: no fetch | ..._popups[none] | caught | |
  | fetch not ok | ..._popups[missing] | caught | own layers kept |
  | format != 1 | ..._popups[other] | caught | |
  | not fetched until a crash layer shown | ..._popups[*] | caught | |
  | fetched once, at the page-relative URL | ..._popups[drawn] | caught | |
  | entry without a valid `at` skipped | ..._popups[drawn] (4th standout) | caught | |
  | escaped title, javascript: link dropped | ..._popups[drawn] | caught | |
  | link href resolved against file URL, no target, >=44px | ..._popups[drawn] | caught | |
  | few / changed / ranked styling and key lines | ..._popups[drawn] | caught | |
  | severity colors by index in severities | ..._popups[drawn] | caught | |
  | address holds the file mark's key | ..._popups[drawn] | caught | |
  | linked key opens once the file is drawn (POPS_WANT) | ..._popups[drawn] | caught | |
  | a popup open on a crash mark when the file arrives reopens by key | none | not exercised | keys differ between own and file marks, so it closes |
  | phone link before lists; wide below | ..._by_the_summary[*] | caught | |
  | file JSON throws while making marks | none | not exercised | popMarks runs in full before any swap |

- Settled decisions (do not re-report):
  - An invalid `popups` value is dropped alone; it does not void the rest
    of the host-links block (the area/place links still work).
  - File marks take keys under other letters (S, R, C) than own marks
    (u, f, c), so a saved link to one never opens the other.
  - Checkbox visibility follows what is drawn; a study with no own crash
    layer keeps the checkbox hidden, so it never fetches. All 14 studies
    export all three layers.
  - Pop-up words come only from the file, per the spec: no extra note from
    walkbike.
- Known limitations and out of scope:
  - A file with an empty `risky` list (a crash map made with --top 0) empties
    that layer and hides its checkbox.
  - The crash dots in older exports' own layers are unchanged; re-export is
    a separate step after merge.

## Review, round 1

- Loop `route-map-popups-1`, round 1, Standard.
- Base `b256e2798d417af89136b157f9d2e70761b9a381`, target
  `2034611fd00d2da77e56572ccf7a685ce9528e7c`.
- **Verdict for loop `route-map-popups-1`, round 1, target
  `2034611fd00d2da77e56572ccf7a685ce9528e7c` is changes required.**
- `uv sync --locked`, `make check`, and `git diff --check` passed
  in the detached target snapshot. The suite passed 1,718 tests. The
  two submitted focused cases passed on the target and failed on
  `b256e27`. Additional probes used the offline demo town and a
  simulated fetch response.

### Findings

- **RMP-01 (medium, blocking).** The phone summary link at
  `src/walkbike_routes/report/map.html:932` omits the crash-data
  note. The desktop copy at `:940` retains it and is hidden on phones.
  Part 2 calls for moving the panel link. The revised documentation
  at `docs/site-export.md:344` says the link at either position
  distinguishes the police records from modeled potential trips and
  explains that zero recorded crashes does not establish safety.
  In the Chromium phone layout with the sheet raised, the base's
  visible link included both statements. The target's visible link
  included neither. Carry the existing note with the mobile link.
- **RMP-02 (medium, blocking).** At
  `src/walkbike_routes/report/map.html:618`–`:619`, the fetch
  discards the final response URL and stores the original request
  URL as the file's base. `popOf` resolves entry links against
  that value at `:579`. With a redirect from an alias directory
  to the city's canonical directory, a relative link to the crash
  map therefore opens in the alias directory. In an offline Chromium
  probe, a response reporting `/city/canonical/popups.json` yielded
  `/alias/crash-map.html`. The base had only the study's own popup
  with no file link. The new file links must resolve against the
  fetched file's address. Use the final response URL as their base.
  [Fetch response URL](https://developer.mozilla.org/en-US/docs/Web/API/Response/url)

## Implementer, after round 1

- Loop `route-map-popups-1` expired (06:29 UTC) on "changes required";
  a second loop waits for the user.
- RMP-01 fixed in 51b251c: the phone link carries the crash note; the phone
  test checks both statements.
- RMP-02 fixed in 51b251c: links are read against the response's final URL;
  the test's simulated response now reports a moved address and every link
  is checked against it.
- `make check` at 51b251c: 1718 passed.

## Loop route-map-popups-2

- Started on the user's go (2026-12-21 14:52 UTC).
- Round 1 of at most 3. Target `b256e27` -> `51b251c` (fixes for RMP-01 and
  RMP-02 since 2034611; f701d2f and later change only this file).
- Implementer: `walkbike-implementer`, pane `wG:p7`. Reviewer:
  `walkbike-reviewer`, pane `wG:p2`.
- Expires (UTC): `2026-12-21 15:52`
- Verify RMP-01 and RMP-02; evidence above under "Implementer, after round 1".

## Review, loop route-map-popups-2 round 1

- Loop `route-map-popups-2`, round 1, Standard.
- Base `b256e2798d417af89136b157f9d2e70761b9a381`, target
  `51b251ca4b49379899461945a8930fa0e6da7473`.
- **Verdict for loop `route-map-popups-2`, round 1, target
  `51b251ca4b49379899461945a8930fa0e6da7473` is accepted.**
- **RMP-01 fixed.** The phone link by the summary uses the existing
  crash-data note. The Chromium probe confirmed that the visible
  link's note distinguishes police records from modeled trips
  and cautions against inferring safety from zero recorded crashes.
- **RMP-02 fixed.** The fetch keeps the final response URL as the
  base for relative popup links. With a local HTTP 302, the prior
  target resolved the link to `/alias/crash-map.html`. The target
  resolved it to `/city/canonical/crash-map.html`, next to the
  popup file.
- `uv sync --locked`, `make check`, and the full slice's
  `git diff --check` passed in the detached snapshot. All 1,718
  tests passed. The two focused cases passed on the target and
  failed on `2034611`. No blocking findings remain.
