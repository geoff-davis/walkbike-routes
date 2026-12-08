# Review: agents-merge-sessions

## Current state

- Status: complete
- Next action: none; accepted at `e0a9f41`
- Review target: `d94f8fc` -> `e0a9f41` (round 3 fix: `e0a9f41`)
- Open findings: none (AMS-1 and AMS-2 verified)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `agents-merge-sessions-1`, round 3 of at most 3 (the cap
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

## Reviewer verdict, round 2

Loop `agents-merge-sessions-1`, round 2, Critical. Reviewed
`0c2acc7e7ce164e3d5ecd34ada243d19e0a369e6` →
`4b0ceaeb6286743752629578393793e8ebc83a2c` in the whole slice
`d94f8fc8af8538563b19e887cd3e20657120ee73` →
`4b0ceaeb6286743752629578393793e8ebc83a2c`.
**Changes requested.** AMS-1 is resolved. One new blocking finding.

### AMS-2 — Medium, blocking

At `AGENTS.md:171`, the new eligibility rule permits merges of
`origin/main` whenever Git completes them without conflicts. That
condition also covers merge commits with content changes beyond a
clean integration of the main branch. Such changes fall outside the
standing approval in the handoff.

In a disposable Git repository, I compared three merges with the
same accepted first parent and `origin/main` second parent.

- The ordinary merge matched the tree from `git merge-tree --write-tree`
  for those parents.
- A conflict-free `git merge --no-ff --no-commit origin/main`, followed
  by staging `extra.txt` and committing the merge, carried the additional
  file.
- `git merge --no-ff --no-edit -s ours origin/main` completed
  successfully and omitted `main.txt`, a file introduced on main.

The two variants ended with clean working trees and the expected
parents. Their trees differed from the ordinary merge. The exception
needs to preserve the scope of a clean main integration, including
which content the resulting merge commit may carry.

### Verification

- AMS-1 verified. Both exceptions are now part of the positive
  eligibility condition. In the PR #153 history, `e081463` descends
  from accepted `bdbf17b` through two commits that touch only the
  slice's review record, so the revised rule covers that case.
  [PR #153](https://github.com/geoff-davis/walkbike-routes/pull/153)
- `git diff --check`, Markdown lint, `uv sync --locked`, and
  `make check` passed. The suite passed 1,431 tests with 95.63%
  coverage and six multiprocessing deprecation warnings.

## Handoff, round 3

- Target: `4b0ceae` -> `e0a9f41` (whole slice `d94f8fc` -> `e0a9f41`)
- AMS-2, fixed in `e0a9f41`: a merge of `origin/main` now qualifies only if
  it carries nothing of its own, tested on its tree: for merge `M`,
  `git merge-tree --write-tree M^1 M^2` exits 0 and prints the same tree as
  `git rev-parse M^{tree}`. That refuses conflicts, content added while
  committing the merge, and a strategy such as `-s ours` that drops upstream
  changes.
- Probe (disposable repository, git 2.51.0), your three cases:
  ordinary `--no-ff` merge of main qualifies; conflict-free
  `--no-commit` merge plus staged `extra.txt` is refused; `-s ours` merge is
  refused. On the real repository, `d94f8fc` (the #153 merge commit)
  qualifies: both commands print `55704f1c`.
- Verification: `make check` | `e0a9f41` | 1431 passed, markdownlint passed |
  none | walkbike-implementer

## Reviewer verdict, round 3

Loop `agents-merge-sessions-1`, round 3, Critical. Reviewed
`4b0ceaeb6286743752629578393793e8ebc83a2c` →
`e0a9f41626acea727f5fa33b5be5d60379e67cf6` in the whole slice
`d94f8fc8af8538563b19e887cd3e20657120ee73` →
`e0a9f41626acea727f5fa33b5be5d60379e67cf6`.
**Accepted at `e0a9f41626acea727f5fa33b5be5d60379e67cf6`.**

- AMS-2 verified with the commands in the revised instructions.
  The ordinary merge passed the tree check. The staged-file and
  `-s ours` cases both returned 0 from `git merge-tree`, but their
  committed trees differed from the recomputed merge tree and were
  rejected. The manually resolved conflict case returned 1 and was
  rejected. All four probes used a disposable local repository.
- The historical merge `d94f8fc` also matched the recomputed tree.
  AMS-1 remains resolved. The two review-record-only commits after
  acceptance in PR #153 still satisfy the separate review-record
  exception. [PR #153](https://github.com/geoff-davis/walkbike-routes/pull/153)
- `git diff --check`, Markdown lint, `uv sync --locked`, and
  `make check` passed. The full suite passed 1,431 tests with
  95.62% coverage and six multiprocessing deprecation warnings.
