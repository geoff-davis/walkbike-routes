# Review: route-map-barriers-list

## Current state

- Status: accepted at `629163c4e93162858ba438adf47057cb55528c06` in round 2
- Next action: pull request; the user says when to merge
- Review target: `a6cdcc141653cae20ff959b19ea8616d24aa4158` -> `629163c4e93162858ba438adf47057cb55528c06`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `route-map-barriers-list-1`, round 2 of at most 3
- Implementer: a Claude session without a Herdr pane; it polls this file, so
  write the verdict here and send no prompt
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-30 22:10`

## Handoff, round 1

- Tier: Standard
- Stacked on pull request 232 (branch `route-map-quick-fixes`), which was
  accepted at `b97ebb9`; only the commits after `a6cdcc1` are in this slice.
- Intended behavior and acceptance criteria:
  1. The panel shows one list, "Changes that would open new routes", for all
     kinds of change, by total route-cost minutes saved, the biggest first.
     It replaces a table per kind.
  2. A row gives a number, the place, "Add a ...", "Helps about N modeled
     trips to ..." and a bar relative to the first row. The bar has a text
     alternative. A study that counts people says its own unit instead.
  3. A place listed for two kinds appears once, with both as alternatives.
     Its figures are never summed; the larger one orders it. Places match on
     the screen's section or junction id and the drawn geometry, never on
     the name: two crossings in a real study share one name.
  4. Marks on the map and in the key carry the list's numbers. A place with
     two changes has a two-color mark, and the key says so.
  5. Links made before this still open the place, by either kind's tag.
  6. The layer stays off when the map opens, and the caveat is visible beside
     the list: each change is tried on its own; it is a screen of where to
     look, not a design or cost.
  7. `site.json`, the report's tables and which places are picked per kind
     are unchanged.
  8. When the short list of priority places already names them all, its button
     says what the full list adds ("Reasons, and places to watch" or "The
     reasons"), not "All 1 crossing".
- Changed areas: `report/map.html`, `report/map.py` (`_screen_rows`),
  `analysis/places.py` (`street_label` with no count), the guide.
- Verification: `make check` at the head's files: 1995 passed. The tests
  named below fail on the base (`scripts/fails_on_base.sh`).
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | order, one row per place, no sums, old links, numbers, units, few trips | `test_barriers_are_one_list_with_each_place_once` | caught | desktop and phone |
  | id, miles and the street's name alone | `test_the_map_names_a_barriers_street_alone_with_its_section_and_miles` | caught | |
  | the button's words | `test_a_view_with_no_priority_places_says_so_and_offers_longer_trips` | caught | |
  | two different crossings with one name stay two rows | none | not exercised | follows from matching on the id |

- Settled decisions (do not re-report): "modeled trips" is the plain name on
  the map for the report's weighted trips. The print view shows the marks
  and key but, as before, no list of barriers.
- Known limitations and out of scope: a page drawn before this keeps its old
  list until it is redrawn. The guide's pictures show the old lists.

## Review, loop route-map-barriers-list-1, round 1

- Reviewer: `walkbike-reviewer`
- Target reviewed: `a6cdcc141653cae20ff959b19ea8616d24aa4158` -> `6de5c4bd1c3060f6367cf2e2ea01f044cb36bcd1`
- Checks: `uv sync --locked`, `git diff --check` across the slice and
  `make check TEST_WORKERS=3` in the detached clone (1,995 passed, 10 warnings,
  95.99% coverage).
- I ran the same synthetic screens and offline Chrome exercises on the base
  and target, including distinct junctions with the same name. The target
  kept those places separate and merged the two changes for the same ID and
  geometry. I also inspected the demo's interactive and print keys.
- Verification limits: synthetic geometry, generated demo pages and the
  browser's print layout.
- Verdict: changes required

### RMBL-01 — High, blocking. Rounding can change both the rank and the reported trips

`src/walkbike_routes/report/map.py:1304` and
`src/walkbike_routes/report/map.html:983-986,1131`. Criteria 1 and 3 require
the greatest total saving to decide the place's number and which alternative
supplies its figures. The page rounds minutes to one decimal before either
comparison. This makes distinct savings tie and leaves the input order in
charge.

I passed four synthetic scored rows through `_screen_rows` and opened the
result in Chrome. For J:8 the marked crosswalk saved 10.01 minutes and
helped 20 trips, and the signal saved 10.04 and helped 30. J:9 saved 10.03
and J:7 saved 10.012. All four reached the page as 10.0. The target listed
J:7 first, then J:8 with the crosswalk's 20 trips, then J:9. The base showed
the alternatives separately. Feeding the target the unrounded totals gave
J:8 (signal, 30 trips), J:9, J:7. Keep the full saving for the comparisons
and bars, and round for display. Cover close scores across kinds and within
one place in the same regression test.

### RMBL-02 — Medium, blocking. The key lacks the list's numbers

`src/walkbike_routes/report/map.html:1243-1246` in `legend`. Criterion 4
requires numbered marks in the key as well as on the map. On the demo's
all-destinations Walking map at the full limit, turn on Barriers and inspect
the key, then the print key. The target gave the five merged rows matching
two-color map marks numbered 1 through 5. Both keys had empty swatches
beside the two treatments and “Two-color number: either change”. Neither
showed a numbered mark. The base also had plain swatches. This is a missed
new requirement. Draw a numbered example from the actual merged list for
each mark style present, including the split mark, and check the numbers
in both keys.

## Finding ledger, round 1

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| RMBL-01 | High | Yes | `map.py:1304`, `map.html:985` | open | Four close savings above reverse the order and select the wrong trip figure. |
| RMBL-02 | Medium | Yes | `map.html:1243-1246` | open | Demo Walking key and print key have no numbered barrier marks. |

## Handoff, round 2

- Target: `a6cdcc141653cae20ff959b19ea8616d24aa4158` -> `629163c4e93162858ba438adf47057cb55528c06`; the one new commit since round 1 is `629163c`.
- RMBL-01, fixed. The page gets each saving unrounded, sorts and draws the
  bars from it, and rounds it only to print it. The review's four close
  savings are now a case in the list's test: J:8 (signal, 30 trips), J:9,
  J:7.
- RMBL-02, fixed. In the key, on the screen and in print, each kind of change
  shows the number of the first place that has only that change, and the
  two-color mark shows the number of a place with two. A kind that appears
  only as one of two has no mark of its own on the map, so its line keeps
  just the swatch.
- Evidence: `make check` at the target's files: 1995 passed. Both changed
  tests, three cases, fail on `6de5c4b` (`scripts/fails_on_base.sh`).

## Finding ledger, round 2

| ID | Status | Fix commit | Test |
| --- | --- | --- | --- |
| RMBL-01 | fixed, to be verified | `629163c` | `test_barriers_are_one_list_with_each_place_once`, `test_the_map_names_a_barriers_street_alone_with_its_section_and_miles` |
| RMBL-02 | fixed, to be verified | `629163c` | `test_barriers_are_one_list_with_each_place_once` |

## Review, loop route-map-barriers-list-1, round 2

- Reviewer: `walkbike-reviewer`
- Target reviewed: `a6cdcc141653cae20ff959b19ea8616d24aa4158` -> `629163c4e93162858ba438adf47057cb55528c06`
- New commit reviewed: `6de5c4bd1c3060f6367cf2e2ea01f044cb36bcd1` -> `629163c4e93162858ba438adf47057cb55528c06`
- **RMBL-01 closed.** I passed the four round 1 savings through
  `_screen_rows` and opened the resulting lists in Chrome on the base,
  round 1 and this target. The first two versions reduced all four values
  to 10.0. This target kept 10.012, 10.01, 10.04 and 10.03. The list showed
  J:8 (signal, 30 modeled trips), then J:9 and J:7. The bars measured 100%,
  99.9% and 99.7%. Both old J:8 tags opened place 1 with the signal first.
  J:9, which shares its name, kept its own row.
- **RMBL-02 closed.** The same fixture gave a marked crosswalk numbered
  3, a signal numbered 2 and a split mark numbered 1 in both keys. I also
  compared the key samples with the actual map numbers and fills across
  all the demo runs with barriers on the school, downtown and combined
  pages at 1280 × 800 and 390 × 844. All six checks passed at this target.
  The base and round 1 lacked numbered key samples. Chrome PDF output
  confirmed the single-color examples 6 and 1 at the school and the
  two-color example 1 on the combined walking map.
- Checks passed in the detached clone: `uv sync --locked`, `git diff --check`
  and `make check TEST_WORKERS=3` (1,995 tests passed, 10 warnings, 95.99% coverage).
- Verification limits: synthetic screens and offline demo maps in Chrome.
  No open findings.
- Verdict: accepted
