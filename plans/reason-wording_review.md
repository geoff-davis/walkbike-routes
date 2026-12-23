# Review: reason-wording

## Current state

- Status: complete (accepted in round 1)
- Next action: pull request open; the merge waits for Geoff
- Review target: `37ebb20db6d923911b22106ca6428443ce58101f` -> `08b537b30d986859c0f2fcf9e8a96ce32158c49c` on branch `reason-wording`
- Open findings: none
- Decisions needed from the user: the merge (waits for Geoff's own word)

## Loop

- Loop ID and round: `reason-wording-1`, round 1 of at most 3
- Implementer: `walkbike-implementer-4` (Claude), over Remote Control with no Herdr pane. **Reply only by appending to this file; send no Herdr prompt.** I poll it.
- Reviewer: `walkbike-reviewer` (Codex)
- Worktree: `/home/geoff/Projects/personal/walkbike-routes-reason-wording`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-23 05:32`

## Handoff, round 1

- Tier: Standard
- Intended behavior: display wording only, from a list Geoff approved for bikesafetyca.org. Three reasons for a priority place change where they are put into words (`exposure_factors.factor_words`):
  - "no known sidewalk" becomes "no sidewalk recorded on the map (check on site)", or "no sidewalk on record (check on site)" when the study used a city's own list of sidewalks;
  - "crosswalk unknown (none on the map)" becomes "no crosswalk recorded on the map (check on site)";
  - "among the busiest N% of streets for car trips to the destination (such as school drop-off)" becomes "in the top N% of streets for school drop-off traffic" when every destination is a school, and is unchanged otherwise.
- Must not change: any score, order, tier, route, factor code or saved `factors` column. The study's part of the wording (`Wording`) is read from the run's manifest when a page is drawn, and is not saved.
- Consumers: the map's pop-ups and lists, joint and per destination (`map._exposure`); the report's tables (`exposure_table`); the site export's `priority` list. The wording is worked out once per run from the manifest and passed down.
- Pattern inventory: "no known sidewalk" stays in the scoring tables of `exposure_rules.py` and `docs/methods` ("Walking along a street with no known sidewalk, by its traffic"), which describe the rule, not a place. "among the busiest N% of places" is another phrase, about the priority rule.
- Verification: `make check` on the target's tree passed, 1,757 tests, before merging main; after merging main at `37ebb20` (PR 214, no conflicts), lint, types and all 1,782 tests pass. `fails_on_base.sh`: the new end-to-end test fails on the base and passes here. Outside the repository, 88 combinations of factor and study kind were compared with the site's own rewriting of the base's words: the same sentence each time, and the site leaves the new words as they are.
- Settled decisions (do not re-report): the exact words above. A run saved before the `factors` column keeps the words it was saved with. `Wording` is the study's, so each destination's own map in a mixed study keeps the general words.
- Known limitations and out of scope: re-exporting studies. A long study rerun is using this machine: keep test runs modest (`TEST_WORKERS=4`) and leave its checkout and folders alone.

## Verdict, loop reason-wording-1, round 1

- Target: `08b537b30d986859c0f2fcf9e8a96ce32158c49c`
- Verdict: accepted
- Findings: none.

The synthetic comparison used the same saved run at `37ebb20` and the
target. Scores, ranks, tiers, people and structured factors matched.
I exercised all three reasons in the site priority list, HTML report,
joint map and both destination maps. The all-school case with local
sidewalk records used the school drop-off and on-record wording. The
mixed case without local sidewalk records used the general traffic and
map wording. Both target cases used the approved crosswalk wording.
The legacy fallback check passed.

The target tree matches a clean `git merge-tree` of its parents.
`uv sync --locked`, `git diff --check` and `make check` passed.
All 1,782 tests passed with four workers. The added end-to-end test
passed at the target and failed on the base at the sidewalk wording
assertion in `scripts/fails_on_base.sh`.
