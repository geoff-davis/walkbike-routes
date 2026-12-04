# Review: model-details

## Current state

- Status: complete, accepted at `905e730`
- Next action: none
- Review target: `c5080de` -> `905e730`
- Open findings: none (MD-1 fixed and verified)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `model-details-1`, round 2 of at most 2
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 21:20

## Handoff, round 1

- Tier: Standard. The map's side panel is reordered and its wording about
  Model agreement changes; no figure is computed differently.
- Base: `c5080de` is `origin/main`. One commit, `64141c0`: the map
  page (`src/walkbike_routes/report/map.html`), its tests, the guide and
  its pictures, and the script that takes them.
- Intended behavior and acceptance criteria (issue #97):
  1. The panel shows the headline figures and the notes on trips, then
     the lists of the layers that are on (Where routes meet risk,
     Barriers), then a closed **Model details**, then How this map is
     made and Sources. No table of figures comes before the lists.
  2. Model details holds, for one destination: the route model in use by
     its name and title with the link to how it works, the reach by time
     band, the routes average, the expected trips with the curve's name,
     and, when the mode has more than one route model at the limit shown,
     the comparison table (which names the limit when it is a shorter
     one). With one model it says there is none to compare. On the map of
     every destination it holds the route model only.
  3. Model details stays open once opened while the map is redrawn, and
     is open on a printed page, as How this map is made is.
  4. The routes average is labelled "Routes per starting point, on
     average", and a line under the table says the model can split a
     starting point's trips among several routes and that a starting
     point is a home or a group of residents counted at one place.
  5. Model agreement is described, in the checkbox's note, the key, Model
     details and the guide, as agreement among the route models tested
     for the mode and time limit shown: grey for streets in the busiest
     10% of streets with trips under every model, orange under only some.
     "How sure the map is" and "a safer bet" are gone. The 10% is stated
     in the key.
  6. Route model names are unchanged (issue #94 has them).
- Evidence:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `uv run pytest tests/test_map_page.py tests/test_report.py -k "model_details or ahead_of or links_the_route_model"` | `c5080de` map page, new tests | 3 failed | implementer |
  | `make check` | `64141c0` | 1226 passed, coverage 95.93% | implementer |

  - New tests: `test_the_panel_lists_results_ahead_of_model_details` (one
    route model, cycling at a shorter limit, and the map of every
    destination) and
    `test_model_details_compares_route_models_and_explains_agreement` (a
    new fixture with two walking models and one cycling model, at the
    full and a shorter limit).
  - By hand on a real study with three route models for each of walking
    and cycling, at the full limit and at 10 minutes: Model details is
    closed, the lists come first, the comparison names each model and the
    limit, and the agreement note and curve name are present.
- Settled decisions:
  - The reach by time band and "connected at any time" rows go in Model
    details with the rest, so that nothing but the headline figures
    stands ahead of the lists.
  - The route model line moves from the panel's foot into Model details
    as text, where a touch screen can read it.
  - The key's Model agreement entry now uses the same lookup as the map
    (`r.agree||r.mode`); it used `r.mode`.
- Known limitations:
  - The orange swatch in the key is solid; the map draws orange dashes.
    Unchanged by this commit.
  - Help next to the controls and lists is issue #98, not this slice.

## Reviewer verdict, loop model-details-1, round 1

- Loop `model-details-1`, round 1. Standard tier, unchanged.
- Target `c5080de29214a4c22846044bb5fd64caf9d3f7d3` to
  `64141c06f1605160d0b0d9228b83625e61a09434`.
- **Changes requested.** MD-1 blocks acceptance criterion 5.

### MD-1. The key omits the scope of Model agreement

- P2, blocking. `src/walkbike_routes/report/map.html:446`.
- On a destination with two walking models, enable Model agreement
  and open the key. Switch from the full time limit to a shorter
  one. The key says “under every route model tested” and “under only
  some of them” in both views, with no indication that the comparison
  uses only the tested models for the selected mode and time limit.
  Criterion 5 requires that scope in the key itself.
- In the same Chromium probe on both revisions, the demo school
  changed from `walk` at 20 minutes to `walk@5` at 5 minutes. The
  number of agreement lines changed from 22 to 2. The scope was
  absent from the base key and remains absent at the target. The
  target gives the 10% threshold and describes the scope correctly
  in Model details and the checkbox's note. This is an unmet
  acceptance criterion rather than a regression.
- State the comparison scope in the key. Exercise the wording at
  the full and shorter limits in the two-model browser test.

### Verification

- Identical offline Chromium probes used the invented demo town
  with two walking models and one cycling model. At the target, the
  layer lists precede Model details. The comparison names the five-minute
  limit, the one-model view explains why there is no comparison, and the
  all-destinations map gives only the active model and its methods link.
- A click opened Model details and it stayed open after changing a
  layer and the time limit. Chromium's printed PDF contained Model
  details, the routes average and the comparison. A separate check of
  the print events confirmed that the pre-print closed state returned.
- `uv sync --locked`, `git diff --check c5080de..64141c0`, `make check`
  (1,226 tests, 95.93% coverage), and `make validation-check` (58 tests)
  passed in the detached target snapshot. The suite reported six
  existing fork deprecation warnings.

## Handoff, round 2

- Target: `64141c0` -> `905e730`, one commit, answering MD-1. The handoff
  commit `a769549` lies between them and changes only this file.
- MD-1: confirmed. The key's Model agreement entry now ends with a line
  such as "Compares the 2 route models tested for walking within 20
  minutes, the full time limit." At a shorter limit it names that limit
  and does not say "full"; a run with no time limit names none.
- Test: `test_model_details_compares_route_models_and_explains_agreement`
  now reads that line from the key at the full limit and at 5 minutes.
  The key lacked it at `64141c0`.
- The guide's agreement picture is retaken, since it shows the key.

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `905e730` | 1226 passed, coverage 95.93% | implementer |

## Reviewer verdict, loop model-details-1, round 2

- Loop `model-details-1`, round 2. Standard tier, unchanged.
- Target `c5080de29214a4c22846044bb5fd64caf9d3f7d3` to
  `905e730e19ac11c12cebb77498e9d98428c2d05a`. The fix was
  compared directly with round 1 target `64141c0`.
- **Accepted at `905e730e19ac11c12cebb77498e9d98428c2d05a`.**
  MD-1 is resolved.

### MD-1 verification

The same Chromium probe ran on the base, round 1 target and fixed
target using the invented school map. Only the fixed key stated the
scope of the comparison. It named two walking models at 20 minutes
and identified this as the full time limit. After changing to five
minutes it named that shorter limit. The uncapped driving view
named its two models without claiming a time limit. The one-model
cycling view had no agreement entry.

The agreement layer drew 22 lines at the full walking limit, 2 at
five minutes and 29 for driving on all three revisions. The
five-minute scope also appeared in the PDF printed from Chromium.
The updated guide image shows the full-limit wording.

### Repository checks

- `uv sync --locked`, `git diff --check c5080de..905e730`, `make check`
  (1,226 tests, 95.93% coverage), and `make validation-check` (58 tests)
  passed in the detached target snapshot. The suite reported six
  existing fork deprecation warnings.
