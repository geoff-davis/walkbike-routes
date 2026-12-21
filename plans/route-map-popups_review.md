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
