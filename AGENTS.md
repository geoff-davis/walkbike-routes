# Notes for coding agents

`CLAUDE.md` imports this file; edit here only.

## Setup and before starting work

```bash
uv sync --locked
make hooks            # once per clone, from the main checkout only (see Gotchas)
git fetch origin
git log --oneline main..origin/main   # any output means local main is stale
```

Branch from `origin/main`; the hooks refuse commits to `main`, and the
`check-branch-fresh` pre-push hook refuses a branch missing commits from
`origin/main`. Work reaches `main` through pull requests.

## Commands

| Task | Command |
| --- | --- |
| Format the files you touched | `make format FILES="path ..."` |
| Format the whole tree (maintenance only, its own commit) | `make format-all` |
| Lint and format check | `make lint` |
| Type check | `make typecheck` |
| Tests | `make test` |
| Everything (definition of done) | `make check` |
| The validation folder | `make validation-check` |
| Known vulnerabilities in locked dependencies | `make audit` |
| One test | `uv run pytest tests/test_x.py -k name` |

`make help` lists every target. Hooks and CI call the same commands; use them
instead of hand-written equivalents.

## Before every commit

1. `make format FILES="..."` on every touched Python file and restage it, then
   `make check`. If the change touches `validation/` or anything it imports
   from `src/`, also run `make validation-check`. Do not commit while the
   hooks fail and do not use `--no-verify`. Write a check's whole output to a
   log file and print its tail, keeping the check's status:
   `(make check > <log> 2>&1; s=$?; tail -5 <log>; exit $s)`. Then
   a failure can be read from the log without running the suite again.
2. Commit. Unless the slice is exempt (below), it then goes to the reviewer
   before it is pushed.

## Review: Claude implements, Codex reviews

The user authorizes direct review requests and replies through Herdr; no
manual relay is needed. This covers message delivery only. A review verdict
does not authorize a commit, push, merge, tag or publish; merges go by the
user's standing approval under [Merging](#merging).

Live agent names, in the walkbike-routes Herdr workspace: one or more Codex
panes, `walkbike-reviewer`, `walkbike-reviewer-2` and so on, and any number of
Claude panes, `walkbike-implementer`, `walkbike-implementer-2`,
`walkbike-implementer-3` and so on, each in its own worktree. Names must be
unique among live agents and are cleared when an agent exits or Herdr
restarts.

- A Claude pane finds itself in `herdr agent list` (the entry whose
  `agent_session.value` is its own session ID, or ask the user for the pane)
  and, if unnamed, takes the lowest free `walkbike-implementer[-N]` with
  `herdr agent rename <pane> <name>`.
- An unnamed Codex pane in this workspace with a walkbike-routes working
  directory is named by an implementer, with the lowest free
  `walkbike-reviewer[-N]`. Keep the names they had before a restart, where
  known.
- Before every send, verify `HERDR_ENV=1` and check `herdr agent list` that
  the peer is in this workspace with a walkbike-routes working directory.
  Never send to another workspace's agents. If identity is ambiguous, stop
  and ask.
- The reviewer replies to the implementer named in the handoff's Loop
  section, never to a default name or the focused pane.

**When.** Once per PR-sized slice: after the local commit, before the push.
Several small commits may share one review. Exempt, decided by path
(`git diff --name-only <base>..<head>`), not by whether the change feels
behavioral: `docs/**`, `*.md` other than `AGENTS.md`, `uv.lock` alone, and a
Dependabot PR with green CI. Agent instructions, config, hooks and CI are
reviewed. Every PR description has a `Review:` line:
`plans/<task>_review.md, accepted at <head SHA>` or `exempt: <which rule>`.

### What the reviewer may read

Committed files at the review target only, taken with a local `git clone`,
which leaves out everything git ignores. Never anything under `data/` or `output/`,
`.env`, `*.local.yaml`, or count or recorded-trip records
(`validation/README.md`). Reading a file sends it to the reviewer's model
provider, so this applies to the main checkout too, not just the snapshot.

### When implementing

- Commit the slice with normal hooks; that commit is the review target. Do
  not amend it during review; answer findings with new commits.
- Write the handoff to `plans/<task>_review.md`
  ([template](plans/review-handoff.md)) before prompting: base and head SHAs,
  tier, acceptance criteria, evidence (each fix with its regression test shown
  failing on the base), settled decisions, known limitations. Show a test
  failing on the base with `scripts/fails_on_base.sh <base> <test id>...`,
  which runs the working tree's tests against the base's code in a temporary
  worktree. Do not swap code in the working tree or stash it for this.
- Record your own name and pane in the handoff's Loop section.
- `herdr agent prompt <reviewer> "<absolute handoff path, target, loop and
  round>"`, without `--wait`, to a reviewer that is idle or done. Name it in
  the handoff's Loop section. Each reviewer takes one review at a time: if
  every reviewer is working, wait for one to finish rather than queueing a
  second prompt. Later rounds of a loop go to the same reviewer where it is
  free.
- During a long `run`, `report` or `site-export`, post a one-line update to
  the user at milestones (a stream or a study finished), with the finishing
  time the log's progress lines give ("ETA 14:05"), rather than waiting to be
  asked.
- Poll the handoff file in the background about once a minute until it holds
  a verdict naming this loop, this round and the exact target, or until the
  loop's UTC expiry. An older verdict does not count. Agent states are hints:
  `idle` or `done` may predate the request. If the reviewer is blocked or
  settles with no matching verdict, inspect it with `herdr agent read`; do
  not resend, unless the pane restarted and lost the request (say so in the
  prompt). At expiry, stop and tell the user.
- Test each finding before acting on it. Fix blocking findings; record the
  rest as non-blocking with a home (an issue number for deferred ones).

### When reviewing

- Read-only. Snapshot the target outside the repository, with its own `.git`
  (a test reads the commit, so `git archive` is not enough):

  ```bash
  D=/tmp/walkbike-review/<task>-r<round>
  git clone --quiet --no-hardlinks --no-checkout <repository path> "$D"
  git -C "$D" checkout --quiet --detach <head SHA>
  ```

  Run checks there (`uv sync --locked`, `make check`), and delete it after
  the verdict, also when a review stops early, together with any uv cache
  folder you made for it (`/tmp` is a 16 GB RAM disk shared by every agent on
  the machine). Never
  stash, reset or edit the implementer's tree; the handoff file is the only
  thing you write to.
- Run the same probe on base and head before calling something a regression.
- Each finding: stable ID, severity, blocking or not, location, trigger,
  violated invariant, evidence. Separate confirmed defects from hypotheses.
- A finding blocks only if it defeats the acceptance criteria or introduces a
  regression.
- Append the round and a verdict naming the exact target to the handoff file,
  then send one prompt to the implementer named in its Loop section. A
  request that arrives mid-review waits until the current verdict is sent.

### Tiers and limits

The implementer declares the tier; the reviewer may raise it with a reason.
Small: a local fix that adds, removes or loosens no guard, or docs; one round.
Standard: new or changed logic or contracts; one round plus one to verify
fixes. Critical: data-loss guards, destructive operations, security; up to
three. Three submissions per loop and 60 minutes, both recorded in the
handoff; take the expiry from `date -u -d '+60 min' '+%Y-%m-%d %H:%M'`, not by
hand. The limits are per loop, not per task: a loop that ends without
acceptance is followed by another (`<task>-2`, and so on) only when the user
says so. No acknowledgment messages. A blocked approval dialog goes to the
user. Stop and tell the user on acceptance, the third round, expiry, a stall,
or ambiguous identity.

## Merging

The user gives a standing approval to merge (issue #142). It covers only pull
requests opened by the owner, or by Dependabot, from a branch of this
repository, never a fork's (#185). Merge such a pull request when all of
these hold, then delete its branch as a separate command after checking the
pull request reads MERGED:

- The branch contains the current `origin/main`, so the merge is the tree CI
  tested (#187). CI tests the pull request's head itself, and main's branch
  protection must require a branch to be up to date before merging, for
  administrators too, so GitHub refuses the merge if main moves after the
  check.
- Its review was accepted, or the slice is exempt by path. For a reviewed
  slice, the pushed head is the accepted head or follows it only by allowed
  commits: ones that change nothing but the slice's own
  `plans/<task>_review.md` (the review record), and merges of `origin/main`
  that carry nothing of their own. A merge `M` qualifies only if
  `git merge-tree --write-tree M^1 M^2` exits 0 and prints the same tree
  as `git rev-parse M^{tree}`: git merged the two parents without
  conflicts, and the commit neither added to nor dropped from that result.
- Every CI check on the pushed head is green, and the latest `ci.yml` run on
  it passed `quality` and `test` (#186).

Stop and ask the user instead when anything deviates: any other commit after
the accepted head, a failed, skipped or pending check, a conflict, or a pull
request the user said to hold. Tags, releases and publishing on the site stay
the user's call.

Apply the rule with the script, not by hand. Run it in the background, from a
checkout of this repository, once the pull request is pushed:

```bash
uv run --locked python scripts/merge_when_green.py <PR> --head <accepted SHA> --review plans/<task>_review.md
uv run --locked python scripts/merge_when_green.py <PR> --head <pushed SHA> --exempt
```

It checks the commits after the head and, for `--exempt`, the paths. When
a branch is otherwise allowed but behind `origin/main`, it asks GitHub once
per head to merge main into it, then checks the new head like any other
(#190); it still stops on a conflict. It waits for every check, merges only the head it checked, and deletes the
remote branch once the pull request reads MERGED. It prints the local
cleanup without running it. A stop (exit 1) or timeout (exit 3) prints its
reason: report it to the user, and don't merge by hand.

## Sessions

Start a fresh agent session for each task or PR-sized slice (issue #143); a
long session carries a large context into every call and is summarized
again and again. The state lives in files, not in the session: a fresh
session reads the issue, the branch's handoff file under `plans/` and
`git log --oneline origin/main..HEAD` on the branch, then carries on.

## Data

- No downloaded data, city layers or results are committed. They live in the
  git-ignored `data/` and `output/` folders.
- `validation/` is an experiment kept apart from the package: nothing under
  `src/` or `tests/` may import it.
- Tests use the made-up demo town (`walkbike_routes.demo`) or small made-up
  tables.
- Local layers a city supplies (sidewalks, signals, address points, school
  boundaries, reviewed gates) are read from paths named in a study config and
  stay out of the repository.

## Design rules

- **The core is destination-neutral.** Nothing under `src/walkbike_routes`
  names a particular city, school or state. California-only sources are
  optional adapters.
- **Route choice comes from named presets** in `presets/`, each with its
  citation. A coefficient taken from a paper is checked against the paper, and
  a test reproduces a small worked example from it.
- **Physical time and generalized cost are kept apart.** Time limits use
  physical time. Route choice uses generalized cost. Reports and docs say
  "route-cost minutes" for the latter, defined where readers meet it (key
  terms, column notes, `docs/routing-methods.md#route-cost-minutes`).
- **Outputs say what they are:** potential flow, not counts, forecasts or risk.

## Gotchas

- Run `make hooks` only in the main checkout, never in a worktree. The
  hooks are shared by every worktree and record the path of the `prek` that
  installed them; after that worktree was deleted, every commit failed with
  `prek: not found`. In a worktree, run `uv sync --locked` and nothing else.
- `validation/` is not in `make check`; it went stale unnoticed (an import
  through a module that did not export it, a test expecting a snap limit the
  core had dropped). CI now runs its type check and tests.
- Review records in `plans/` are committed to a public repository: they
  follow the same rules as any other commit.
- The pre-push hook skips the tests when `make check` passed on the same
  files (only review records in `plans/` may differ since); run `make check`
  on the tree you are about to push. A run with `PYTEST_ARGS`, `make -n`,
  `-t`, `-q` or `-i`, or files changed mid-run records nothing. The skip needs
  a push of one ref (prek passes the hook only the first), shown from the
  `git push` command line, so it works on Linux only; elsewhere the tests run.
- A push whose hooks run for minutes can lose an idle SSH connection. Push
  with keepalives: `ServerAliveInterval 30` under `Host github.com` in
  `~/.ssh/config`, or
  `GIT_SSH_COMMAND="ssh -o ServerAliveInterval=30" git push`.
- The hook revs for `pre-commit-hooks` and `markdownlint-cli2` are not
  updated by Dependabot; run `uv run prek autoupdate` now and then.
- Tests run in parallel (`pytest-xdist`), so a test can run alone on a
  worker. It must not rely on another test having run first, for example on
  maps an earlier test drew into a shared module-scoped run. CI lists the
  slowest tests; check them when a change adds slow ones.
