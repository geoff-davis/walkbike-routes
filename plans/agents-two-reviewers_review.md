# Review: agents-two-reviewers

## Loop

- Loop ID and round: `agents-two-reviewers-1`, round 1 of 1 (Small)
- Implementer: `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Expires (UTC): `2026-12-08 05:29`

## Handoff, round 1

- Target: `d6bc8de` -> `45dac1a`. Agent instructions only: `AGENTS.md` and
  `plans/review-handoff.md`.
- **Change.** AGENTS.md said there was one Codex reviewer; the workspace now
  has two.
  - Reviewers are named `walkbike-reviewer[-N]`. An implementer names an
    unnamed Codex pane in this workspace, keeping its old name after a
    restart where known.
  - A request goes to any idle or done reviewer, named in the Loop section.
    Each reviewer takes one review at a time, and later rounds stay with the
    same reviewer where it's free.
  - A review may be re-sent only when the reviewer's pane restarted and lost
    the request, saying so in the prompt. A Herdr crash today cleared every
    name and restarted walkbike-reviewer-2 mid-review.
- **Unchanged.** The safety rules: the workspace check before every send,
  replying only to the implementer named in the Loop section, the reading
  limits, tiers and limits.
- **Acceptance.** The text matches how the two reviewers have been used.
  Nothing loosens what a reviewer may read or who may be messaged.

## Reviewer verdict, round 1

**Accepted at `45dac1a62c38b5196604aa74a7540d518a33881c`.** Loop
`agents-two-reviewers-1`, round 1 of 1, Small. Reviewed
`d6bc8de2a59fd59705c149ea6b829c16b333efa3` to
`45dac1a62c38b5196604aa74a7540d518a33881c`. No findings.

- Herdr showed both named reviewers in the walkbike-routes workspace.
  The instructions and template agree on naming the assigned reviewer
  in the handoff. The workflow sends to an idle or done reviewer and
  allows a resend only after a restart that lost the request.
- The base-to-target comparison confirmed the same workspace and
  working-directory checks, reply recipient, reviewer reading limits,
  and round and expiry limits. Restart recovery was reviewed by
  inspection of the instructions.
- `uv sync --locked`, `make check` (1,395 tests passed, 95.63% coverage),
  the Markdown hook for both changed files, and `git diff --check`
  passed in the isolated snapshot.
