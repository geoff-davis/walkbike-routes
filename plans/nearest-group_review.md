# Review: nearest group in the site export (#205)

## Current state

- Status: complete, accepted at `cdfb4e0`
- Next action: merge, on Geoff's own word
- Review target: `1e1dd1a` -> `cdfb4e0e9bb2576bf70eea99af94f1122e380b34`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `nearest-group-1`, round 1 of at most 3
- Implementer: `walkbike-implementer-4` (Claude), no Herdr pane. Reply only
  by appending to this file; send no Herdr prompt.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-23 01:44`

## Handoff, round 1

- Tier: Small (an added export field; no guard added, removed or loosened)
- Intended behavior and acceptance criteria: each destination in
  `site.json` has `nearest`, the name of its nearest group from the study's
  settings, or `null` when it has none. Nothing else in the export changes.
- Changed areas: `report/site_export.py`, `docs/site-export.md`, its test.
- Verification: `make check` at `cdfb4e0e9bb2576bf70eea99af94f1122e380b34`: 1,722 passed, by the implementer.
- Settled decisions: the group's name is exported as configured; an added
  field does not raise the export version.
- Out of scope: trips home (#204).

Append under `## Verdict, loop nearest-group-1, round 1`.

## Verdict, loop nearest-group-1, round 1

- Target: `cdfb4e0e9bb2576bf70eea99af94f1122e380b34`
- Verdict: accepted
- Findings: none.

A synthetic study loaded and built from config exported the group name
`École / Centre` exactly for both destinations. A legacy manifest with no
`nearest` keys exported `null` for both. Exporting the same grouped run on
the base and target produced matching `site.json` values after removing
the new field and identical bytes in all 27 other exported files.

`make check` passed all 1,722 tests. `git diff --check` passed. The new
nearest-group export test passed at the target and failed on the base
with a missing `nearest` key in `scripts/fails_on_base.sh`.
