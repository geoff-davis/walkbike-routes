"""Merge a pull request under the standing approval (AGENTS.md, Merging), then delete its branch.

    uv run --locked python scripts/merge_when_green.py <PR> --head <SHA> --review plans/<task>_review.md
    uv run --locked python scripts/merge_when_green.py <PR> --head <SHA> --exempt

Run it from a checkout of this repository, once the merge is allowed, in the background:
it waits for CI and prints one line per change of state. ``--head`` is the accepted head
of a reviewed slice (``--review`` names its review record), or the pushed head of an
exempt one (``--exempt``). It:

- works only on this repository (``REPO``): every gh call names it and github.com and
  ignores GH_REPO, GH_HOST and gh's configured default host, and git fetches and pushes by its URL, never by ``origin``;
- before anything else, stops on a pull request whose head branch is in another
  repository (a fork) or whose author is not the owner, Dependabot excepted;
- works only on a pull request into main, and stops if it targets anything else;
- merges only once main is in the head's history, so the merge's tree is the head's
  own, the tree CI tested (CI checks out the head itself, not GitHub's merge with the
  base, and each required job passes ``HEAD_STEP`` to show it); when that is all that
  keeps an otherwise allowed head back, asks GitHub once per head to merge main into
  the branch, then waits for the new head and its CI (#190);
- stops before a merge unless main's branch protection makes GitHub refuse to merge a
  branch behind main (strict status checks, enforced for administrators), which
  closes the gap between the script's check and the merge;
- stops unless the pull request's head is that commit or follows it only by allowed
  commits, found by walking first parents from the head back to it, checked when a
  head is first seen and again, against a fresh fetch of main, right before a merge:
  - a commit that changes nothing but the review record (reviewed slices only);
  - a merge whose first parent is on that line and whose second is on origin/main,
    where ``git merge-tree --write-tree`` of the two exits 0 and gives the merge's own
    tree, so it neither resolved a conflict nor added or dropped anything;
- with ``--exempt``, stops unless every path the slice changes is exempt by path:
  ``docs/**`` and ``*.md`` other than AGENTS.md and CLAUDE.md, or ``uv.lock`` alone;
- merges (a merge commit) only once every check on the head has succeeded and the
  latest run of ``.github/workflows/ci.yml`` for that head, on this pull request's
  branch in this repository, has succeeded with each of ``quality`` and ``test`` exactly
  once among its jobs, found through the Actions API (a check of another workflow or a
  commit status with the same name does not count), naming the head it checked, so a
  commit pushed in the meantime is never merged unchecked;
- stops on a failed, cancelled or skipped check, a conflict, a closed or retargeted
  pull request or the timeout, and says which;
- tries a gh or git call that fails (or gives no answer within two minutes) again at
  the next look, up to five in a row, and says which call failed; a merge GitHub
  refuses is reported and tried again, up to five refusals in a row; the timeout
  holds throughout, until a merge is sent: no call starts after it or may outlast it,
  and running out of tries after it is a timeout;
- after its own merge, checks the pull request reads MERGED at the head it merged,
  into main, then deletes the remote branch only while it still points at that head,
  and prints the commands for the local worktree and branch, which it never removes.
  A pull request merged any other way (by someone else, or before this run) is a
  stop, and its branch is left alone.

Exit status: 0 merged, 1 stopped, 2 bad arguments, 3 timed out.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

FIELDS = (
    "state,mergeable,mergeStateStatus,baseRefName,headRefName,headRefOid,isCrossRepository,"
    "statusCheckRollup,author,headRepository,headRepositoryOwner"
)
OWNER, NAME = "geoff-davis", "walkbike-routes"
REPO = f"{OWNER}/{NAME}"  # the only repository this script reads or merges in
HOST = "github.com"  # named in every gh call: gh's configured default host is not used
GH_REPO_ARG = f"{HOST}/{REPO}"  # --repo for gh pr: host, owner and name
REPO_ID = 1467702648  # its numeric ID, as the Actions API gives it
REMOTE = f"git@github.com:{REPO}.git"  # fetched from and pushed to, rather than origin
AUTHORS = (OWNER, "app/dependabot")  # whose pull requests the standing approval covers
CI_WORKFLOW = ".github/workflows/ci.yml"
REQUIRED = ("quality", "test")  # main's required checks: jobs of CI_WORKFLOW
# A step each required job must have run and passed: it confirms the job tested the pull
# request's head, and its presence shows the run used a workflow definition that does so.
HEAD_STEP = "Confirm the pull request head is what is tested"
MAIN_REF = "refs/merge-when-green/main"  # where main and the pull request are fetched to
PR_REF = "refs/merge-when-green/pr"
GH_ENV_DROPPED = ("GH_REPO", "GH_HOST")  # would point gh at another repository
LOOKS = 5  # failed gh or git calls (or refused merges) in a row before giving up
MAX_STEPS = 500  # commits walked from the head before giving up on finding the accepted one
CALL_TIMEOUT_S = 120  # a gh or git call taking longer is a failed call
BASE = "main"  # the only target: AGENTS.md's rule is about merges of origin/main
BEHIND = f"branch behind {BASE}"  # head_problem's answer when only that keeps a head back
REFUSED = " (refused)"  # ends a behind() answer that should stop the run
RECHECK = "state,baseRefName,headRefOid"  # read again right before updating the branch
REVIEW_RECORD = re.compile(r"plans/[^/]+_review\.md")
# Agent instructions are reviewed although they are Markdown (AGENTS.md, Review: When),
# in any folder.
NOT_EXEMPT = ("AGENTS.md", "CLAUDE.md")

Runner = Callable[..., str]  # (args, timeout=None) -> what it printed


def _text(b: bytes | None) -> str:
    """Bytes as text that keeps them exactly: no newline translation, and any byte that
    is not UTF-8 kept as a surrogate, as Python does for file names and arguments."""
    return (b or b"").decode("utf-8", "surrogateescape")


def _show(s: str) -> str:
    """Text safe to print: a path with control characters or undecodable bytes, or one
    the terminal's encoding cannot show (an ASCII locale, say), escaped."""
    try:
        s.encode(sys.stdout.encoding or "utf-8")
    except UnicodeEncodeError:
        return ascii(s)
    return s if s.isprintable() else ascii(s)


def _bytes(path: str) -> bytes:
    """The bytes of a path read from git's output (see _text)."""
    return path.encode("utf-8", "surrogateescape")


# What gh pr merge prints on stderr, and exits 0, when the pull request was merged before
# it sent anything (pkg/cmd/pr/merge/merge.go: "%s Pull request %s#%d was already merged"),
# after its warning icon, coloured when gh thinks it writes to a terminal. Its success
# line, "%s Merged pull request %s#%d (%s)", carries the title, so it is told apart by
# the whole line, not by words that a title may also hold.
_COLOUR = re.compile(r"\x1b\[[0-9;]*m")


def _already_merged(said: str, pr: int) -> bool:
    """Whether gh said this pull request was already merged."""
    warning = re.compile(rf"\S+ Pull request [^\s#]+#{pr} was already merged")
    return any(warning.fullmatch(_COLOUR.sub("", x).strip()) for x in said.splitlines())


def _no_time(args: list[str]) -> subprocess.CalledProcessError:
    return subprocess.CalledProcessError(124, args, "", "error: no time left before the deadline")


def _call(args: list[str], timeout: float | None) -> subprocess.CompletedProcess[bytes]:
    """Run a command; a call that fails, or gives no answer within ``timeout`` seconds
    (at most CALL_TIMEOUT_S), raises CalledProcessError, and with no time left it is not
    started. It reads nothing from the terminal, so gh never stops to ask a question."""
    limit = CALL_TIMEOUT_S if timeout is None else min(timeout, CALL_TIMEOUT_S)
    if limit <= 0:
        raise _no_time(args)
    env = {k: v for k, v in os.environ.items() if k not in GH_ENV_DROPPED}
    try:
        done = subprocess.run(
            args, capture_output=True, stdin=subprocess.DEVNULL, timeout=limit, env=env
        )
    except subprocess.TimeoutExpired as e:
        raise subprocess.CalledProcessError(
            124, args, "", f"error: no answer after {limit:g} s"
        ) from e
    if done.returncode:
        raise subprocess.CalledProcessError(
            done.returncode, args, _text(done.stdout), _text(done.stderr)
        )
    return done


def run(args: list[str], timeout: float | None = None) -> str:
    """A command's output, its bytes kept exactly."""
    return _text(_call(args, timeout).stdout)


def run_merge(args: list[str], timeout: float | None = None) -> str:
    """Everything ``gh pr merge`` printed: when someone else merged the pull request
    first, gh exits 0 and says so only on stderr."""
    done = _call(args, timeout)
    return _text(done.stdout) + _text(done.stderr)


class LookFailed(Exception):
    """A gh or git call failed, so it may succeed if tried again."""


def _failure(e: subprocess.CalledProcessError) -> str:
    """The telling line of what a failed call printed on stderr, or the error itself.

    That is the first line git or ssh marks as the error ("ssh: ...", "fatal: ...",
    "error: ..."), as git ends a failed fetch with advice; otherwise the last line.
    """
    lines = [line.strip() for line in (e.stderr or "").splitlines() if line.strip()]
    marked = [x for x in lines if x.lower().startswith(("ssh:", "fatal:", "error:"))]
    return (marked or lines or [str(e)])[0 if marked else -1]


def _git(sh: Runner, what: str, *args: str) -> str:
    """Run git, raising LookFailed (with what it was doing) if it fails."""
    try:
        return sh(["git", *args])
    except subprocess.CalledProcessError as e:
        raise LookFailed(f"could not {what}: {_failure(e)}") from e


def _is_ancestor(sh: Runner, a: str, b: str) -> bool:
    """Whether commit a is in b's history; LookFailed if git cannot tell."""
    try:
        sh(["git", "merge-base", "--is-ancestor", a, b])
        return True
    except subprocess.CalledProcessError as e:
        if e.returncode == 1:
            return False
        raise LookFailed(f"could not compare {a[:7]} with {b[:7]}: {_failure(e)}") from e


def checks(view: dict[str, Any]) -> tuple[str, str]:
    """Whether the head's checks allow a merge: ("ok" | "wait" | "stop", reason).

    Every check must have succeeded, not only the required ones: AGENTS.md stops on a
    failed, skipped or pending check.
    """
    bad, running, seen = [], [], set()
    for c in view.get("statusCheckRollup") or []:
        name = c.get("name") or c.get("context") or "?"
        seen.add(name)
        if "context" in c:  # a commit status
            state = (c.get("state") or "").upper()
            if state in ("PENDING", "EXPECTED"):
                running.append(name)
            elif state != "SUCCESS":
                bad.append(f"{name} ({state.lower() or 'no state'})")
        elif (c.get("status") or "").upper() != "COMPLETED":
            running.append(name)
        elif (c.get("conclusion") or "").upper() != "SUCCESS":
            bad.append(f"{name} ({(c.get('conclusion') or 'no result').lower()})")
    if bad:
        return "stop", "checks not green: " + ", ".join(sorted(bad))
    if running:
        return "wait", "checks running: " + ", ".join(sorted(running))
    missing = [n for n in REQUIRED if n not in seen]
    if missing:
        return "wait", "waiting for checks: " + ", ".join(missing)
    return "ok", "checks passed"


def origin_problem(view: dict[str, Any]) -> str:
    """Why the standing approval does not cover a pull request by where it comes from, or ""."""
    if view.get("isCrossRepository") is not False:
        return "its head branch is in another repository (a fork)"
    owner = (view.get("headRepositoryOwner") or {}).get("login")
    name = (view.get("headRepository") or {}).get("name")
    if (owner, name) != (OWNER, NAME):
        return f"its head branch is in {_show(f'{owner}/{name}')}, not {REPO}"
    author = (view.get("author") or {}).get("login")
    if author not in AUTHORS:
        return f"it was opened by {_show(str(author))}, not by {OWNER} or Dependabot"
    return ""


def ci_problem(sha: str, branch: str, gh: Runner) -> tuple[str, str]:
    """Whether CI_WORKFLOW's latest run for the head allows a merge: ("ok" | "wait" | "stop", reason).

    The run must be a pull_request run of this repository's branch at that commit; its
    jobs (of its latest attempt) must hold each required name exactly once, succeeded.
    Raises LookFailed when a gh call fails or gives an answer that cannot be read.
    """
    try:
        rules = json.loads(
            gh(
                [
                    "gh",
                    "api",
                    "--method",
                    "GET",
                    f"repos/{REPO}/branches/main/protection",
                    "--hostname",
                    HOST,
                ]
            )
        )
        status = rules.get("required_status_checks") or {}
        if (
            status.get("strict") is not True
            or not set(REQUIRED) <= set(status.get("contexts") or [])
            or (rules.get("enforce_admins") or {}).get("enabled") is not True
        ):
            return "stop", (
                "main's branch protection must require quality and test and that a branch"
                " is up to date before merging, for administrators too; without it GitHub"
                " may merge onto a main CI did not test"
            )
        runs = json.loads(
            gh(
                [
                    "gh",
                    "api",
                    "--method",
                    "GET",
                    f"repos/{REPO}/actions/workflows/{CI_WORKFLOW.rsplit('/', 1)[-1]}/runs",
                    "-f",
                    f"head_sha={sha}",
                    "-f",
                    "event=pull_request",
                    "-f",
                    "per_page=100",
                    "--hostname",
                    HOST,
                ]
            )
        ).get("workflow_runs", [])
        ours = [
            r
            for r in runs
            if r.get("path") == CI_WORKFLOW
            and r.get("event") == "pull_request"
            and r.get("head_sha") == sha
            and r.get("head_branch") == branch
            and (r.get("head_repository") or {}).get("id") == REPO_ID
        ]
        if not ours:
            return "wait", f"waiting for a {CI_WORKFLOW} run on {sha[:7]}"
        latest = max(ours, key=lambda r: r["id"])
        if latest.get("status") != "completed":
            return "wait", f"{CI_WORKFLOW} run {latest['id']} is {latest.get('status')}"
        if latest.get("conclusion") != "success":
            return "stop", f"{CI_WORKFLOW} run {latest['id']} ended {latest.get('conclusion')}"
        listed = json.loads(
            gh(
                [
                    "gh",
                    "api",
                    "--method",
                    "GET",
                    f"repos/{REPO}/actions/runs/{latest['id']}/jobs",
                    "-f",
                    "filter=latest",
                    "-f",
                    "per_page=100",
                    "--hostname",
                    HOST,
                ]
            )
        )
        jobs = listed["jobs"]
        if not isinstance(jobs, list) or not all(
            isinstance(j, dict)
            and isinstance(j.get("name"), str)
            and isinstance(j.get("steps"), list)
            and all(isinstance(t, dict) for t in j["steps"])
            for j in jobs
        ):
            raise ValueError(f"unreadable jobs list: {_show(repr(jobs))}")
        if listed.get("total_count") != len(jobs):
            return "stop", (
                f"{CI_WORKFLOW} run {latest['id']} lists {len(jobs)} of"
                f" {listed.get('total_count')} jobs; cannot tell each required job ran once"
            )
    except subprocess.CalledProcessError as e:
        raise LookFailed(f"could not read the {CI_WORKFLOW} runs: {_failure(e)}") from e
    except (ValueError, AttributeError, KeyError, TypeError) as e:
        raise LookFailed(f"could not read the {CI_WORKFLOW} runs: {e!r}") from e
    for name in REQUIRED:
        found = [j for j in jobs if j.get("name") == name]
        if len(found) != 1:
            return "stop", f"{CI_WORKFLOW} run {latest['id']} has {len(found)} jobs named {name}"
        if found[0].get("conclusion") != "success":
            return "stop", f"{CI_WORKFLOW} job {name} ended {found[0].get('conclusion')}"
        steps = [t for t in found[0]["steps"] if t.get("name") == HEAD_STEP]
        if len(steps) != 1 or steps[0].get("conclusion") != "success":
            return "stop", (
                f"{CI_WORKFLOW} job {name} did not pass the step {HEAD_STEP!r} once: the run"
                " may predate the workflow that tests the pull request's own head"
            )
    return "ok", "checks passed"


def decide(view: dict[str, Any]) -> tuple[str, str]:
    """The next step for a pull request: (action, reason).

    Actions: done, stop, merge, wait, and update: every check passed and GitHub's only
    objection is that the branch is behind main (#190).
    """
    if view["state"] == "MERGED":
        return "done", "merged"
    if view["state"] == "CLOSED":
        return "stop", "the pull request is closed"
    verdict, why = checks(view)
    if verdict == "stop":
        return "stop", why
    merge_state = view.get("mergeStateStatus") or "UNKNOWN"
    if merge_state == "DIRTY" or view.get("mergeable") == "CONFLICTING":
        return "stop", "conflicts with main: merge origin/main into the branch and resolve them"
    if verdict == "wait":
        return "wait", why
    if merge_state in ("CLEAN", "HAS_HOOKS"):
        return "merge", why
    if merge_state == "BEHIND":
        return "update", f"checks passed, {BEHIND}"
    return "wait", f"checks passed, GitHub says {merge_state.lower()}"  # UNKNOWN, BLOCKED


def _paths(out: str) -> list[str]:
    """The paths git printed with -z: NUL-separated, never quoted or escaped."""
    return [p for p in out.split("\0") if p]


def exempt_problem(paths: list[str]) -> str:
    """Why a slice changing these paths is not exempt from review by path, or ""."""
    if not paths:
        return "it changes no file"
    if paths == ["uv.lock"]:
        return ""
    reviewed = [
        p
        for p in paths
        if p.rsplit("/", 1)[-1] in NOT_EXEMPT or not (p.startswith("docs/") or p.endswith(".md"))
    ]
    if reviewed:
        return (
            "not exempt by path: "
            + ", ".join(_show(r) for r in reviewed[:5])
            + (", ..." if len(reviewed) > 5 else "")
        )
    return ""


def head_problem(pr: int, head: str, accepted: str, review: str | None, sh: Runner) -> str:
    """Why ``head`` may not be merged as ``accepted`` plus allowed commits, or "" if it may.

    ``review`` is the slice's review record, the one file a commit after the accepted
    head may change; None for an exempt slice, which is checked by path instead.
    Raises LookFailed when a git call fails, as a network error says nothing about
    the commits.
    """
    _git(
        sh,
        f"fetch {BASE} and the pull request",
        "fetch",
        "--quiet",
        "--no-tags",
        REMOTE,
        f"+refs/heads/{BASE}:{MAIN_REF}",
        f"+refs/pull/{pr}/head:{PR_REF}",
    )
    try:
        sh(["git", "cat-file", "-e", f"{head}^{{commit}}"])
    except subprocess.CalledProcessError as e:  # pushed again since GitHub's answer, say
        raise LookFailed(f"the fetch did not bring {head[:7]}: {_failure(e)}") from e
    main = MAIN_REF
    if not _is_ancestor(sh, accepted, head):
        return f"{accepted[:7]} is not in its history"
    at = head
    for _ in range(MAX_STEPS):
        if at == accepted:
            break
        if not _is_ancestor(sh, accepted, at):
            return f"{accepted[:7]} is not on its first-parent line"
        line = _git(sh, f"read commit {at[:7]}", "rev-list", "--parents", "-n", "1", at).split()
        parents = line[1:]
        if len(parents) == 1:
            changed = _paths(
                _git(
                    sh,
                    f"list the files {at[:7]} changes",
                    "diff-tree",
                    "-z",
                    "--no-commit-id",
                    "--name-only",
                    "-r",
                    "--no-renames",
                    at,
                )
            )
            # Compared as bytes: git's output is read as UTF-8 and the argument in the
            # locale's encoding, so one name can be two different strings.
            if review is None or [_bytes(c) for c in changed] != [os.fsencode(review)]:
                allowed = (
                    "only merges of origin/main" if review is None else f"only {_show(review)}"
                )
                what = ", ".join(_show(c) for c in changed[:5]) or "nothing"
                return f"commit {at[:7]} changes {what}, and after it {allowed} may change"
        elif len(parents) == 2:
            first, second = parents
            if not _is_ancestor(sh, second, main):
                return f"merge {at[:7]}: its second parent {second[:7]} is not on origin/{BASE}"
            try:
                clean = sh(["git", "merge-tree", "--write-tree", first, second]).split()
            except subprocess.CalledProcessError as e:
                if e.returncode == 1:  # git merge-tree's answer for a conflict
                    return f"merge {at[:7]}: its parents conflict, so it was resolved by hand"
                raise LookFailed(
                    f"could not merge {first[:7]} and {second[:7]}: {_failure(e)}"
                ) from e
            tree = _git(sh, f"read the tree of {at[:7]}", "rev-parse", f"{at}^{{tree}}").strip()
            if not clean or clean[0] != tree:
                return f"merge {at[:7]}: its tree is not the clean merge of its parents"
        else:
            return f"commit {at[:7]} has {len(parents)} parents"
        at = parents[0]
    else:
        return f"{accepted[:7]} is more than {MAX_STEPS} commits back"
    if review is None:
        start = _git(sh, f"find where {head[:7]} left {BASE}", "merge-base", main, head).strip()
        paths = _git(
            sh, "list the slice's files", "diff", "-z", "--name-only", "--no-renames", start, head
        )
        why = exempt_problem(_paths(paths))
        if why:
            return why
    if not _is_ancestor(sh, main, head):
        return BEHIND  # last: everything else about the head allows it
    return ""


def update_branch(pr: int, head: str, gh: Runner) -> str:
    """Ask GitHub to merge main into the pull request's branch, if its head is still ``head``.

    GitHub's update is a merge commit (the REST call has no rebase), which head_problem
    then allows only as a clean merge of main that carries nothing of its own (#190).
    Returns "" when GitHub took the request, else why not: a definite refusal (an HTTP
    4xx answer) starts with "refused", anything else (no answer, a server error) with
    "unknown", as GitHub may still be doing it. Send it at most once per head.
    """
    try:
        gh(
            [
                "gh",
                "api",
                "--method",
                "PUT",
                f"repos/{REPO}/pulls/{pr}/update-branch",
                "-f",
                f"expected_head_sha={head}",
                "--hostname",
                HOST,
            ]
        )
    except subprocess.CalledProcessError as e:
        said = _failure(e)
        kind = "refused" if re.search(r"\(HTTP 4\d\d\)", str(e.stderr or "")) else "unknown"
        return f"{kind}: GitHub did not confirm the update: {said}"
    return ""


def remove_branch(view: dict[str, Any], sh: Runner) -> bool:
    """Delete the merged remote branch if it still points at the merged head; False if that failed.

    The deletion carries the merged head as the expected old value, so git refuses it
    if the branch moved after it was looked at. The local worktree and branch are left
    alone: git worktree remove deletes ignored files and can drop a detached commit.
    """
    branch, head = view["headRefName"], view["headRefOid"]
    ref = f"refs/heads/{branch}"
    try:
        sh(["git", "push", "--quiet", f"--force-with-lease={ref}:{head}", REMOTE, f":{ref}"])
        print(f"deleted the remote branch {branch}")
    except subprocess.CalledProcessError:
        # Refused or failed: look again, since it may be gone or have moved.
        try:
            now_at = sh(["git", "ls-remote", REMOTE, ref]).split()
        except subprocess.CalledProcessError as e:
            print(f"could not delete or look up the remote branch {branch}: {_failure(e)}")
            return False
        if not now_at:
            print(f"remote branch {branch} already gone")
        elif now_at[0] != head:
            print(
                f"remote branch {branch} has moved past the merged head ({now_at[0][:7]}): left alone"
            )
        else:
            print(f"could not delete the remote branch {branch}")
            return False
    # Quoted for pasting into a shell: git allows ; $ ` ' & and more in branch names.
    quoted = shlex.quote(ref)
    print(
        "the local side is yours to tidy: git worktree remove <its path> (it also deletes"
        f" ignored files), then git update-ref -d {quoted} {head}, which deletes"
        " the branch only while it is still at the merged commit"
    )
    return True


def main(
    argv: list[str],
    gh: Runner = run,
    sh: Runner = run,
    sleep: Callable[[float], None] = time.sleep,
    now: Callable[[], float] = time.monotonic,
    merge: Runner = run_merge,
) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("pr", type=int)
    p.add_argument(
        "--head", required=True, help="the accepted head, or an exempt slice's pushed head"
    )
    kind = p.add_mutually_exclusive_group(required=True)
    kind.add_argument("--review", help="the slice's review record, plans/<task>_review.md")
    kind.add_argument(
        "--exempt", action="store_true", help="the slice is exempt from review by path"
    )
    p.add_argument("--timeout-min", type=float, default=60)
    p.add_argument("--interval", type=float, default=30, help="seconds between looks")
    a = p.parse_args(argv)
    if a.review is not None and not REVIEW_RECORD.fullmatch(a.review):
        p.error(f"--review must be plans/<task>_review.md, not {ascii(a.review)}")
    if not re.fullmatch(r"[0-9a-f]{40}", a.head):
        p.error("--head must be a full 40-character commit SHA")

    deadline, last, merge_sent, grace = now() + 60 * a.timeout_min, None, "", 0
    checked: set[str] = set()  # heads found allowed, to stop early on one that is not
    updated: set[str] = set()  # heads GitHub was asked to bring up to date with main, once each
    failures = 0  # failed git calls in a row while checking a head
    view_failures = 0  # failed reads of the pull request in a row
    refused = 0  # merges GitHub refused (or that failed) in a row

    def pause(seconds: float) -> None:
        """Sleep, but not past the deadline while no merge has been sent."""
        sleep(seconds if merge_sent else max(0.0, min(seconds, deadline - now())))

    def timed_out(last_reason: str) -> int:
        print(f"timed out after {a.timeout_min:g} minutes, last: {last_reason}")
        return 3

    def bounded(runner: Runner) -> Runner:
        """The runner, each call given no more than the time left before the deadline and
        none started once it has passed; after a merge is sent, only the per-call limit."""

        def call(args: list[str]) -> str:
            if merge_sent:
                return runner(args, None)
            left = deadline - now()
            if left <= 0:
                raise _no_time(args)
            return runner(args, left)

        return call

    gh_, sh_ = bounded(gh), bounded(sh)

    def behind(pr: int, sha: str, action: str) -> str:
        """For a head allowed but behind main: bring it up to date when nothing else keeps it
        back (``action`` is update), at most once; say what is happening."""
        if action != "update":  # a check still running, say: the update can wait for it
            return "to be brought up to date once nothing else keeps it back"
        if sha in updated:
            return f"asked GitHub to merge {BASE} into it; waiting for the new head"
        # Read again right before the write: the call pins the head, not the base (UB-03).
        try:
            now_ = json.loads(
                gh_(["gh", "pr", "view", str(pr), "--repo", GH_REPO_ARG, "--json", RECHECK])
            )
            changed = (
                now_["state"] != "OPEN" or now_["baseRefName"] != BASE or now_["headRefOid"] != sha
            )
        except subprocess.CalledProcessError as e:  # tried again at the next look (UB-05)
            raise LookFailed(f"could not read the pull request again: {_failure(e)}") from e
        except (ValueError, KeyError, TypeError) as e:
            raise LookFailed(f"could not read the pull request again: {e!r}") from e
        if changed:
            return "the pull request changed; looking again before any update"
        updated.add(sha)  # whatever the answer: once per head (UB-04)
        said = update_branch(pr, sha, gh_)
        if said.startswith("refused"):
            return f"{said}{REFUSED}"
        if said:
            return f"{said}; not sent again, waiting for the new head"
        return f"asked GitHub to merge {BASE} into it; waiting for the new head"

    while True:
        if not merge_sent and now() >= deadline:
            return timed_out(last or "no answer")
        try:
            view = json.loads(
                gh_(["gh", "pr", "view", str(a.pr), "--repo", GH_REPO_ARG, "--json", FIELDS])
            )
        except subprocess.CalledProcessError as e:
            view_failures += 1
            print(
                f"{datetime.now():%H:%M:%S} #{a.pr} could not read the pull request:"
                f" {_failure(e)} ({view_failures} of {LOOKS} tries)",
                flush=True,
            )
            if not merge_sent and now() >= deadline:
                return timed_out("could not read the pull request")
            if view_failures >= LOOKS:
                return 1
            last = None
            pause(a.interval)
            continue
        view_failures = 0
        sha = view["headRefOid"]
        outside = origin_problem(view)
        if outside:
            print(f"{datetime.now():%H:%M:%S} #{a.pr} {sha[:7]} stop: not covered: {outside}")
            return 1
        action, reason = decide(view)
        if action != "stop" and view["baseRefName"] != BASE:
            action, reason = "stop", f"the pull request targets {view['baseRefName']}, not {BASE}"
        if action == "done" and merge_sent != sha:
            # Merged by someone else, or by an earlier run: nothing here checked that head
            # at that merge, so its branch is not this run's to delete.
            by = f"this run's merge of {merge_sent[:7]}" if merge_sent else "this run"
            action, reason = (
                "stop",
                f"merged at {sha[:7]}, but not by {by}: the branch is left alone",
            )
        if (
            action in ("merge", "wait", "update")
            and not merge_sent
            and (action in ("merge", "update") or sha not in checked)
        ):
            # Checked again right before every merge, as main may have moved since the
            # last look (an exempt slice's paths depend on where it left main).
            why: str | None
            try:
                why = head_problem(a.pr, sha, a.head, a.review, sh_)
                if why == BEHIND:
                    why, action, reason = None, "wait", f"{BEHIND}: {behind(a.pr, sha, action)}"
                    if reason.endswith(REFUSED):
                        why = reason
                elif why == "" and action == "update":  # GitHub has not seen main's commit yet
                    action, reason = "wait", f"GitHub says {BEHIND}, but {BASE} is in its history"
                if why == "" and action == "merge":
                    verdict, said = ci_problem(sha, view["headRefName"], gh_)
                    if verdict != "ok":  # the head is allowed; its CI run is not done or not green
                        action, reason = verdict, said
                failures = 0
            except LookFailed as e:
                failures += 1
                tried = f"{e} ({failures} of {LOOKS} tries)"
                if failures >= LOOKS and now() >= deadline:
                    return timed_out(f"could not check the head: {tried}")
                why = tried if failures >= LOOKS else None
                if why is None:
                    action, reason = "wait", f"could not check the head: {tried}"
            if why:
                action, reason = "stop", f"head may not be merged under {a.head[:7]}: {why}"
            elif why == "":
                checked.add(sha)
        line = f"#{a.pr} {sha[:7]} {action}: {reason}"
        if line != last:
            print(f"{datetime.now():%H:%M:%S} {line}", flush=True)
            last = line
        if action == "done":
            return 0 if remove_branch(view, sh) else 1
        if action == "stop":
            return 1
        if merge_sent:
            # A merge was sent: wait for GitHub to report it, without sending another.
            grace += 1
            if merge_sent != sha or grace > 20:
                print(f"merge sent for {merge_sent[:7]} but not reported: look at the pull request")
                return 1
            pause(5)
            continue
        if now() >= deadline:
            return timed_out(reason)
        if action == "merge":
            try:
                said = merge(
                    [
                        "gh",
                        "pr",
                        "merge",
                        str(a.pr),
                        "--repo",
                        GH_REPO_ARG,
                        "--merge",
                        "--match-head-commit",
                        sha,
                    ]
                )
                if _already_merged(said, a.pr):
                    # gh read the pull request as merged before sending anything, and exits
                    # 0: someone else's merge, so the branch is not this run's to delete.
                    print(
                        f"{datetime.now():%H:%M:%S} #{a.pr} {sha[:7]} stop: merged by someone"
                        " else just before this run's merge: the branch is left alone",
                        flush=True,
                    )
                    return 1
                merge_sent, refused = sha, 0
            except subprocess.CalledProcessError as e:
                # Most often a push or a check changed since the look: look again rather than stop.
                refused += 1
                print(
                    f"{datetime.now():%H:%M:%S} #{a.pr} merge refused ({refused} of {LOOKS}):"
                    f" {_failure(e)}",
                    flush=True,
                )
                if refused >= LOOKS:
                    return timed_out("merge refused") if now() >= deadline else 1
                last = None  # print the next look even if it reads as before
        pause(a.interval if action == "wait" else 5)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
