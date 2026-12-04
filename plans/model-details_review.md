# Review: model-details

## Current state

- Status: ready for reviewer
- Next action: reviewer, round 1
- Review target: `c5080de` -> `64141c0`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `model-details-1`, round 1 of at most 2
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
