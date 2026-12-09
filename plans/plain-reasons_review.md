# Review: plain-reasons

## Current state

- Status: complete (accepted at c482f35)
- Next action: open the pull request
- Review target: `aad40fb` -> `c482f35` (round 2; round 1 was `db0385f` -> `aad40fb`)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `plain-reasons-1`, round 2 of at most 3 (the cap is per
  loop; a further loop, `plain-reasons-2`, starts only when the user says so)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 07:31`

## Handoff, round 1

- Tier: Standard (a changed contract: the report, map and site export now
  word a place's reasons from its saved factors instead of its saved words).
- Intended behavior and acceptance criteria (geoff-davis/bike-safety-ca#227,
  the two terms that come from walkbike-routes):
  - A priority's reasons no longer use "level N of 4" or "(drop-off)" with
    nothing saying what they mean. Each cycling stress level says who it
    suits ("level 3 of 4: suits confident adults"); the drop-off factor
    reads "among the busiest 10% of streets for cars dropping off or picking
    up here".
  - The report's priority and watch tables, the map's place list and the
    site export's `why` all print the new words for a run scored before this
    change, with no new run: they word the saved `factors` JSON column again
    (`exposure_factors.reasons`). A row with no `factors` value (a run saved
    before that column) keeps its saved `risk_factors`.
  - The "traffic stress" glossary tip names level 4 the same way.
- Changed areas and affected producers and consumers:
  - `analysis/exposure_factors.py`: `STRESS_WORDS`, the `DROP_OFF` words,
    new `reasons(row)`.
  - Consumers switched to `reasons`: `report/map.py` (`_exposure`),
    `report/tables.py` (`exposure_table`), `report/site_export.py`
    (`priority`). No other reader of `risk_factors` in `src/` (grep).
  - `report/text.py`: the "traffic stress" glossary entry.
  - `docs/site-export.md`: the example `why` and a note that it is reworded
    at export.
  - Scoring is unchanged: links join by factor data, not words, so no place
    changes membership or rank.
- Pattern inventory: every test that matched the old words by substring
  ("drop-off", "of 4)") is updated, including the negative checks in
  `tests/test_exposure.py:529` and `tests/test_exposure_rules.py:84`, which
  would otherwise pass vacuously.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | aad40fb tree | 1488 passed, coverage 95.65% | implementer |
  | `scripts/fails_on_base.sh db0385f tests/test_site_export.py::test_a_priority_place_says_why_in_the_current_words` | base db0385f | fails on base (saved words printed), passes on head | implementer |
  | `scripts/fails_on_base.sh db0385f tests/test_report_tables.py::test_the_report_and_map_say_why_in_the_current_words` | base db0385f | fails on base (`'a made-up factor (+3)' == 'high traffic ...'`) | implementer |
  | `scripts/fails_on_base.sh db0385f tests/test_exposure_factors.py::test_a_saved_place_reads_in_the_current_words` | base db0385f | inconclusive: `reasons` does not exist on the base (ImportError) | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | `factors` is a non-empty string: reworded | test_a_saved_place_reads_in_the_current_words, the site export and table/map tests | caught | |
  | `factors` missing: saved words | test_a_saved_place_reads_in_the_current_words | caught | |
  | `factors` NaN (a column with gaps): saved words | test_a_saved_place_reads_in_the_current_words | caught | |
  | `factors` is "[]": reworded to "" | not exercised | | a scored place always has a factor with points, so its saved words are "" too |

- Settled decisions (do not re-report):
  - The glosses go into the words themselves, not a hover tip, because the
    site's city pages print `why` as plain text and many readers are on
    phones or paper.
  - The rule tables and method text that say "drop-off traffic" keep it;
    they explain the rule and the glossary tip defines it there.
- Known limitations and out of scope:
  - The rest of bsc#227 (home intro, road classes in the why text, "Chance
    alone?", phone stand-out list, methods index, how-to cards) is
    bike-safety-ca's own text.
  - Old runs reach the site at their next `report` + `site-export`; nothing
    is exported here.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Reviewer verdict, round 1

Loop `plain-reasons-1`, round 1, Standard. Reviewed
`db0385f55e775922730c8598741835d2cd1a89a7` →
`aad40fb4ae179043b55883917a0908170dbdd7eb`.

**Changes requested.** Two blocking findings.

### PRN-1 — Low, blocking

`src/walkbike_routes/analysis/exposure_factors.py:35` omits the cycling
audience for level 1. A study can give this level positive points through
`exposure.points.bike_lts` (`analysis/exposure_rules.py:150`).
I set level 1 to 3 points, scored a synthetic level-1 street, and rendered
its saved factors through the report table and map code. Both base and
head showed “low-stress street for cycling (+3)”. The handoff calls for
each level that appears to say who it suits. The glossary describes
level 1 as calm enough for children.

### PRN-2 — Medium, blocking

`src/walkbike_routes/analysis/exposure_factors.py:88` describes all
qualifying car trips as pickups or drop-offs. The factor ranks modeled
car flow to the destination (`analysis/exposure_streets.py:67`), and
the existing glossary defines it as car trips to the destination, with
school drop-off as an example. Scoring the demo’s everyday Downtown
destination at both revisions produced a `DROP_OFF` factor for Central
Avenue between H Street and I Street. The base describes the busiest
10% for “car trips here (drop-off)”. The target says “cars dropping off
or picking up here”, a specific activity the factor cannot establish.
The proposed gloss is clearer for school drop-offs and changes the
meaning for other supported destinations.

### Verification

- `uv sync --locked`, `make check`, and `git diff --check` passed at
  the target. The suite reported 1,488 passed and 95.65% coverage.
- The saved-factor test and the report/map and site-export wording tests
  passed at the target. The last two failed when run against the base
  because the base printed the saved wording.

## Handoff, round 2

- Target: `aad40fb` -> `c482f35`.
- PRN-1 fixed: level 1 reads "low traffic stress for cycling (level 1 of 4:
  suits children)". New case in
  `test_the_words_are_the_sentences_the_lists_print` (level 1 with 3 points).
- PRN-2 fixed: the drop-off factor reads "among the busiest 10% of streets for
  car trips to the destination (such as school drop-off)": every modelled car
  trip to the destination, with school drop-off as an example, as the glossary
  defines it.
- Verification: `make check` on c482f35's tree, 1489 passed, coverage 95.65%.
  `scripts/fails_on_base.sh aad40fb tests/test_exposure_factors.py::test_the_words_are_the_sentences_the_lists_print`:
  fails on aad40fb (the level 1 case and both drop-off cases), passes on head.

## Reviewer verdict, round 2

Loop `plain-reasons-1`, round 2, Standard. Reviewed
`aad40fb4ae179043b55883917a0908170dbdd7eb` →
`c482f35d0d7cd2748bbb300e988c723c46cc42f5`.

**Accepted at `c482f35d0d7cd2748bbb300e988c723c46cc42f5`.**
Both blocking findings are resolved.

- **PRN-1.** I repeated the probe with three points configured for a level-1
  street. At the base, the report, map, and site export rendered the saved
  factor as “low-stress street for cycling (+3)”. At the target, all three
  rendered it as “low traffic stress for cycling (level 1 of 4: suits
  children) (+3)”. The report and map also rendered the new wording for
  watch rows.
- **PRN-2.** I scored the demo’s everyday Downtown destination on both
  revisions. The qualifying Central Avenue street now refers to car trips
  to the destination, with school drop-off as an example. Across all demo
  exposure and overlap tables, scores, ranks, tiers, and saved factors
  matched between revisions. Only the reason text changed.

`uv sync --locked`, `git diff --check` and `make check` passed in the
review clone at the target. The suite reported 1,489 passed and 95.65%
coverage. Three new or updated wording cases failed as expected on the
base. All 14 targeted wording and saved-factor tests passed on the target.
