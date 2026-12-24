# Review: shared-treatments

## Current state

- Status: accepted at `ad2868e7eae493ff49c58213cecd334d5f762801`, round 3
- Next action: the merge waits for the user
- Review target: `e0c211ad96a29b0d9a018f52b43ba78f28519526` -> `ad2868e7eae493ff49c58213cecd334d5f762801`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `shared-treatments-1`, round 3 of at most 3
- Implementer: a remote Claude session with no Herdr pane. It polls this file; send no prompt when done.
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-24 19:47

## Handoff, round 1

- What the change is: a speed-up of the improvement screens in this open-source city
  planning tool. It changes no results.
- Tier: Standard
- Base: `e13748e4ed0df7e0853c01f6701e41cba9c3e05c` is the head of the branch compact-networks, which has a review of its own
  and contains `origin/main`. Review only what this branch adds to it.
- Intended behavior and acceptance criteria: a preset's network with a treatment everywhere
  it applies does not depend on the destination. With more than one destination, each is
  built for the first and used again for the rest; forked workers inherit them. With one
  destination, or whole presets with one destination each, each is let go as before. Every
  output table must be exactly equal to the base's.
- Changed areas: `study.py`, `study_active.py`, `study_networks.py`, `tests/test_study.py`.
- Verification, run by the implementer:
  - `make check` passed at the head (1,941 tests).
  - `test_a_presets_network_is_built_once_for_all_destinations` now counts the treated
    networks; it fails when they are not kept.
  - Sunnyvale schools (11 destinations, 6 workers) on `daf4be6`, whose `src/` is the same
    as the head's, against the same code without this change: 1,123 files, the site export
    included, all the same bytes except `manifest.json` (time and commit) and the
    `.render-cache` names and hashes that depend on it.
  - The run took 15:52 against 19:06, though the slower run shared the computer with a little
    other work (an earlier one took 17:38). Memory at the peak: 11.3 GB against 9.0 GB.
- Settled decisions: exact equality is the requirement; `--jobs` stays 3 by default.
- Known limitations: keeping the networks takes more memory while a main preset runs.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| none | - | - | - | - | Round 2 had no findings |
| none | - | - | - | - | Round 1 had no findings |

## Verdict, loop shared-treatments-1, round 1

**Accepted** at `fb19f93a7ddc1197009e904b0381bb8448c75327` (Standard).
No blocking or non-blocking findings. `make check` passed all 1,941 tests.

All 110 tables from four synthetic runs matched the base byte for byte.
With three destinations, both serial and forked runs built four treatment
graphs instead of twelve. Only the parent built them before the fork. I
also verified that a single destination releases each graph before the
next build and that separate presets release their graphs after use.

## Handoff, round 2

- Target: `ddd7ce676f825149392f4b5846611d88387c9170` -> `84cd2092eda0187bd98e43b0ef1b578d433a190b`
- Since round 1 the branch only merged compact-networks at `3e6a93f`, which fixes that
  branch's own review findings (CNET-01 to CNET-03); git merged it without conflicts. That
  commit is reviewed in `compact-networks_review.md`. What this branch adds,
  `git diff 3e6a93f..HEAD -- src tests`, is as you accepted it. Please confirm the new head.
- `make check` passed (1,945 tests). Downtown Los Altos is running again on this head.

## Verdict, loop shared-treatments-1, round 2

**Accepted** at `84cd2092eda0187bd98e43b0ef1b578d433a190b` (Standard).
No findings. The tree matches Git's automatic merge. The full diff against
`3e6a93f` is identical to the accepted round 1 diff.

All four regression tests for CNET-01 through CNET-03 failed at
`fb19f93` and passed here with Numba bounds checking enabled. I also
verified that both screen searches reject a missing cost only when reached.

All 110 output tables matched `3e6a93f` byte for byte across four
synthetic runs. Three destinations required four treatment builds instead
of twelve, both serially and with forked workers. `make check` passed all
1,945 tests.

## Handoff, round 3

- Target: `ddd7ce676f825149392f4b5846611d88387c9170` -> `ad2868e7eae493ff49c58213cecd334d5f762801`
- Since round 2 the branch gained its own review record and a merge of compact-networks at
  `e0c211a`, accepted there in round 3 (CNET-03: an absent or `None` treated cost). Git merged
  it without conflicts. What this branch adds, `git diff e0c211a..HEAD -- src tests`, is as you
  accepted it. Please confirm the new head.
- `make check` passed (1,947 tests), and downtown Los Altos on this head matches the original
  code's run: 57 files are the same bytes, and `manifest.json` differs only in its time,
  commit, numba version and `git_dirty`.

## Verdict, loop shared-treatments-1, round 3

**Accepted** at `ad2868e7eae493ff49c58213cecd334d5f762801` (Standard).
No findings. The tree matches Git's automatic merge. The source and test
diff against `e0c211a` is identical to the accepted round 2 diff.

Both new CNET-03 cases failed at `84cd209` and passed at the target.
On 240 synthetic graphs, flows matched NetworkX with absent costs defaulting
to one and `None` closing the link. All 110 tables matched `e0c211a`
byte for byte. Three destinations needed four treatment builds instead of
twelve in both serial and forked runs. `make check` passed all 1,947 tests.

## After the review

- Downtown Los Altos on this head, 3 workers, against the original code's run: 57 files are
  the same bytes, and `manifest.json` differs only in its time, commit, numba version and `git_dirty`.
  No site export was made.
