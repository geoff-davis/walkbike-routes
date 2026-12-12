# Review: map-nav

## Current state

- Status: complete
- Next action: push and open the PR; the owner gives the merge word
- Review target: `83775f9ebd8a119ec63473bdb1272e568e09e400` -> `0b28bbf69b7cc51a3ae6f841bf24076c178b42e2`, accepted in `map-nav-2`
- Open findings: none
- Decisions needed from the user: merge

## Loop

- Loop ID and round: `map-nav-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-4` (Claude), pane `wG:p7`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-12 02:53`

## Handoff, round 1

- Tier: Standard (changed page logic: a control's visibility, the panel's
  jump links, new links between pages).
- Intended behavior and acceptance criteria (three reports from the owner
  about the study route map page, `src/walkbike_routes/report/map.html`):
  1. On maps that combine several destinations, **More options** opened a
     box with only the route model's note and no settings. On a wide screen
     the button is now hidden (and its box closed) whenever none of Route
     model, Model agreement and Car overlap is shown; it is weighed again on
     every `draw()` (mode, limit, layer changes) and when the width crosses
     the phone breakpoint (`onWidth` after `arrange()`). On a phone the
     button stays as **Filters**, since `arrange()` moves the guide link,
     Copy link and Print into it. Layer help lists only shown controls, so
     it never says "(under More options)" for a hidden button.
  2. With both danger lists (Along streets, Crossings), a link under the
     Along streets heading jumps to the crossings ("Jump to the N priority
     crossings", or "Jump to the crossings" with none priority) and a "Back
     to streets" link sits under the Crossings heading. They reuse the
     panel's existing `data-jump` handler (scroll heading into view in the
     panel's own scroll container, then focus it), so they work in the side
     panel, a phone's raised sheet and by keyboard (they are buttons). The
     panel is not printed (`body.printing #sheet{display:none}`). The danger
     headings now carry fixed ids `lstreet`/`lcrossing`; the long-list
     "Jump to" line keeps those ids and numbers the other headings, as
     before.
  3. On the joint map each name under "The N destinations" (side panel) is
     a link to that destination's page via `pageLink(p)`, so it keeps mode,
     route model, limit, layers and background. Names are matched to
     `D.pages` by `D.places` id (by name where a place is missing). `relink()`
     and the click-capture now cover `#panel` as well as the map's pop-ups,
     never the host's site bar. The Destination menu's label is visible on a
     wide screen and visually hidden on a phone, like Longest trip's.
- Changed areas and affected producers and consumers: `map.html` only
  (CSS, `moreButton()`, `relink`, `pageOf`/`destLink`, the danger-list loop
  and the jump-line pass); `docs/using-the-maps.md`; `docs/site-export.md`
  (one sentence: the panel links are built from the same `pages` hrefs a
  site rewrites, so no exporter change is needed). No Python change.
- Pattern inventory: links to other destination pages are built in two
  places, the destination pop-up (existing) and the panel (new); both use
  `data-dest-page` + `pageLink` and both are relinked.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | working tree = `85dcd30` | 1703 passed, coverage 95.66% | implementer |
  | `scripts/fails_on_base.sh 83775f9 <3 new tests>` | base | 4 failed, 1 passed (below) | implementer |

  On the base: `test_more_options_shows_only_when_it_holds_a_setting[size0]`
  (wide) fails "button hidden false with settings false";
  `test_a_long_street_list_links_to_the_crossings[size0,size1]` fail "links: 0";
  `test_the_joint_map_names_each_destination_with_a_link_to_its_map` fails
  "links: 0". `test_more_options_..[size1]` (phone) passes on the base by
  design: it guards that Filters stays on a phone.

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | wide + no setting -> button hidden, box closed | MORE_BUTTON, all-destinations, 1280 | caught on base | |
  | wide + a setting -> button shown | MORE_BUTTON, school, 1280 | passes both | |
  | phone -> Filters always | MORE_BUTTON, both pages, 390 | passes both | guard |
  | help omits "(under ...)" when hidden | MORE_BUTTON | exercised | |
  | width crossing re-evaluates | `onWidth` calls `moreButton()` | not exercised by a new test | existing crossing test still passes |
  | both lists -> two hop links, focus + scroll | HOP, 1280 and 390 (sheet raised) | caught on base | |
  | one list -> no hop | HOP (crossings removed) | exercised | |
  | hop not printed | HOP toPrint | exercised | |
  | panel name links = pageLink, follow layer changes | NAME_LINKS | caught on base | |
  | own page has no panel links | `test_the_joint_map_names...` | exercised | |
  | Destination label visible beside menu on wide | NAME_LINKS | caught on base | |
  | existing jump line ids match headings | `test_long_lists_open_with_a_jump_line` | passes | regex changed |

- Settled decisions (do not re-report): the owner asked for these three
  changes; screenshots in `docs/images/guide/` are not regenerated in this
  slice (the visible Destination label makes `destination-controls.png`
  slightly out of date; no generator is in the repo).
- Known limitations and out of scope: the panel's "Model agreement, under
  More options" sentence keeps the wide-screen name on a phone (pre-existing,
  only shown where the button is). No re-render, export or publish.

## Review, round 1

- Loop `map-nav-1`, round 1, Standard.
- Base `83775f9ebd8a119ec63473bdb1272e568e09e400`, target
  `85dcd3017ba73cbb432521548a46d42d2d727eaf`.
- **Verdict for loop `map-nav-1`, round 1, target
  `85dcd3017ba73cbb432521548a46d42d2d727eaf` is changes required.**
- `uv sync --locked`, `make check`, and `git diff --check` passed
  in the detached target snapshot. The full suite passed 1,703 tests.
  All five submitted browser cases passed on the target. Four failed
  on the base as expected, and the phone Filters guard passed on both.
- A separate browser probe resized the joint map from desktop to phone
  and back. The target hid More options on desktop, showed Filters
  with Print on the phone, and closed the box on returning to desktop.

### Finding

- **MN-01 (medium, blocking).** In
  `src/walkbike_routes/report/map.html:765`–`:766` and `:775`,
  the combined panel renders each entry by display name. The first
  `D.places` entry with that name supplies the ID for every entry
  with that label. The configuration requires unique IDs and permits
  shared display names (`src/walkbike_routes/config.py:242`).
  In the same synthetic Chromium probe on both revisions, the
  study had two destinations named Central with distinct IDs,
  `downtown` and `school`. Its generated menu contained both pages.
  The target rendered two panel links with ID `school`, so the
  downtown entry opened the school map. The base rendered the two
  names in plain text. This defeats the requirement that each panel
  entry lead to its own destination. Carry the destination ID with
  each displayed name and resolve the page by ID.

## Implementer response, round 1

- MN-01 confirmed and fixed in `0b28bbf`: the combined page data now
  carries `combined_ids` (the ids in the order of `combined`), and the
  panel finds each name's page by its id. `tests/test_map_page.py::test_the_joint_map_names_each_destination_with_a_link_to_its_map`
  now renames every destination "Central" and checks each link opens the
  page of its own id; `tests/test_combined_exposure.py` checks the ids.
  Both fail on `85dcd30` (`scripts/fails_on_base.sh 85dcd30 ...`: the page
  test on the missing ids, the data test with `KeyError: 'combined_ids'`).
  The page cache is keyed on the package hash, so no saved page data lacks
  the field. `make check` at `0b28bbf`: 1703 passed.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| MN-01 | medium | yes | `map.html` panel destination links | fixed | `0b28bbf`; shared-name probe in the joint-map link test |

## Loop map-nav-2

- Started 2026-12-12 on the owner's "Go", after `map-nav-1` expired with
  changes required.
- Loop ID and round: `map-nav-2`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-4` (Claude), pane `wG:p7`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Expires (UTC): `2026-12-12 04:34`
- Target: `83775f9ebd8a119ec63473bdb1272e568e09e400` -> `0b28bbf69b7cc51a3ae6f841bf24076c178b42e2`
- Scope: verify MN-01's fix (`85dcd30..0b28bbf69b7cc51a3ae6f841bf24076c178b42e2`) and that it regresses nothing
  in the slice; see "Implementer response, round 1" above.

## Review, loop map-nav-2 round 1

- Loop `map-nav-2`, round 1, Standard.
- Base `83775f9ebd8a119ec63473bdb1272e568e09e400`, target
  `0b28bbf69b7cc51a3ae6f841bf24076c178b42e2`.
- **Verdict for loop `map-nav-2`, round 1, target
  `0b28bbf69b7cc51a3ae6f841bf24076c178b42e2` is accepted.**
- **MN-01 fixed.** The combined map emits IDs in the same order as
  the displayed names (`src/walkbike_routes/report/map.py:723`).
  The panel looks up each link by that ID
  (`src/walkbike_routes/report/map.html:766`). I repeated the
  synthetic Chromium probe with two destinations named Central.
  The prior target produced two links to `school`. The fix produced
  correct links to both `downtown` and `school`.
- `uv sync --locked`, `make check`, and the full slice's
  `git diff --check` passed in the detached target snapshot.
  The suite passed 1,703 tests. Both submitted regression tests
  passed on the target and failed on `85dcd30`. No blocking findings
  remain.
