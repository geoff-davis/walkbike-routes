# Review: oakland-moraga-ramp

## Current state

- Status: complete, accepted at `2e4adf0`
- Next action: a pull request, but not before the exports: no pull request until the exports of the 2026-12-23 runs are
  made and checked, so that main's Oakland config matches the saved run until then
- Review target: `d2ff3494ff52d5a005e7d3f286eb1216e7792b33` -> `2e4adf04ac2c011377f49c0b379b0189f116fa52` (branch `oakland-moraga-ramp`)
- Open findings: none
- Decisions needed from the user: none for the review

## Loop

- Loop ID and round: `oakland-moraga-ramp-1`, round 1 of 1
- Implementer: `walkbike-implementer-4` (Claude), no Herdr pane: write the verdict in this
  file, which is polled; no prompt back is needed
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-23 18:03

## Handoff, round 1

- Tier: Small (one count in one study's config)
- Intended behavior and acceptance criteria: OSM way 19691984, the branch of the CA-13 southbound
  off-ramp that ends at eastbound Moraga Avenue, takes Caltrans's count of 6,600 vehicles a day
  in the Oakland schools study. Nothing else changes. The entry follows the form of the ramp entry in
  `config/overrides/san_mateo.yaml`.
- Source row (Caltrans Traffic Census, "2017 District 4 ramp ADT" workbook, linked from
  <https://dot.ca.gov/programs/traffic-operations/census>, columns YR_2008 to YR_2017):
  `04 | ALA | 013 | 8.433 | SEG SB OFF TO EB MORAGA | 5000 (2009) | 6600 (2012)`. Beside it:
  `8.432 | SEG SB OFF TO WB MORAGA AVE. | 2500 | 2450` and `8.528 | SB OFF TO MORAGA | 8700 |
  9100`. The 2018 to 2021 workbooks repeat the same latest figure; later ones drop the ramp.
- Why this way is that branch: it is one-way from the point where the southbound off-ramp divides
  (37.83473, -122.21868) to Moraga Avenue (37.83218, -122.21618); the other branch
  (way 161462736) ends at Moraga Avenue farther west.
- Verification: `make check` on this tree, 1,783 passed. Applied to the saved Oakland run's
  streets with `overrides.apply`, the file changes one link, `w19691984-0`, from no count to
  6,600, which moves its traffic band from 2 (10,000 to 20,000, assumed from its class) to 1.
- Known limitations: the count is from 2012, the latest Caltrans has. No test: the
  override mechanism has its own tests, and this is data for one study. Other Oakland ramps without
  counts are not part of this slice.

## Verdict, loop oakland-moraga-ramp-1, round 1

- Target: `2e4adf04ac2c011377f49c0b379b0189f116fa52`
- Verdict: accepted
- Findings: none.

The committed Oakland study config loads the single override. On the
same synthetic links, the base leaves the target ramp without a
count in traffic band 2. The target sets 6,600 on way `19691984`,
credits it to the override, and moves the ramp to band 1. The
westbound branch and the unrelated control keep their original values.

The selector, 2012 count and Caltrans citation match the evidence in
the handoff. The review relied on that evidence for the road's
geographic match and the contents of the Caltrans workbook. The
independent probe used the committed configuration and synthetic links.

`uv sync --locked`, `git diff --check` and the single
`nice make check TEST_WORKERS=2` run passed. All 1,783 tests passed.
