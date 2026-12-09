"""Merge a pull request under the standing approval (AGENTS.md, Merging), then delete its branch.

    uv run --locked python scripts/merge_when_green.py <PR> --head <SHA> --review plans/<task>_review.md
    uv run --locked python scripts/merge_when_green.py <PR> --head <SHA> --exempt

Run it from a checkout of this repository, once the merge is allowed, in the background:
it waits for CI and prints one line per change of state. ``--head`` is the accepted head
of a reviewed slice (``--review`` names its review record), or the pushed head of an
exempt one (``--exempt``). It:

- stops unless the pull request's head is that commit or follows it only by allowed
  commits, found by walking first parents from the head back to it:
  - a commit that changes nothing but the review record (reviewed slices only);
  - a merge whose first parent is on that line and whose second is on origin/main,
    where ``git merge-tree --write-tree`` of the two exits 0 and gives the merge's own
    tree, so it neither resolved a conflict nor added or dropped anything;
- with ``--exempt``, stops unless every path the slice changes is exempt by path:
  ``docs/**`` and ``*.md`` other than AGENTS.md and CLAUDE.md, or ``uv.lock`` alone;
- merges (a merge commit) only once every check on the head has succeeded, ``quality``
  and ``test`` among them, naming the head it checked, so a commit pushed in the
  meantime is never merged unchecked;
- stops on a failed, cancelled or skipped check, a conflict, a closed or retargeted
  pull request or the timeout, and says which;
- tries a gh or git call that fails while looking again at the next look, up to five
  in a row, and says which call failed; a merge GitHub refuses is reported and tried
  again, up to five refusals in a row;
- after the merge, checks the pull request reads MERGED, then deletes the remote branch
  only while it still points at the merged head, and prints the commands for the local
  worktree and branch, which it never removes.

Exit status: 0 merged, 1 stopped, 2 bad arguments, 3 timed out.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

FIELDS = "state,mergeable,mergeStateStatus,baseRefName,headRefName,headRefOid,isCrossRepository,statusCheckRollup"
REQUIRED = ("quality", "test")  # main's required checks
LOOKS = 5  # failed gh or git calls (or refused merges) in a row before giving up
MAX_STEPS = 500  # commits walked from the head before giving up on finding the accepted one
REVIEW_RECORD = re.compile(r"plans/[^/]+_review\.md")
# Agent instructions are reviewed although they are Markdown (AGENTS.md, Review: When).
NOT_EXEMPT = ("AGENTS.md", "CLAUDE.md")

Runner = Callable[[list[str]], str]


def run(args: list[str]) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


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


def decide(view: dict[str, Any]) -> tuple[str, str]:
    """The next step for a pull request: (action, reason). Actions: done, stop, merge, wait."""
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
    return "wait", f"checks passed, GitHub says {merge_state.lower()}"  # UNKNOWN, BLOCKED


def exempt_problem(paths: list[str]) -> str:
    """Why a slice changing these paths is not exempt from review by path, or ""."""
    if not paths:
        return "it changes no file"
    if paths == ["uv.lock"]:
        return ""
    reviewed = [
        p
        for p in paths
        if not (p.startswith("docs/") or (p.endswith(".md") and p not in NOT_EXEMPT))
    ]
    if reviewed:
        return (
            "not exempt by path: "
            + ", ".join(reviewed[:5])
            + (", ..." if len(reviewed) > 5 else "")
        )
    return ""


def head_problem(
    pr: int, head: str, accepted: str, review: str | None, base: str, sh: Runner
) -> str:
    """Why ``head`` may not be merged as ``accepted`` plus allowed commits, or "" if it may.

    ``review`` is the slice's review record, the one file a commit after the accepted
    head may change; None for an exempt slice, which is checked by path instead.
    Raises LookFailed when a git call fails, as a network error says nothing about
    the commits.
    """
    _git(
        sh,
        f"fetch {base} and the pull request",
        "fetch",
        "--quiet",
        "origin",
        base,
        f"refs/pull/{pr}/head",
    )
    try:
        sh(["git", "cat-file", "-e", f"{head}^{{commit}}"])
    except subprocess.CalledProcessError as e:  # pushed again since GitHub's answer, say
        raise LookFailed(f"the fetch did not bring {head[:7]}: {_failure(e)}") from e
    main = f"refs/remotes/origin/{base}"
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
            changed = _git(
                sh,
                f"list the files {at[:7]} changes",
                "diff-tree",
                "--no-commit-id",
                "--name-only",
                "-r",
                "--no-renames",
                at,
            ).split("\n")
            changed = [p for p in changed if p]
            if review is None or changed != [review]:
                allowed = "only merges of origin/main" if review is None else f"only {review}"
                what = ", ".join(changed[:5]) or "nothing"
                return f"commit {at[:7]} changes {what}, and after it {allowed} may change"
        elif len(parents) == 2:
            first, second = parents
            if not _is_ancestor(sh, second, main):
                return f"merge {at[:7]}: its second parent {second[:7]} is not on origin/{base}"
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
        start = _git(sh, f"find where {head[:7]} left {base}", "merge-base", main, head).strip()
        paths = _git(
            sh, "list the slice's files", "diff", "--name-only", "--no-renames", start, head
        )
        return exempt_problem([p for p in paths.split("\n") if p])
    return ""


def remove_branch(view: dict[str, Any], sh: Runner) -> bool:
    """Delete the merged remote branch if it still points at the merged head; False if that failed.

    The deletion carries the merged head as the expected old value, so git refuses it
    if the branch moved after it was looked at. The local worktree and branch are left
    alone: git worktree remove deletes ignored files and can drop a detached commit.
    """
    branch, head = view["headRefName"], view["headRefOid"]
    if view.get("isCrossRepository"):
        print(f"{branch} is a fork's branch: left alone")
        return True
    ref = f"refs/heads/{branch}"
    try:
        sh(["git", "push", "--quiet", f"--force-with-lease={ref}:{head}", "origin", f":{ref}"])
        print(f"deleted the remote branch {branch}")
    except subprocess.CalledProcessError:
        # Refused or failed: look again, since it may be gone or have moved.
        try:
            now_at = sh(["git", "ls-remote", "origin", ref]).split()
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
        p.error(f"--review must be plans/<task>_review.md, not {a.review!r}")
    if not re.fullmatch(r"[0-9a-f]{40}", a.head):
        p.error("--head must be a full 40-character commit SHA")

    deadline, last, merge_sent, grace = now() + 60 * a.timeout_min, None, "", 0
    base = ""  # the target branch first seen: a retargeted pull request stops the script
    allowed: set[str] = set()  # heads already checked and found allowed
    failures = 0  # failed git calls in a row while checking a head
    view_failures = 0  # failed reads of the pull request in a row
    refused = 0  # merges GitHub refused (or that failed) in a row
    while True:
        try:
            view = json.loads(gh(["gh", "pr", "view", str(a.pr), "--json", FIELDS]))
        except subprocess.CalledProcessError as e:
            view_failures += 1
            print(
                f"{datetime.now():%H:%M:%S} #{a.pr} could not read the pull request: {_failure(e)} ({view_failures} of {LOOKS} tries)",
                flush=True,
            )
            if view_failures >= LOOKS:
                return 1
            last = None
            sleep(a.interval)
            continue
        view_failures = 0
        action, reason = decide(view)
        base = base or view["baseRefName"]
        sha = view["headRefOid"]
        if action != "done" and view["baseRefName"] != base:
            action, reason = (
                "stop",
                f"the pull request now targets {view['baseRefName']}, not {base}",
            )
        elif action not in ("done", "stop") and sha not in allowed:
            # A stop from decide (a failed check, a conflict, closed) stands as it is.
            why: str | None
            try:
                why = head_problem(a.pr, sha, a.head, a.review, base, sh)
                failures = 0
            except LookFailed as e:
                failures += 1
                tried = f"{e} ({failures} of {LOOKS} tries)"
                why = tried if failures >= LOOKS else None
                if why is None:
                    action, reason = "wait", f"could not check the head: {tried}"
            if why:
                action, reason = "stop", f"head may not be merged under {a.head[:7]}: {why}"
            elif why == "":
                allowed.add(sha)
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
            sleep(5)
            continue
        if now() > deadline:
            print(f"timed out after {a.timeout_min:g} minutes, last: {reason}")
            return 3
        if action == "merge":
            try:
                gh(["gh", "pr", "merge", str(a.pr), "--merge", "--match-head-commit", sha])
                merge_sent, refused = sha, 0
            except subprocess.CalledProcessError as e:
                # Most often a push or a check changed since the look: look again rather than stop.
                refused += 1
                print(
                    f"{datetime.now():%H:%M:%S} #{a.pr} merge refused ({refused} of {LOOKS}): {_failure(e)}",
                    flush=True,
                )
                if refused >= LOOKS:
                    return 1
                last = None  # print the next look even if it reads as before
        sleep(a.interval if action == "wait" else 5)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
