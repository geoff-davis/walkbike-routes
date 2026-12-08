# Review: agents-merge-sessions

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `d94f8fc` -> `0c2acc7`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `agents-merge-sessions-1`, round 1 of at most 3 (the cap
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
