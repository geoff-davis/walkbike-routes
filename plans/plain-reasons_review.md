# Review: plain-reasons

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `db0385f` -> `aad40fb`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `plain-reasons-1`, round 1 of at most 3 (the cap is per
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
