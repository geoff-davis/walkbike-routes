# Review: merge-guard-185

Issues #185, #186, #187 and #188: four tightenings of
`scripts/merge_when_green.py`, found while porting it to another project.

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `d5a57d1` -> `0ad729b`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `merge-guard-185-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-10 19:20`

## Handoff, round 1

- Tier: Critical (the guard behind the standing merge approval).
- Intended behavior and acceptance criteria:
  - #185: a pull request whose head is in a fork or another repository
    (`isCrossRepository` not `false`, or `headRepositoryOwner.login` /
    `headRepository.name` not `geoff-davis` / `walkbike-routes`), or whose
    author is neither the owner nor `app/dependabot`, is refused (exit 1)
    right after the first `gh pr view`, before any git call, any other check,
    and the "done" handling. This holds for `--review` and `--exempt`.
    Dependabot keeps an explicit exception, since AGENTS.md exempts
    Dependabot PRs. Its pull requests still pass the same head, path and CI
    rules.
  - #186: before every merge, `ci_problem` lists the runs of
    `.github/workflows/ci.yml` for the head through the Actions API
    (`head_sha`, `event=pull_request`). It keeps those whose path, event,
    `head_sha`, `head_branch` and `head_repository.id` (1467702648) all
    match, and takes the latest by run ID. That run must be completed with
    success, and its jobs (`filter=latest`, the latest attempt) must hold
    each of `quality` and `test` exactly once, succeeded. No such run, or one
    still running: wait. A failed run or a missing, duplicated or failed job:
    stop. The rollup rule (every check green) stays on top. A failing API
    call or an unreadable answer is a `LookFailed`, tried again like the
    other git calls.
  - #187: `head_problem` requires the fetched main to be an ancestor of the
    head; otherwise it stops with "branch behind main: merge origin/main into
    it, push, and run this again". It does this on first sight and again
    right before the merge. Also, `ci.yml`'s `pull_request` trigger now lists
    `edited`, so a retargeted pull request gets a new run, which #186's
    latest-run rule then requires.
  - #188: `gh pr view` and `gh pr merge` pass `--repo geoff-davis/walkbike-routes`.
    The `gh api` paths name the repository. `GH_REPO` and `GH_HOST` are
    removed from every subprocess's environment. git fetches from and pushes
    to `REMOTE` (`git@github.com:geoff-davis/walkbike-routes.git`), never
    `origin`. Main and the pull request are fetched into
    `refs/merge-when-green/{main,pr}`. `AGENTS.md` and `CLAUDE.md` are not
    exempt in any folder, `docs/` included.
  - AGENTS.md "Merging" states the narrower scope (owner or Dependabot, own
    branch, contains origin/main, ci.yml's jobs).
- Changed areas: `scripts/merge_when_green.py`,
  `tests/test_merge_when_green.py`, `.github/workflows/ci.yml` (trigger
  types only), `AGENTS.md` (Merging). The script's only consumers are
  agents, following AGENTS.md.
- Pattern inventory:
  - Every `gh` call: `pr view` and `pr merge` get `--repo`; the two new
    `gh api` calls have the repository in their path.
  - Every git call that names a remote: the fetch in `head_problem`, the
    push and ls-remote in `remove_branch`. All now use `REMOTE`.
  - `refs/remotes/origin/main` is no longer read anywhere in the script.
  - `remove_branch`'s fork branch is gone: forks are now refused before any
    merge.
- Verification:
  - `make check` at `0ad729b`: 1,660 passed (run by the implementer).
  - `scripts/fails_on_base.sh d5a57d1` with the 9 new test functions (29
    cases): passes on the working tree, fails on d5a57d1.
  - `uv run pytest tests/test_merge_when_green.py`: 127 passed.
  - The tests set `mwg.REMOTE` to the test's bare origin. One subprocess test
    sets `m.REMOTE` itself, so no test reaches GitHub. Before that fix, the
    UTF-8 locale test fetched from the real remote by default. That was
    caught and fixed before the commit.
- Condition inventory:

  | Condition | Test or probe | Result | Note |
  | --- | --- | --- | --- |
  | fork / `isCrossRepository` true or missing | `test_an_outside_pull_request_is_refused_before_any_other_check` [more0, more1] | caught | both kinds; no git call, only one gh call |
  | head repository owner or name differs | same [more2, more3] | caught | |
  | author not owner or Dependabot, or no author | same [more4, more5] | caught | |
  | outside PR already merged | `test_an_outside_pull_request_merged_by_someone_keeps_its_branch` | caught | branch left |
  | Dependabot author, own branch, uv.lock | `test_a_dependabot_pull_request_from_this_repository_is_covered` | merged | the exception |
  | no ci.yml run / other path / other event / other branch / other repo id / other sha / unfinished | `test_only_a_finished_ci_run_of_this_branch_counts` [runs0–6] | caught | times out, never merges |
  | required job missing / duplicated / skipped / failed | `test_each_required_job_must_appear_once_and_succeed` | caught | stop |
  | commit statuses named quality and test, no CI run | `test_a_rollup_check_named_like_a_required_job_is_not_enough` | caught | |
  | the latest run, not an older one, decides | `test_the_latest_ci_run_decides` | caught | both orders |
  | Actions API failure | `test_a_failed_read_of_the_ci_runs_is_tried_again` | retried, merged | |
  | branch behind main at first look | `test_a_branch_behind_main_stops` | caught | |
  | main moves after a wait, before the merge | `test_main_moving_while_waiting_stops_before_the_merge` | caught | |
  | GH_REPO / GH_HOST set; `--repo` on every pr call | `test_gh_is_told_the_repository_and_never_inherits_one` | caught | |
  | origin pointing elsewhere | `test_git_never_uses_origin` | caught | fetch uses REMOTE |
  | `docs/AGENTS.md`, `sub/CLAUDE.md` | `test_agent_instructions_in_any_folder_are_not_exempt` | caught | |
  | ci.yml `edited` trigger | not exercised | — | config; takes effect on GitHub |

- Settled decisions (do not re-report):
  - Dependabot (`app/dependabot`, the login gh gives) stays covered, under
    the same head, path and CI rules. Its PRs other than uv.lock alone still
    stop under `--exempt`, as before.
  - Branch behind main is a stop, not a wait: catching up needs a merge of
    origin/main and a push, which an agent does and then reruns the script.
    The merge of origin/main is an allowed commit after the accepted head.
  - #187 is closed by two parts together: main ⊆ head makes the merge's tree
    the head's tree, and `edited` plus the latest-run rule make sure the run
    happened after any retarget. The run's `pull_requests[].base` is not
    used: GitHub empties it once a pull request is merged (seen on #183's
    run), so it can't be relied on.
  - `REMOTE` is the SSH URL, the same as origin's today, so authentication
    is unchanged.
  - Fetched refs go to `refs/merge-when-green/*`, so `origin/main` in the
    user's checkout is never moved by the script.
- Known limitations and out of scope:
  - An `edited` event also fires on title or body edits. Those start an
    extra CI run, and the concurrency group cancels the one in progress. The
    script then waits for the new run: harmless, just slower.
  - The repository's name, owner and ID are constants in the script. A
    rename or transfer needs an edit; it would show up as refusals, not as
    silent merges.

## Review, round 1

- Loop `merge-guard-185-1`, round 1, Critical.
- Target `0ad729b6ba7f7484d20d34da4d6ef5c947bcf3ce`, base
  `d5a57d1da37e7b9f749fd9e05bd5fb8c2aeb81bd`.
- `uv sync --locked` and `make check` passed in the detached target
  snapshot. The suite passed 1,660 tests with 95.66% coverage.
- The 29 selected guard cases passed on the target and failed on the
  base with `scripts/fails_on_base.sh d5a57d1`. Review probes used
  disposable Git trees, scripted CI responses, and an isolated GitHub
  CLI configuration with an unreachable proxy to observe host
  selection.
- **Verdict for loop `merge-guard-185-1`, round 1, target
  `0ad729b6ba7f7484d20d34da4d6ef5c947bcf3ce` is changes required.**

### Findings

- **MG-01 (high, blocking).** At
  `scripts/merge_when_green.py:378` and `:581`–`:630`, main's
  ancestry is checked against a local snapshot before the Actions
  API reads. The merge request pins only the head. If main advances
  between those operations and GitHub applies loose branch protection,
  the merge can use a base whose changes are absent from the
  checked head. The prior merge-script handoff records loose protection
  as the repository configuration. In a disposable Git tree, a
  prospective merge of the original base and topic matched the topic
  tree. An ordinary independent base update changed the prospective
  merge tree while the topic stayed fixed. This leaves the new #187
  tested-tree guarantee unenforced. Require server-side base freshness
  at the merge, or stop when the script cannot establish that guarantee.
  [GitHub CLI head-match flag](https://cli.github.com/manual/gh_pr_merge)
  [GitHub branch protection](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches#require-status-checks-before-merging)

- **MG-02 (high, blocking).** At
  `scripts/merge_when_green.py:267`–`:278` and
  `.github/workflows/ci.yml:7`–`:10`, the run match omits evidence
  of the tested tree and the PR's target at execution. GitHub Actions
  checks out a PR's merge ref by default, so a green run for the same
  head and branch can reflect a different target. Adding `edited`
  starts a new run, but the lookup can still select the previous run
  while the replacement is absent from the listing. The response used
  here cannot distinguish those cases. Bind the required jobs to
  immutable evidence of the tested tree and the applicable PR state
  before treating them as proof of the current merge.
  [GitHub Actions pull-request checkout behavior](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#how-the-merge-branch-affects-your-workflow)

- **MG-03 (high, blocking).** At
  `scripts/merge_when_green.py:69`, `:257`, `:290`, `:539`,
  and `:626`, the GH commands specify an owner and repository but
  inherit GitHub CLI's configured host. The configured default
  persists after `GH_HOST` is removed. With an isolated CLI config
  containing one configured host, `example.invalid`, GitHub CLI
  2.103.3 selected that host for both a REST request and a
  `pr view` using the unqualified repository form. Explicit host
  arguments selected GitHub.com in the same probe. Pin GitHub.com
  for both PR operations and both Actions API requests.
  [GitHub CLI repository argument](https://cli.github.com/manual/gh_pr_merge)
  [GitHub CLI API hostname](https://cli.github.com/manual/gh_api)
  [GitHub CLI configured-host selection](https://github.com/cli/go-gh/blob/v2.17.0/pkg/auth/auth.go#L125-L143)

- **MG-04 (medium, blocking).** At
  `scripts/merge_when_green.py:283`–`:308`, the exact-once check
  uses the first jobs page as if it were the whole result. The
  documented page limit is 100. A scripted response with 100
  returned jobs and a total count of 101 returned `ok` before
  the last job was inspected. The exact-once proof requires a
  complete result. Read all
  pages or fail closed when the response is incomplete.
  [GitHub Actions jobs pagination](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run)

- **MG-05 (medium, blocking).** At
  `scripts/merge_when_green.py:297`–`:308`, the jobs are iterated
  after the exception handler. A syntactically valid JSON response
  containing a null job raised `AttributeError` in the read-only
  probe. The required behavior is to raise `LookFailed` and retry
  an unreadable Actions response. Validate the jobs payload before
  evaluating the required names and exercise recovery on the next
  poll.

## Round 2 submission

- Loop `merge-guard-185-1`, round 2 of 3, Critical. Target
  `0ad729b..216730a` (one commit, 216730a); the whole slice is
  `d5a57d1..216730a`. Expiry unchanged: 2026-12-10 19:20 UTC.
- `make check` at 216730a: 1,670 passed. The 11 new cases pass at
  216730a and fail on 0ad729b (`scripts/fails_on_base.sh 0ad729b`).

| Finding | Fix | Regression test |
| --- | --- | --- |
| MG-01 | Before a merge, `ci_problem` reads main's `required_status_checks` and stops unless `strict` is true and `quality` and `test` are required: GitHub then refuses to merge a branch behind main, closing the gap between the ancestry check and the merge. AGENTS.md says so. | `test_no_merge_unless_github_refuses_a_branch_behind_main` (3 cases) |
| MG-02 | Both CI checkouts use `ref: ${{ github.event.pull_request.head.sha \|\| github.sha }}`, so a run on the head tested the head's own tree, whatever the base was; with main in the head's history the merge's tree is that tree. The `edited` trigger is removed as no longer needed. | `test_ci_tests_the_pull_requests_own_head` |
| MG-03 | Every `gh api` call has `--hostname github.com`; `gh pr view` and `gh pr merge` use `--repo github.com/geoff-davis/walkbike-routes`. | `test_gh_is_told_the_repository_and_never_inherits_one` (extended) |
| MG-04 | Stop when the jobs answer's `total_count` differs from the jobs listed (or is missing). | `test_an_incomplete_jobs_list_stops` (2 cases) |
| MG-05 | The jobs payload is validated (a list of objects with a string name) inside the read; otherwise `LookFailed`, tried again at the next look. | `test_an_unreadable_jobs_list_is_read_again` (4 cases) |

Limitations:

- Main's protection currently has `strict: false`, so until the owner
  turns on "Require branches to be up to date before merging", the
  script stops before every merge with that reason. Changing the setting
  is the owner's call; the implementer has asked.
- The protection read needs a token with admin read of the repository;
  without it the look fails and, after five tries, stops.

## Review, round 2

- Loop `merge-guard-185-1`, round 2 of 3, Critical.
- Target `216730abed25c6c966a216bf6e47fd3d6983236a`. Prior reviewed target
  `0ad729b6ba7f7484d20d34da4d6ef5c947bcf3ce`.
- `uv sync --locked` and `make check` passed in the detached target
  snapshot. The suite passed 1,670 tests with 95.66% coverage.
- All 11 selected cases passed on the target and failed on the prior
  revision with `scripts/fails_on_base.sh 0ad729b`. Review used
  disposable Git histories, isolated CLI checks, and GitHub's published
  API and CLI contracts.
- MG-03 is fixed. The explicit host and repository are present on all
  GH calls. MG-04 and MG-05 are fixed. An incomplete jobs result
  stops, and an unreadable jobs payload is retried.
- **Verdict for loop `merge-guard-185-1`, round 2, target
  `216730abed25c6c966a216bf6e47fd3d6983236a` is changes required.**

### Remaining findings

- **MG-01 (high, blocking).** At
  `scripts/merge_when_green.py:254`–`:272`, the preflight checks
  `strict` and two contexts. These establish the rule's configuration.
  The freshness guarantee also requires the rule to apply to the
  authenticated merge actor. GitHub documents that branch restrictions
  exempt repository admins and bypass roles by default. The status
  checks endpoint omits the administrator-enforcement setting, which is
  available in the full protection response. The CLI's normal merge
  preflight reads the PR before the mutation, and the mutation carries
  only a head expectation (`:656`–`:668` in this script). This leaves
  the original concurrency gap whenever the credential is exempt.
  Verify enforcement for the merge identity, such as requiring both
  strict status checks and branch protection applied to administrators.
  The evidence is the documented enforcement contract and the target's
  predicate. The live repository's protection is outside this probe.
  [GitHub protection enforcement](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches#do-not-allow-bypassing-the-above-settings)
  [GitHub branch-protection API](https://docs.github.com/en/rest/branches/branch-protection#get-branch-protection)
  [GitHub CLI merge mutation](https://github.com/cli/cli/blob/v2.103.3/pkg/cmd/pr/merge/http.go#L70-L94)

- **MG-02 (high, blocking).** The two checkout steps in
  `.github/workflows/ci.yml:22`–`:28` and `:69`–`:75`
  explicitly check out the head when that workflow definition runs.
  The selection at `scripts/merge_when_green.py:292`–`:307`
  still has no evidence that the selected run used that definition
  or tested the head's tree. GitHub resolves workflow definitions at
  the triggering commit or ref, which for `pull_request` is the
  event's merge ref. I held a disposable topic head fixed and used
  two ordinary base histories. Their prospective merge trees
  contained different revisions of the same workflow path.
  A run against the previous target can therefore carry the same
  matching head, branch, path, and event while its workflow
  definition differs. Bind the green result to the tested commit
  or tree and to the intended workflow contract before removing the
  retarget verification requirement.
  [GitHub workflow version selection](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows#workflow-triggers)
  [GitHub pull-request merge refs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#how-the-merge-branch-affects-your-workflow)

## Round 3 submission

- Loop `merge-guard-185-1`, round 3 of 3, Critical. Target
  `216730a..1b37c0a` (4fd1305 code, 1b37c0a AGENTS.md wording); whole
  slice `d5a57d1..1b37c0a`. Expiry 2026-12-10 19:20 UTC.
- `make check` at 1b37c0a: 1,681 passed.

| Finding | Fix | Regression test |
| --- | --- | --- |
| MG-01 | The preflight reads the full `branches/main/protection` and stops unless `required_status_checks.strict` is true, `quality` and `test` are required, and `enforce_admins.enabled` is true, so the rule binds the admin account the script merges as. The repository has no rulesets (`rules/branches/main` is empty), so no other bypass list applies. | `test_no_merge_unless_github_refuses_a_branch_behind_main` (6 cases; `protection3`, admins not enforced, fails on 216730a) |
| MG-02 | Each required job (`quality`, `test`) runs a step named `HEAD_STEP`, "Confirm the pull request head is what is tested", which fails unless `git rev-parse HEAD` equals `github.event.pull_request.head.sha`. The script requires that step exactly once with conclusion `success` in each required job, from the jobs API's `steps`. A run made from a workflow definition without the step (an older base's) is not proof; a run that passed it tested the head's own commit. | `test_a_run_without_the_head_step_is_not_proof` (5 cases), `test_each_required_ci_job_confirms_the_head` |

- `scripts/fails_on_base.sh 216730a`: 7 of the new cases fail on
  216730a and pass here. Two new `test_an_unreadable_jobs_list_is_read_again`
  cases (a job whose `steps` is missing or holds a non-object) pass on
  both: the older code ignores steps and merges; the new code reads the
  answer again, then merges. They guard against a crash, not a changed
  outcome.
- The GH fake also answers the old `required_status_checks` endpoint so
  these tests are meaningful against 216730a.

Settings and limitations:

- Main's protection now has `strict: true` (turned on by the owner's
  word on 2026-12-10). `enforce_admins` is still off; until the owner
  turns it on, the script stops before every merge with that reason.
- The script trusts that a step with `HEAD_STEP`'s name runs the check
  it describes; the workflow file is reviewed like any other change.

## Review, round 3

- Loop `merge-guard-185-1`, round 3 of 3, Critical.
- Target `1b37c0a589fa2a44207f4aabcd88f14dd57312a5`. Prior round
  `216730abed25c6c966a216bf6e47fd3d6983236a`. Slice base
  `d5a57d1da37e7b9f749fd9e05bd5fb8c2aeb81bd`.
- **Verdict for loop `merge-guard-185-1`, round 3, target
  `1b37c0a589fa2a44207f4aabcd88f14dd57312a5` is accepted.**
- `uv sync --locked`, `make check`, and the full slice's
  `git diff --check` passed in the detached snapshot. The full suite
  passed 1,681 tests with 95.65% coverage. All seven selected
  regression cases passed on the target and failed on `216730a`.
- **MG-01 fixed.** At `scripts/merge_when_green.py:256`–`:281`,
  the guard requires strict checks and enforcement for administrators
  from the same protection response. The check with strict settings and
  administrator enforcement disabled now stops before merging. A read-only
  GitHub query confirmed the full endpoint returns `strict: true` and
  both required contexts. It also confirmed `enforce_admins.enabled` is
  currently false, which blocks use of the script for merging until the
  owner enables it.
  [GitHub branch protection enforcement](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches#do-not-allow-bypassing-the-above-settings)
- **MG-02 fixed.** Both required jobs verify the checked-out commit
  against the event head SHA immediately after checkout
  (`.github/workflows/ci.yml:35` and `:88`). The guard requires the
  named step to appear once and succeed in each required job
  (`scripts/merge_when_green.py:352`–`:364`). The focused cases
  reject missing, duplicated, skipped, failed and differently named
  steps. I ran the check from both workflow definitions in the snapshot
  and verified that each accepts its checked-out SHA and rejects a
  different SHA. The guard relies on the reviewed workflow retaining
  the meaning of the named step.
  [GitHub Actions jobs response fields](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run)
- MG-03 through MG-05 remain closed. No blocking findings remain.
