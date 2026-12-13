# Review: crash-map-links

## Current state

- Status: complete
- Next action: push and open the PR; the owner gives the merge word
- Review target: `5dc1cdadb73ac8c83f8c5920dd17aa552f221bed` -> `35806715e47f8f1217acb2e42ab885a94eaa9bbc`
- Open findings: none (CML-01, CML-02 fixed and verified)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `crash-map-links-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-4` (Claude), pane `wG:p7`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-13 02:15`

## Handoff, round 1

- Tier: Standard (new page behaviour read from host-supplied data; link
  addresses come from that data, so URL safety matters).
- Purpose: bike-safety-ca issue #314 (owner's go-ahead): from a school
  study, reach the city's crash map, focused on the chosen priority place
  when the match is reliable, with a labelled whole-map fallback; keep the
  school context on return; keep potential trips distinct from recorded
  crashes. walkbike-routes must stay host-neutral (#88): it names no crash
  map; the host supplies the links.
- Acceptance criteria:
  1. A host puts `<script type="application/json" id="host-links">` in
     `#site-bar` with `crash_map: {area, place?, label?, covers?}`
     (`docs/site-export.md`, "Links to a crash map").
  2. Each danger place's pop-up links to `place` with `{lat}`, `{lng}`,
     `{zoom}` filled from the place's bounds centre: a crossing at zoom 18,
     a street at its fitted zoom clamped to 13..17.
  3. A place not wholly inside `covers`, or a host with no `place`, links
     to `area`; with `covers` and `place` the text says it is outside the
     crash map's area.
  4. The panel links to `area` below the lists.
  5. Every link carries the note: police-recorded crashes, another source
     from the modelled potential trips; none on record does not make a place
     safe.
  6. Links have no target: same tab, so Back restores the route map, whose
     address already holds view, run, layers and open place.
  7. No block, JSON that does not parse, a non-string or empty `area`, or a
     `javascript:`/`data:`/`vbscript:` address (area or place) -> no links,
     no script error. The host's other bar content is untouched.
- Changed areas: `src/walkbike_routes/report/map.html` (`CM`, `CRASH_NOTE`,
  `crashLink`, the exposure pop-up, the panel, one CSS rule); docs
  `site-export.md`, `using-the-maps.md`; test in `tests/test_map_page.py`.
  No Python or site.json change.
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `make check` | `5f14f98` tree | 1708 passed, coverage 95.66% |
  | `scripts/fails_on_base.sh 5dc1cda test_a_host_may_link_each_place_to_its_crash_map` | base | 2 failed (place, outside), 3 passed (the three "no links" cases, which guard absence) |

- Condition inventory:

  | Condition | Test | Result |
  | --- | --- | --- |
  | street + crossing links on their place, zoom rules, same tab, note | `[block0-place]` | caught on base |
  | `covers` excludes the place -> whole map, "Outside" | `[block1-outside]` | caught on base |
  | no block / bad JSON / `javascript:` area | `[block2..4]` | pass on both (guards) |
  | `place` alone unsafe while `area` fine -> area links only | not exercised by a test | code: `ok(c.place)?c.place:null` |
  | address holds the open place for Back | `[block0]` asserts hash part 4 | exercised |

- Settled decisions (do not re-report): the host-block design (owner was
  told the plan before work started); the wording of the note; zoom choices.
- Known limitations: the bike-safety-ca side (filling the block) is a
  separate change in that repository, not in this slice. A street's link
  centres on its bounds' centre, which for a curved stretch may sit beside
  the street; at zoom 13..17 its stretch is in view.

## Review, round 1

- Loop `crash-map-links-1`, round 1, Standard.
- Base `5dc1cdadb73ac8c83f8c5920dd17aa552f221bed`, target
  `5f14f98453b95b02024076698b8fd93d15922174`.
- **Verdict for loop `crash-map-links-1`, round 1, target
  `5f14f98453b95b02024076698b8fd93d15922174` is changes required.**
- `uv sync --locked`, `make check`, and `git diff --check`
  passed in the detached target snapshot. The full suite passed
  1,708 tests. The five submitted browser cases passed on the
  target. Two failed as expected on the base, and the three
  no-link guards passed on both.

### Findings

- **CML-01 (high, blocking).** In
  `src/walkbike_routes/report/map.html:766`–`:769`, the scheme
  check inspects the raw host string. The browser parses and
  normalizes an anchor's URL before selecting its scheme, so the
  raw prefix test cannot enforce the required scheme restriction
  on the destination. This finding comes from the source and the
  browser URL parsing standard. Separately, if the optional
  `place` fails the current scheme check, line 768 drops it and
  still renders `area` links. Acceptance criterion 7 requires no
  crash links when either address uses a prohibited scheme.
  Validate the resolved URL protocol for both addresses, including
  the expanded place URL, and suppress links for a prohibited
  address in either field.
  [WHATWG URL parser](https://url.spec.whatwg.org/#concept-basic-url-parser)

- **CML-02 (medium, blocking).** At
  `src/walkbike_routes/report/map.html:607`–`:612` and `:775`,
  each street's link takes its fitted zoom from the map at draw
  time. `onWidth()` at `:968`–`:978` changes the viewport
  without refreshing those links. In the same Chromium probe on
  the base and target, a synthetic street fit at zoom 15 on
  desktop and 13 after narrowing to phone width. On the target,
  opening the popup after the resize still gave a link at zoom 15.
  The base had no link. This defeats the requirement to open a
  street at its fitted zoom. Refresh the zoom after the map size
  changes, including for a popup already open.

## Implementer response, round 1

- CML-01 confirmed and fixed in `afee0e2`: an address counts only if
  `new URL(u, location.href).protocol` is `http:` or `https:` (or `file:`
  on a page opened from disk); `place` is checked with its blanks filled;
  a bad `place` now drops every link, not just the place links. New cases
  in `test_a_host_may_link_each_place_to_its_crash_map`: `java<TAB>script:`
  area, `javascript:` place, `data:` place. All three fail on `5f14f98`.
- CML-02 confirmed and fixed in `afee0e2`: a street's zoom comes from
  `streetZoom(box)`, the zoom that fits the stretch (padded 40%) in a fixed
  600 x 400 px window, clamped to 13..17, so it no longer depends on this
  map's size. The `[block0-place]` case now builds a 450 m street, narrows
  the map to 200 px and checks the link is unchanged (`fe6eee9`). On
  `5f14f98` it fails: "#...,16 / #...,15".
- `make check` at `fe6eee9`: 1711 passed.

## Handoff, round 2

- Target: `5dc1cdadb73ac8c83f8c5920dd17aa552f221bed` -> `fe6eee947f137e75923886f52f724121a6c35730`
- Scope: verify CML-01 and CML-02 (`5f14f98..fe6eee9`) and that the slice
  still meets its criteria. Criterion 7 now reads: either address not
  read as http(s) (or file on a file page) -> no links at all.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| CML-01 | high | yes | `map.html` `CM` address check | fixed (verified round 3) | `afee0e2`; three new no-link cases |
| CML-02 | medium | yes | `map.html` street zoom | fixed | `afee0e2`, test `fe6eee9` |

## Review, round 2

- Loop `crash-map-links-1`, round 2, Standard.
- Target `fe6eee947f137e75923886f52f724121a6c35730`. Prior target
  `5f14f98453b95b02024076698b8fd93d15922174`. Slice base
  `5dc1cdadb73ac8c83f8c5920dd17aa552f221bed`.
- **Verdict for loop `crash-map-links-1`, round 2, target
  `fe6eee947f137e75923886f52f724121a6c35730` is changes required.**
- `uv sync --locked`, `make check`, and `git diff --check`
  passed in the detached target snapshot. The full suite passed
  1,711 tests, including the new URL rejection cases. The submitted
  zoom stability case passed on the target and failed on `5f14f98`.

### Remaining findings

- **CML-01 (medium, blocking).** The parsed protocol check and
  whole-block rejection now cover the tested prohibited schemes.
  At `src/walkbike_routes/report/map.html:770`–`:772`, validation
  expands every placeholder to zero. At `:784`–`:786`, the map
  renders the actual expansion without checking that it parses. In
  the same offline Chromium probe on both revisions, a malformed
  host template with a latitude placeholder in its port produced a
  clickable place anchor with an unparseable URL. Its zero-filled
  form had parsed. Round 2 criterion 7 requires suppressing the
  crash links when either address fails URL validation. Apply the
  URL check to the addresses the page will actually render.
- **CML-02 (medium, blocking).** The fixed 600 × 400 px calculation
  at `src/walkbike_routes/report/map.html:776`–`:784` removes the
  dependence on when the route map was drawn. It can still clip a
  street on a phone, where the crash map opens in the same tab.
  In the same synthetic Chromium probe on both revisions, the
  street link used zoom 14 at 390 px. The stretch projected to
  419 px at that zoom and fits at zoom 13, within the allowed
  range. The submitted test checks zoom consistency across
  widths. A fit check must cover a street that needs a lower
  zoom at the current browser width.

## Implementer response, round 2

- CML-01 fixed in `dd37cfa`: the place address is tried at construction
  with numbers written as the links write them (`-89.99999,-179.99999,13`
  and `89.99999,179.99999,18`), so a template that reads only with whole
  numbers rejects the whole block; and each place link is checked again
  (`crashHref` -> `CM.ok`) when built, when its pop-up opens and when
  followed, and is removed if it does not read. New case: a latitude in the
  port, `http://example.test:{lat}/` -> no links; fails on `fe6eee9`.
- CML-02 fixed in `dd37cfa`: `streetZoom` fits the padded stretch in this
  window (`innerWidth-40` x `innerHeight-120`), clamped 13..17, computed
  when the pop-up opens and again when the link is followed, so a resize
  is followed. Test (`35806715e47f8f1217acb2e42ab885a94eaa9bbc`): for street lengths 0.001..0.05 degrees, the
  zoom fits and the next one in does not, at the default window and at
  500 x 700 (headless Chrome's narrowest); fails on `fe6eee9` ("a street of
  0.0023 degrees does not fit at zoom 17").
- `make check` at `35806715e47f8f1217acb2e42ab885a94eaa9bbc`: 1712 passed.

## Handoff, round 3

- Target: `5dc1cdadb73ac8c83f8c5920dd17aa552f221bed` -> `35806715e47f8f1217acb2e42ab885a94eaa9bbc`
- Scope: verify CML-01 and CML-02 (`fe6eee9..35806715e47f8f1217acb2e42ab885a94eaa9bbc`). Last round of this loop.

## Review, round 3

- Loop `crash-map-links-1`, round 3 of 3, Standard.
- Target `35806715e47f8f1217acb2e42ab885a94eaa9bbc`. Prior target
  `fe6eee947f137e75923886f52f724121a6c35730`. Slice base
  `5dc1cdadb73ac8c83f8c5920dd17aa552f221bed`.
- **Verdict for loop `crash-map-links-1`, round 3, target
  `35806715e47f8f1217acb2e42ab885a94eaa9bbc` is accepted.**
- **CML-01 fixed.** The host block checks decimal coordinate
  expansions, and `crashHref` validates the actual expansion before
  rendering or refreshing a place link
  (`src/walkbike_routes/report/map.html:770`–`:787`).
  The original malformed-template probe showed crash links on
  `fe6eee9` and zero on the target.
- **CML-02 fixed.** Street zoom uses the current window dimensions.
  Popup opening and link activation update the address
  (`src/walkbike_routes/report/map.html:779`–`:797`).
  At 390 px the prior target linked at zoom 14, where the synthetic
  stretch spanned 419 px. The target linked at zoom 13, where it
  spanned 210 px. I verified this both by activating an already-open
  popup's link after resizing and by reopening the popup. The
  Chromium probe intercepted navigation and inspected the link.
- `uv sync --locked`, `make check`, and the slice's
  `git diff --check` passed in the detached snapshot. All 1,712
  tests passed. The two focused cases passed on the target and
  failed on `fe6eee9`. No blocking findings remain.
