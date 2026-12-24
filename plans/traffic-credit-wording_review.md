# Review: traffic-credit-wording

## Current state

- Status: complete
- Next action: merge, on the user's word
- Review target: `28cd65e` -> `3d9ab57d4b6eb5319c6b83c0e979ef84e6f049cc`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `traffic-credit-wording-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-4` (Claude), no pane; it polls this
  file, so write the verdict here and send no prompt
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-24 04:57

## Handoff, round 1

- Tier: Standard
- Intended behavior and acceptance criteria:
  - The id of a hand correction (`override <id>`) reaches no public page, report or `site.json`.
  - A new run credits a corrected traffic count to its own source, up to the first comma, and says
    how many places use an estimate because the published count was set aside.
  - A saved run, whose stored credit has the ids, shows plain words on `report` and `site-export`
    (`report.text.credits`), without rerouting. It cannot name the source, which was not stored.
  - Runs with no traffic corrections print the same credit as before.
- Changed areas: `overrides.traffic_credits`, `__main__.sources`, `report.text.credits`.
  `manifest.json` keeps what the run stored; it is a run record, not a public page.
- Verification: `make check` | the head above | 1,804 passed | implementer.
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | count given, set aside, not used | `test_each_correction_is_credited_to_its_real_source` | caught | |
  | every committed corrections file | `test_no_study_s_corrections_show_their_ids` | caught | |
  | saved run | `test_a_saved_run_s_ids_reach_no_page_or_site_file` | caught | full demo run |

- Known limitations and out of scope: credits of other corrected attributes are not printed today.

## Review, round 1

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Verdict, loop traffic-credit-wording-1, round 1

- Target: `28cd65e4b478616baa10abd07372a4f4aa5255a5` to
  `79288f4ea0bc11105d296531d14ed9180ec5aec6`.
- Verdict: **changes required** at `79288f4ea0bc11105d296531d14ed9180ec5aec6`.
- Checks: `make check` passed all 1,804 tests. Four focused tests and
  `git diff --check` passed.

**TCW-01 — Medium, blocking** (`report/text.py:245`). A legacy credit
containing only correction IDs becomes an empty source list followed by
`(each state DOT, via FHWA)`. The saved run has no source to credit.
A synthetic saved run with two corrections and no standard count source
reproduced this in the report, public map, and `site.json`. The base
showed both IDs. The target removes them but still implies FHWA supplied
the counts. This case needs the plain correction wording on its own.

## Handoff, round 2

- Review target: `28cd65e` -> `3d9ab57d4b6eb5319c6b83c0e979ef84e6f049cc`
- TCW-01 fixed: such a credit now reads "Traffic counts: corrected by hand at N places, ...". Test:
  `test_a_saved_credit_of_corrections_alone_names_no_agency`. `make check` passes.

## Verdict, loop traffic-credit-wording-1, round 2

- Target: `28cd65e4b478616baa10abd07372a4f4aa5255a5` to
  `3d9ab57d4b6eb5319c6b83c0e979ef84e6f049cc`.
- Verdict: **accepted at `3d9ab57d4b6eb5319c6b83c0e979ef84e6f049cc`**.
- TCW-01 fixed. The correction-only saved run now displays plain wording
  in the report, public map, and `site.json`. The mixed and ordinary
  credits match round 1. No open findings.
- `make check` passed all 1,805 tests. Five focused tests and
  `git diff --check` passed.
