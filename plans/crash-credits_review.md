# Review: crash-credits

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `80f891e` -> `71566fa`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `crash-credits-1`, round 1 of 1
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 07:20

## Handoff, round 1

- Tier: Small. Credit text only; no guard is added, removed or loosened.
- Base: `80f891e` is `origin/main`. One commit, `71566fa`.
- Why: the site that publishes these exports asked for the crash layers to
  credit where the police records come from. Its own crash pages credit
  both TIMS and CCRS; our line said only "California SWITRS".
- Intended behavior and acceptance criteria:
  1. A page that draws no crash layer has no crash credit, as before.
  2. A page that draws either crash layer lists that layer's own line and
     then the two `text.CRASH_RECORD_CREDITS` lines (TIMS, then CCRS),
     each once, even when both layers are drawn.
  3. The same lines are in `site.json` `credits`, before the "as
     provided" line, and in each exported map's and each run-folder map's
     list of sources.
  4. The map's short credit line names TIMS and CCRS.
  5. `crash_layers` in `site.json` is unchanged: layer names only.
- Changed areas:
  - `report/text.py`: `CRASH_CREDITS["recorded"]` reworded,
    `CRASH_RECORD_CREDITS` added.
  - `report/map.py`: `crash_credit_lines`, used by `_crediting`;
    two `SHORT_CREDITS` entries.
  - `report/site_export.py`: `credits` built with `crash_credit_lines`.
  - `report/map.html`: the Recorded crashes tooltip.
  - `docs/site-export.md`: one sentence.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `71566fa` (the tree before the commit) | 1,195 passed | implementer |
  | `uv run pytest tests/test_crash_forecast.py tests/test_recorded_crashes.py tests/test_report.py` with `src/` at the base | base | fails: the base has no `CRASH_RECORD_CREDITS` | implementer |

- Settled decisions: both sources are credited on any page with a crash
  layer, whichever layer it is: the forecast is built from the same
  records.
- Known limitations: the credit is fixed text. A study whose crash files
  come from only one of the two sources still credits both.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
