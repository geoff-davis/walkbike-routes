# Review: us-spelling-presets

## Current state

- Status: complete (accepted in round 1 at e4fd776)
- Next action: push and open the PR; merge waits for the user
- Review target: `7e7a030edaa03d4aeb6eaabf96ec3448560f584e` -> `e4fd77693e1ca7799d67459eea7c702fcf0f1059`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `us-spelling-presets-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-4` (Claude), pane `wG:p7`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-13 07:24`

## Handoff, round 1

- Tier: Small (text in five preset descriptions).
- Intended behavior and acceptance criteria: a follow-up to #196 (US
  spelling, reviewed in `plans/us-spelling_review.md`). A re-rendered route
  map still said "waits here are modelled separately" under Model details:
  that text is a preset's `description`, which #196 did not cover. Preset
  description prose now uses US spelling (modeled, center line, meter).
  Coefficient names (`unsignalised_*`) and every other key are unchanged.
- Changed areas: `src/walkbike_routes/presets/bike/broach-2011-child.yaml`,
  `bike/furth.yaml`, and three `walk/broach-2016*.yaml`.
- Pattern inventory: a word-start regex over every preset file; the
  coefficient names are protected because `_` follows the word. A search of
  a rendered study's site pages for the UK words found only this text and
  the real street name "Centre Street", which stays.
- Verification: `make check` | e4fd77693e1ca7799d67459eea7c702fcf0f1059 | 1712 passed | implementer.
- Settled decisions: the same as #196's (identifiers, data values and model
  term names keep their spelling).

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

## Review, round 1

- Loop `us-spelling-presets-1`, round 1, Small.
- Base `7e7a030edaa03d4aeb6eaabf96ec3448560f584e`, target
  `e4fd77693e1ca7799d67459eea7c702fcf0f1059`.
- **Verdict for loop `us-spelling-presets-1`, round 1, target
  `e4fd77693e1ca7799d67459eea7c702fcf0f1059` is accepted.**
- Comparing the parsed preset YAML found five changes, all in
  `source` prose. The preset file set, coefficients, and all
  other settings matched between the two revisions.
- An offline Chromium probe selected all five presets on the
  synthetic school map. The panel showed the US spellings on
  the target. Each of the five wording checks failed on the
  base with the same probe.
- `uv sync --locked`, `make check`, and `git diff --check`
  passed in the detached snapshot. All 1,712 tests passed.
  No blocking findings remain.
