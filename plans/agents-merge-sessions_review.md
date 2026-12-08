# Review: agents-merge-sessions

## Current state

- Status: ready for reviewer (round 2)
- Next action: walkbike-reviewer verifies the AMS-1 fix in round 2
- Review target: `d94f8fc` -> `4b0ceae` (round 2 fix: `4b0ceae`)
- Open findings: AMS-1 (fixed in `4b0ceae`, awaiting verification)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `agents-merge-sessions-1`, round 2 of at most 3 (the cap
  is per loop; a further loop, `agents-merge-sessions-2`, starts only when the
  user says so)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude),
  pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-09 00:35`

## Handoff, round 1

- Tier: Standard (agent instructions; changes the merge contract)
- Intended behavior and acceptance criteria:
  - Issue #142: `AGENTS.md` records the user's standing approval to merge. A
    pull request is merged when its review is accepted at the exact pushed
    head, or it is exempt by path, and every CI check is green. Its branch is
    then deleted as a separate command, after the pull request reads MERGED.
  - Any deviation stops the merge and goes to the user: a commit after the
    accepted head other than the review record or a clean merge of
    `origin/main`; a failed, skipped or pending check; a conflict; a pull
    request the user said to hold.
  - Tags, releases and site publishing stay the user's call.
  - The review intro's "a verdict does not authorize a merge" still holds and
    now points to the Merging section, so the two do not contradict.
  - Issue #143: a fresh agent session per task or PR-sized slice, and what a
    fresh session reads to carry on (the issue, the handoff file,
    `git log --oneline origin/main..HEAD`).
- Changed areas and affected producers and consumers: `AGENTS.md` only (also
  read by Claude through `CLAUDE.md`). No code.
- Pattern inventory: the only other statement about merging in `AGENTS.md` is
  the review intro, changed here. "Work reaches `main` through pull requests"
  in Setup is unchanged and consistent.
- Verification: `make check` | `0c2acc7` | 1431 passed, coverage 95.62%,
  markdownlint passed | none | walkbike-implementer
- Condition inventory: not applicable (no code conditions).
- Settled decisions (do not re-report):
  - The wording of the approval follows the user's instruction of 2026-12-08
    in issue #142; the reviewer checks the text against the issue, not the
    policy itself.
  - "Stop and tell the user on acceptance" under Tiers and limits stays: the
    user still hears about each acceptance, and the merge follows under the
    approval.
- Known limitations and out of scope: nothing enforces the rule mechanically;
  it is an instruction to agents.

## Reviewer verdict, round 1

Loop `agents-merge-sessions-1`, round 1. Reviewed
`d94f8fc8af8538563b19e887cd3e20657120ee73` →
`0c2acc7e7ce164e3d5ecd34ada243d19e0a369e6`.
Tier raised from Standard to Critical because the instructions grant
standing approval to merge and delete branches.

**Changes requested.** One blocking finding.

### AMS-1 — Medium, blocking

At `AGENTS.md:164`, the merge instruction requires that review be
accepted at the exact pushed head. At `AGENTS.md:169`, the stop
instruction exempts a review-record commit or a clean merge of
`origin/main` after acceptance. Either exception changes the pushed
SHA, so an agent applying both paragraphs still has no clear approval
to merge a head the exceptions are intended to permit.

PR #153 provides a concrete case. It was accepted at `bdbf17b` and
merged with `e081463` as its branch head. Both intervening commits
touched only `plans/unusual-rename_review.md`, and GitHub reports
`quality` and `test` succeeded on the merged head. That history meets
the review-record exception and fails the exact pushed-head condition.
The eligibility rule needs to state how the two exceptions qualify
the accepted-head requirement. [PR #153](https://github.com/geoff-davis/walkbike-routes/pull/153)

### Verification

- The fresh-session section covers the issue, handoff and branch log
  requested in [issue #143](https://github.com/geoff-davis/walkbike-routes/issues/143).
- [Issue #142](https://github.com/geoff-davis/walkbike-routes/issues/142)
  records the exact-head proposal. The handoff supplies the two
  settled exceptions used in this verification.
- `git diff --check`, Markdown lint, `uv sync --locked`, and
  `make check` passed. The suite passed 1,431 tests with 95.62%
  coverage and six multiprocessing deprecation warnings.

## Handoff, round 2

- Target: `0c2acc7` -> `4b0ceae` (whole slice `d94f8fc` -> `4b0ceae`)
- Tier: Critical, as raised.
- AMS-1, fixed in `4b0ceae`: the Merging section now states the eligibility
  condition as a list. For a reviewed slice, the pushed head is the accepted
  head or follows it only by allowed commits: commits that change nothing but
  the slice's own `plans/<task>_review.md`, and merges of `origin/main` that
  git completed without conflicts. The stop paragraph now says "any other
  commit after the accepted head", so the two paragraphs share one
  definition. PR #153 (accepted at `bdbf17b`, merged at `e081463` after two
  review-file-only commits) is eligible under the new text.
- Verification: `make check` | `4b0ceae` | 1431 passed, coverage 95.63%,
  markdownlint passed | none | walkbike-implementer
