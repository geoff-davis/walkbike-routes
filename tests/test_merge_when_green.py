"""scripts/merge_when_green.py against a real git repository, with gh's answers scripted.

Each test builds a small repository with a bare ``origin`` beside it. The pull request's
head is published as ``refs/pull/7/head`` and ``refs/heads/task``, as GitHub keeps them,
so the script's fetch, ``git merge-tree`` comparison and branch deletion all run for real.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "merge_when_green.py"
_spec = importlib.util.spec_from_file_location("merge_when_green", SCRIPT)
assert _spec is not None and _spec.loader is not None
mwg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mwg)

REVIEW = "plans/task_review.md"
# The repository the script is bound to, spelled out here so these tests also run
# against a base that predates the constants (scripts/fails_on_base.sh).
OWNER, NAME = "geoff-davis", "walkbike-routes"
REPO = f"{OWNER}/{NAME}"
GH_REPO_ARG = f"github.com/{REPO}"
REPO_ID = 1467702648
CI_WORKFLOW = ".github/workflows/ci.yml"
HEAD_STEP = "Confirm the pull request head is what is tested"
GREEN = [
    {"__typename": "CheckRun", "name": "quality", "status": "COMPLETED", "conclusion": "SUCCESS"},
    {"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"},
]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


class Repo:
    """A working clone of a bare origin, in the current directory."""

    def __init__(self, root: Path) -> None:
        self.origin = root / "origin.git"
        git("init", "--quiet", "--bare", "-b", "main", str(self.origin))
        git("init", "--quiet", "-b", "main")
        git("remote", "add", "origin", str(self.origin))
        self.base = self.commit({"a.txt": "one\n", "src/x.py": "x = 1\n"}, "start")
        git("push", "--quiet", "origin", "main")

    def commit(self, files: dict[str, str], message: str) -> str:
        for name, text in files.items():
            Path(name).parent.mkdir(parents=True, exist_ok=True)
            Path(name).write_text(text)
            git("add", name)
        git("commit", "--quiet", "--allow-empty", "-m", message)
        return git("rev-parse", "HEAD")

    def branch(self, files: dict[str, str] | None = None) -> str:
        """Start the slice's branch from main with one commit: the accepted head."""
        git("switch", "--quiet", "-c", "task", "main")
        return self.commit(files or {"src/x.py": "x = 2\n"}, "the slice")

    def advance_main(self, files: dict[str, str]) -> str:
        """A commit on main, pushed, then back on the slice's branch."""
        git("switch", "--quiet", "main")
        sha = self.commit(files, "main moves on")
        git("push", "--quiet", "origin", "main")
        git("switch", "--quiet", "task")
        return sha

    def merge_main(self) -> str:
        git("fetch", "--quiet", "origin")
        git("merge", "--quiet", "--no-edit", "origin/main")
        return git("rev-parse", "HEAD")

    def publish(self, sha: str) -> str:
        git(
            "push",
            "--quiet",
            "--force",
            "origin",
            f"{sha}:refs/pull/7/head",
            f"{sha}:refs/heads/task",
        )
        return sha

    def remote_branch(self) -> str:
        return git("ls-remote", "origin", "refs/heads/task")


def _forget_hook_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Drop what a git hook exports: pre-push runs this suite with GIT_DIR and the like set.

    From a linked worktree they name the real repository, so left in place they would send
    every git call here, ``init --bare`` included, to it.
    """
    for k in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(k)


def _isolate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Git settings of our own, in an empty folder of the test's."""
    _forget_hook_settings(monkeypatch)
    empty = tmp_path / "gitconfig"
    empty.write_text("")
    for k, v in {
        "GIT_CONFIG_GLOBAL": str(empty),  # no user hooks or settings
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }.items():
        monkeypatch.setenv(k, v)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    _isolate(tmp_path, monkeypatch)
    r = Repo(tmp_path)
    monkeypatch.setattr(
        mwg, "REMOTE", str(r.origin), raising=False
    )  # the script never uses origin by name
    return r


def test_a_hooks_git_settings_never_reach_the_repository_they_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _forget_hook_settings(monkeypatch)  # or this first init reaches the repository they name
    real = tmp_path / "real"
    subprocess.run(["git", "init", "--quiet", str(real)], check=True)
    monkeypatch.setenv("GIT_DIR", str(real / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(real))
    test = tmp_path / "test"
    test.mkdir()
    _isolate(test, monkeypatch)
    Repo(test)
    cfg = (real / ".git" / "config").read_text()
    assert "bare = false" in cfg
    assert "origin" not in cfg
    assert not (real / ".git" / "refs" / "heads" / "main").exists()


def view(
    head: str,
    merge_state: str = "CLEAN",
    state: str = "OPEN",
    checks: list | None = None,
    **more: Any,
) -> dict:
    return {
        "state": state,
        "mergeable": "CONFLICTING" if merge_state == "DIRTY" else "MERGEABLE",
        "mergeStateStatus": merge_state,
        "baseRefName": "main",
        "headRefName": "task",
        "headRefOid": head,
        "isCrossRepository": False,
        "statusCheckRollup": GREEN if checks is None else checks,
        "author": {"login": OWNER, "is_bot": False},
        "headRepository": {"name": NAME},
        "headRepositoryOwner": {"login": OWNER},
        **more,
    }


def ci_run(head: str, run_id: int = 1, **more: Any) -> dict:
    """A run of CI_WORKFLOW, as the Actions API lists it, that allows a merge of head."""
    return {
        "id": run_id,
        "path": CI_WORKFLOW,
        "event": "pull_request",
        "head_sha": head,
        "head_branch": "task",
        "head_repository": {"id": REPO_ID},
        "status": "completed",
        "conclusion": "success",
        **more,
    }


def step(name: str = HEAD_STEP, conclusion: str = "success") -> dict:
    return {"name": name, "status": "completed", "conclusion": conclusion}


def job(name: str, conclusion: str = "success", steps: list[dict] | None = None) -> dict:
    steps = [step("Set up job"), step()] if steps is None else steps
    return {"name": name, "status": "completed", "conclusion": conclusion, "steps": steps}


def protection(
    strict: object = True, contexts: object = ("quality", "test"), admins: object = True
) -> dict:
    return {
        "required_status_checks": {"strict": strict, "contexts": list(contexts)},  # type: ignore[call-overload]
        "enforce_admins": {"enabled": admins},
    }


def failing(name: str) -> subprocess.CalledProcessError:
    return subprocess.CalledProcessError(128, [name], "", "warning: x\nfatal: network down")


class Clock:
    """Time that passes only when the script sleeps, or a fake call says it took time."""

    def __init__(self) -> None:
        self.t = 0.0

    def sleep(self, seconds: float) -> None:
        self.t += seconds


class GH:
    """gh: answers pr view from a script of views (the last repeats) and records every call."""

    def __init__(self, views: list[dict]) -> None:
        self.views = views
        self.clock = Clock()
        self.calls: list[list[str]] = []
        self.limits: list[float | None] = []  # each call's time limit
        self.merge_says = ""  # what gh pr merge prints
        self.slow = 0.0  # seconds each failing call takes
        self.fails: dict[str, int] = {}  # "view" or "merge": failures before it works
        self.after_merge: Callable[[], object] = lambda: None  # what happens once merged
        self.runs: list[dict] | None = None  # CI runs listed; None: one green run of the head
        self.jobs: dict[int, list[dict]] = {}  # each run's jobs; unlisted: quality and test, green
        self.protection = protection()  # main's branch protection
        self.listings: list[object] = []  # jobs answers given before the usual one
        self.on_update: Callable[[], object] = lambda: None  # GitHub updating the branch
        self.head = ""  # the head of the last view given

    def __call__(self, args: list[str], timeout: float | None = None) -> str:
        call = args[1:]
        self.calls.append(call)
        self.limits.append(timeout)
        kind = "api" if call[0] == "api" else call[1]
        if self.fails.get(kind, 0) > 0:
            self.fails[kind] -= 1
            self.clock.t += self.slow
            raise failing("gh")
        if kind == "view":
            v = self.views.pop(0) if len(self.views) > 1 else self.views[0]
            self.head = v["headRefOid"]
            return json.dumps(v)
        if kind == "api":
            if call[3].endswith("/branches/main/protection"):
                return json.dumps(self.protection)
            if call[3].endswith("/protection/required_status_checks"):  # read by older code
                return json.dumps(self.protection.get("required_status_checks", {}))
            if call[3].endswith("/update-branch"):
                self.on_update()
                return "{}"
            if call[3].endswith("/runs"):
                runs = [ci_run(self.head)] if self.runs is None else self.runs
                return json.dumps({"workflow_runs": runs})
            if self.listings:
                return json.dumps(self.listings.pop(0))
            jobs = self.jobs.get(int(call[3].split("/")[-2]), [job("quality"), job("test")])
            return json.dumps({"total_count": len(jobs), "jobs": jobs})
        if kind == "merge":
            self.after_merge()
            return self.merge_says
        return ""

    def merges(self) -> list[list[str]]:
        return [c for c in self.calls if c[:2] == ["pr", "merge"]]


def flaky(fails: dict[str, int]) -> Callable[[list[str]], str]:
    """Real git, but the named git subcommands fail with a network error that many times."""

    def sh(args: list[str], timeout: float | None = None) -> str:
        if fails.get(args[1], 0) > 0:
            fails[args[1]] -= 1
            raise failing("git")
        return mwg.run(args, timeout)

    return sh


def go(gh: GH, head: str, *extra: str, sh: Callable[[list[str]], str] = mwg.run) -> int:
    kind = (
        list(extra)
        if any(x in ("--review", "--exempt") for x in extra)
        else ["--review", REVIEW, *extra]
    )
    return mwg.main(
        ["7", "--head", head, *kind],
        gh=gh,
        sh=sh,
        sleep=gh.clock.sleep,
        now=lambda: gh.clock.t,
        merge=gh,
    )


def merge_call(sha: str) -> list[str]:
    return ["pr", "merge", "7", "--repo", GH_REPO_ARG, "--merge", "--match-head-commit", sha]


# ---- the whole run


def test_waits_for_checks_merges_the_head_it_saw_then_deletes_the_branch(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    head = repo.publish(repo.branch())
    running = [dict(GREEN[0]), {"name": "test", "status": "IN_PROGRESS", "conclusion": None}]
    gh = GH([view(head, "BLOCKED", checks=running), view(head), view(head, state="MERGED")])
    assert go(gh, head) == 0
    assert gh.merges() == [merge_call(head)]
    assert repo.remote_branch() == ""
    out = capsys.readouterr().out
    assert "wait: checks running: test" in out
    assert f"#7 {head[:7]} merge: checks passed" in out
    assert "git worktree remove" in out  # printed for the owner, never run


def test_the_local_side_is_never_touched(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    assert go(GH([view(head), view(head, state="MERGED")]), head) == 0
    assert git("rev-parse", "task") == head
    assert git("branch", "--show-current") == "task"


# ---- commits after the accepted head


def test_the_review_record_and_a_clean_merge_of_main_may_follow(repo: Repo) -> None:
    accepted = repo.branch()
    repo.commit({REVIEW: "accepted\n"}, "record the review")
    repo.advance_main({"b.txt": "main\n"})
    head = repo.publish(repo.merge_main())
    gh = GH([view(head), view(head, state="MERGED")])
    assert go(gh, accepted) == 0
    assert gh.merges() == [merge_call(head)]


@pytest.mark.parametrize(
    ("files", "said"),
    [
        (
            {"src/x.py": "x = 3\n"},
            "changes src/x.py, and after it only plans/task_review.md may change",
        ),
        ({REVIEW: "r\n", "a.txt": "two\n"}, "changes a.txt, plans/task_review.md"),
        ({"plans/other_review.md": "r\n"}, "changes plans/other_review.md"),
        ({}, "changes nothing"),
    ],
)
def test_any_other_commit_after_the_accepted_head_stops(
    repo: Repo, files: dict[str, str], said: str, capsys: pytest.CaptureFixture[str]
) -> None:
    accepted = repo.branch()
    head = repo.publish(repo.commit(files, "more"))
    gh = GH([view(head)])
    assert go(gh, accepted) == 1
    assert gh.merges() == []
    assert said in capsys.readouterr().out


def test_an_exempt_slice_allows_no_commit_but_merges_of_main(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    pushed = repo.branch({"docs/a.md": "a\n"})
    head = repo.publish(repo.commit({REVIEW: "r\n"}, "a review record"))
    assert go(GH([view(head)]), pushed, "--exempt") == 1
    assert "after it only merges of origin/main may change" in capsys.readouterr().out


def test_a_merge_resolved_by_hand_stops(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    accepted = repo.branch()
    repo.advance_main({"src/x.py": "x = 9\n"})
    git("fetch", "--quiet", "origin")
    subprocess.run(["git", "merge", "--quiet", "origin/main"], capture_output=True, check=False)
    Path("src/x.py").write_text("x = 2\n")
    git("commit", "--quiet", "-am", "resolved")
    head = repo.publish(git("rev-parse", "HEAD"))
    gh = GH([view(head)])
    assert go(gh, accepted) == 1
    assert gh.merges() == []
    assert "its parents conflict, so it was resolved by hand" in capsys.readouterr().out


def test_a_merge_that_adds_a_change_of_its_own_stops(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    accepted = repo.branch()
    repo.advance_main({"b.txt": "main\n"})
    repo.merge_main()
    Path("a.txt").write_text("slipped in\n")
    git("commit", "--quiet", "--amend", "--no-edit", "-a")
    head = repo.publish(git("rev-parse", "HEAD"))
    assert go(GH([view(head)]), accepted) == 1
    assert "its tree is not the clean merge of its parents" in capsys.readouterr().out


def test_a_merge_of_a_branch_not_on_main_stops(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    accepted = repo.branch()
    git("switch", "--quiet", "-c", "side", "main")
    repo.commit({"c.txt": "side\n"}, "side work")
    git("switch", "--quiet", "task")
    git("merge", "--quiet", "--no-edit", "side")
    head = repo.publish(git("rev-parse", "HEAD"))
    assert go(GH([view(head)]), accepted) == 1
    assert "is not on origin/main" in capsys.readouterr().out


def test_a_head_without_the_accepted_commit_stops(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    accepted = repo.branch()
    git("switch", "--quiet", "-c", "other", "main")
    head = repo.publish(repo.commit({"src/x.py": "x = 5\n"}, "something else"))
    gh = GH([view(head)])
    assert go(gh, accepted) == 1
    assert gh.merges() == []
    assert f"{accepted[:7]} is not in its history" in capsys.readouterr().out


def test_an_accepted_commit_reached_only_through_a_merge_stops(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    accepted = repo.branch()
    repo.advance_main({"b.txt": "main\n"})
    git("switch", "--quiet", "main")
    git("merge", "--quiet", "--no-ff", "--no-edit", "task")  # the slice as main's second parent
    git("push", "--quiet", "origin", "main")
    head = repo.publish(git("rev-parse", "HEAD"))
    assert go(GH([view(head)]), accepted) == 1
    assert "is not on its first-parent line" in capsys.readouterr().out


def test_a_push_while_waiting_stops_before_any_merge(repo: Repo) -> None:
    accepted = repo.publish(repo.branch())
    later = repo.publish(repo.commit({"src/x.py": "x = 4\n"}, "pushed later"))
    gh = GH([view(accepted, "BLOCKED", checks=[]), view(later)])
    assert go(gh, accepted) == 1
    assert gh.merges() == []


# ---- exempt slices


@pytest.mark.parametrize(
    ("files", "merged"),
    [
        ({"docs/guide.md": "g\n", "docs/images/a.png": "png"}, True),
        ({"README.md": "r\n", "plans/x.md": "p\n"}, True),
        ({"uv.lock": "lock\n"}, True),
        ({"uv.lock": "lock\n", "pyproject.toml": "p\n"}, False),
        ({"AGENTS.md": "a\n"}, False),
        ({"CLAUDE.md": "c\n"}, False),
        ({"docs/a.md": "a\n", "src/x.py": "x = 3\n"}, False),
    ],
)
def test_an_exempt_slice_is_checked_by_path(
    repo: Repo, files: dict[str, str], merged: bool
) -> None:
    head = repo.publish(repo.branch(files))
    gh = GH([view(head), view(head, state="MERGED")])
    assert go(gh, head, "--exempt") == (0 if merged else 1)
    assert gh.merges() == ([merge_call(head)] if merged else [])


def test_an_exempt_slice_counts_only_its_own_paths_after_a_merge_of_main(repo: Repo) -> None:
    pushed = repo.branch({"docs/a.md": "a\n"})
    repo.advance_main({"src/x.py": "x = 7\n"})  # main's own code change is not the slice's
    head = repo.publish(repo.merge_main())
    gh = GH([view(head), view(head, state="MERGED")])
    assert go(gh, pushed, "--exempt") == 0


def test_exempt_paths() -> None:
    assert mwg.exempt_problem([]) == "it changes no file"
    assert mwg.exempt_problem(["docs/a.md", "x.md"]) == ""
    assert mwg.exempt_problem(["Makefile"]) == "not exempt by path: Makefile"


# ---- checks and GitHub's state


def run_(status: str, conclusion: str | None, name: str = "test") -> dict:
    return {"__typename": "CheckRun", "name": name, "status": status, "conclusion": conclusion}


@pytest.mark.parametrize(
    ("checks", "action", "said"),
    [
        (GREEN, "merge", "checks passed"),
        ([GREEN[0], run_("COMPLETED", "FAILURE")], "stop", "checks not green: test (failure)"),
        ([GREEN[0], run_("COMPLETED", "SKIPPED")], "stop", "test (skipped)"),
        ([GREEN[0], run_("COMPLETED", "NEUTRAL")], "stop", "test (neutral)"),
        ([GREEN[0], run_("COMPLETED", "CANCELLED")], "stop", "test (cancelled)"),
        ([GREEN[0], run_("QUEUED", None)], "wait", "checks running: test"),
        ([GREEN[0]], "wait", "waiting for checks: test"),
        ([], "wait", "waiting for checks: quality, test"),
        ([*GREEN, run_("COMPLETED", "FAILURE", "extra")], "stop", "extra (failure)"),
        ([*GREEN, {"context": "ci/legacy", "state": "ERROR"}], "stop", "ci/legacy (error)"),
        (
            [*GREEN, {"context": "ci/legacy", "state": "PENDING"}],
            "wait",
            "checks running: ci/legacy",
        ),
        ([*GREEN, {"context": "ci/legacy", "state": "SUCCESS"}], "merge", "checks passed"),
    ],
)
def test_every_check_must_succeed(checks: list, action: str, said: str) -> None:
    got, why = mwg.decide(view("a" * 40, checks=checks))
    assert got == action and said in why


@pytest.mark.parametrize(
    ("v", "action"),
    [
        (view("a" * 40, state="MERGED"), "done"),
        (view("a" * 40, state="CLOSED"), "stop"),
        (view("a" * 40, "DIRTY"), "stop"),
        (view("a" * 40, "UNKNOWN"), "wait"),
        (view("a" * 40, "BLOCKED"), "wait"),
        (view("a" * 40, "HAS_HOOKS"), "merge"),
        (view("a" * 40, "CLEAN", mergeable="CONFLICTING"), "stop"),
    ],
)
def test_decide(v: dict, action: str) -> None:
    assert mwg.decide(v)[0] == action


def test_a_failed_check_stops_without_merging(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    gh = GH(
        [
            view(head, "BLOCKED", checks=[]),
            view(head, "UNSTABLE", checks=[GREEN[0], run_("COMPLETED", "FAILURE")]),
        ]
    )
    assert go(gh, head) == 1
    assert gh.merges() == []


def test_a_retargeted_pull_request_stops(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head, "BLOCKED", checks=[]), view(head, baseRefName="release")])
    assert go(gh, head) == 1
    assert gh.merges() == []


# ---- network errors and refusals


@pytest.mark.parametrize("call", ["fetch", "merge-base", "rev-list", "merge-tree"])
def test_a_failed_git_call_is_tried_again(
    repo: Repo, call: str, capsys: pytest.CaptureFixture[str]
) -> None:
    accepted = repo.branch()
    repo.commit({REVIEW: "r\n"}, "record")
    repo.advance_main({"b.txt": "main\n"})
    head = repo.publish(repo.merge_main())
    gh = GH([view(head)] * 3 + [view(head, state="MERGED")])
    assert go(gh, accepted, sh=flaky({call: 2})) == 0
    assert gh.merges() == [merge_call(head)]
    out = capsys.readouterr().out
    assert "wait: could not check the head: could not" in out
    assert "fatal: network down (1 of 5 tries)" in out


def test_a_head_that_can_never_be_checked_stops(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    head = repo.publish(repo.branch())
    fails = {"fetch": 99}
    gh = GH([view(head, "BLOCKED", checks=[])])  # checks still running: the stop still comes
    assert go(gh, head, sh=flaky(fails)) == 1
    assert 99 - fails["fetch"] == mwg.LOOKS
    out = capsys.readouterr().out
    assert "stop: head may not be merged under" in out
    assert "fatal: network down (5 of 5 tries)" in out


def test_a_failed_read_of_the_pull_request_is_tried_again(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head), view(head, state="MERGED")])
    gh.fails["view"] = 2
    assert go(gh, head) == 0


def test_a_pull_request_that_can_never_be_read_stops(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head)])
    gh.fails["view"] = 99
    assert go(gh, head) == 1
    assert (
        "could not read the pull request: fatal: network down (5 of 5 tries)"
        in capsys.readouterr().out
    )


def test_a_refused_merge_is_reported_and_tried_again(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head), view(head), view(head, state="MERGED")])
    gh.fails["merge"] = 1
    assert go(gh, head) == 0
    assert gh.merges() == [merge_call(head)] * 2
    assert "#7 merge refused (1 of 5): fatal: network down" in capsys.readouterr().out


def test_a_merge_refused_again_and_again_stops(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head)])
    gh.fails["merge"] = 99
    assert go(gh, head) == 1
    assert len(gh.merges()) == mwg.LOOKS


# ---- time


def test_times_out_while_checks_never_finish(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    head = repo.publish(repo.branch())
    assert go(GH([view(head, "BLOCKED", checks=[])]), head, "--timeout-min", "1") == 3
    assert "timed out after 1 minutes" in capsys.readouterr().out


def test_no_merge_after_the_deadline(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    waiting = view(head, "BLOCKED", checks=[])
    gh = GH([waiting, waiting, waiting, view(head)])
    assert go(gh, head, "--timeout-min", "1") == 3
    assert gh.merges() == []


def test_a_sent_merge_is_waited_for_not_timed_out_or_resent(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head)] * 3 + [view(head, state="MERGED")])
    # The merge is sent with time to spare; GitHub reports it after the deadline.
    gh.after_merge = lambda: gh.clock.sleep(120)
    assert go(gh, head, "--timeout-min", "1") == 0
    assert gh.merges() == [merge_call(head)]


# ---- after the merge


def test_a_remote_branch_that_moved_is_left_alone(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    head = repo.publish(repo.branch())
    newer = repo.commit({"a.txt": "newer\n"}, "pushed after the merge")
    gh = GH([view(head), view(head, state="MERGED")])
    gh.after_merge = lambda: git("push", "--quiet", "origin", f"{newer}:refs/heads/task")
    assert go(gh, head) == 0
    assert repo.remote_branch().startswith(newer)
    assert "has moved past the merged head" in capsys.readouterr().out


def test_a_branch_deleted_by_someone_else_is_fine(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head), view(head, state="MERGED")])
    gh.after_merge = lambda: git("push", "--quiet", "origin", ":refs/heads/task")
    assert go(gh, head) == 0
    assert "already gone" in capsys.readouterr().out


# ---- #185: only the owner's pull requests from this repository


@pytest.mark.parametrize(
    "more",
    [
        {"isCrossRepository": True},
        {"isCrossRepository": None},
        {"headRepositoryOwner": {"login": "stranger"}},
        {"headRepository": {"name": "other"}},
        {"author": {"login": "stranger", "is_bot": False}},
        {"author": None},
    ],
)
@pytest.mark.parametrize("kind", [["--review", REVIEW], ["--exempt"]])
def test_an_outside_pull_request_is_refused_before_any_other_check(
    repo: Repo, more: dict, kind: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    head = repo.publish(repo.branch({"docs/x.md": "planted\n"}))
    gh = GH([view(head, **more)])
    assert go(gh, head, *kind, sh=lambda *_: pytest.fail("git ran")) == 1
    assert gh.calls == [["pr", "view", "7", "--repo", GH_REPO_ARG, "--json", mwg.FIELDS]]
    assert "stop: not covered" in capsys.readouterr().out


def test_an_outside_pull_request_merged_by_someone_keeps_its_branch(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    assert go(GH([view(head, state="MERGED", isCrossRepository=True)]), head) == 1
    assert repo.remote_branch() != ""


def test_a_dependabot_pull_request_from_this_repository_is_covered(repo: Repo) -> None:
    head = repo.publish(repo.branch({"uv.lock": "new\n"}))
    bot: dict[str, Any] = {"author": {"login": "app/dependabot", "is_bot": True}}
    gh = GH([view(head, **bot), view(head, state="MERGED", **bot)])
    assert go(gh, head, "--exempt") == 0
    assert gh.merges() == [merge_call(head)]


# ---- #186: the required checks are CI's own jobs


@pytest.mark.parametrize(
    "runs",
    [
        [],
        [{"path": ".github/workflows/other.yml"}],
        [{"event": "push"}],
        [{"head_branch": "elsewhere"}],
        [{"head_repository": {"id": 1}}],
        [{"head_sha": "0" * 40}],
        [{"status": "in_progress", "conclusion": None}],
    ],
)
def test_only_a_finished_ci_run_of_this_branch_counts(
    repo: Repo, runs: list[dict], capsys: pytest.CaptureFixture[str]
) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head)])
    gh.runs = [ci_run(head, **r) for r in runs]
    assert go(gh, head, "--timeout-min", "2") == 3  # rollup green, but no CI run allows it
    assert gh.merges() == []
    assert "merge:" not in capsys.readouterr().out


@pytest.mark.parametrize(
    "jobs",
    [
        [job("quality")],
        [job("quality"), job("test"), job("test")],
        [job("quality"), job("test", "skipped")],
        [job("quality", "failure"), job("test")],
    ],
)
def test_each_required_job_must_appear_once_and_succeed(repo: Repo, jobs: list[dict]) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head)])
    gh.jobs = {1: jobs}
    assert go(gh, head) == 1
    assert gh.merges() == []


def test_a_rollup_check_named_like_a_required_job_is_not_enough(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    statuses = [{"context": "quality", "state": "SUCCESS"}, {"context": "test", "state": "SUCCESS"}]
    gh = GH([view(head, checks=statuses)])
    gh.runs = []
    assert go(gh, head, "--timeout-min", "2") == 3
    assert gh.merges() == []


def test_the_latest_ci_run_decides(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head)])
    gh.runs = [ci_run(head, 1), ci_run(head, 2, conclusion="failure")]
    assert go(gh, head) == 1
    gh = GH([view(head), view(head, state="MERGED")])
    gh.runs = [ci_run(head, 2), ci_run(head, 1, conclusion="failure")]
    assert go(gh, head) == 0


@pytest.mark.parametrize(
    "listing",
    [
        {"total_count": 101, "jobs": [job("quality"), job("test")] + [job("x")] * 98},
        {"jobs": [job("quality"), job("test")]},
    ],
)
def test_an_incomplete_jobs_list_stops(repo: Repo, listing: dict) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head)])
    gh.listings = [listing]
    assert go(gh, head) == 1
    assert gh.merges() == []


@pytest.mark.parametrize(
    "listing",
    [
        {"total_count": 1, "jobs": [None]},
        {"total_count": 1, "jobs": [{}]},
        {"jobs": None},
        [],
        {"total_count": 2, "jobs": [job("quality"), {**job("test"), "steps": None}]},
        {"total_count": 2, "jobs": [job("quality"), job("test", steps=[None])]},  # type: ignore[list-item]
    ],
)
def test_an_unreadable_jobs_list_is_read_again(repo: Repo, listing: object) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head), view(head), view(head), view(head, state="MERGED")])
    gh.listings = [listing, listing]
    assert go(gh, head) == 0
    assert gh.merges() == [merge_call(head)]


def test_a_failed_read_of_the_ci_runs_is_tried_again(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head), view(head), view(head), view(head, state="MERGED")])
    gh.fails = {"api": 2}
    assert go(gh, head) == 0
    assert gh.merges() == [merge_call(head)]


# ---- #187: the merge is the tree CI tested


def update_call(sha: str) -> list[str]:
    return [
        "api", "--method", "PUT", f"repos/{REPO}/pulls/7/update-branch",
        "-f", f"expected_head_sha={sha}", "--hostname", "github.com",
    ]  # fmt: skip


def updates(gh: GH) -> list[list[str]]:
    return [c for c in gh.calls if c[0] == "api" and c[3].endswith("/update-branch")]


def github_updates(repo: Repo, gh: GH) -> list[str]:
    """Make gh's update-branch do what GitHub does: merge main into the branch, a new head."""
    new: list[str] = []

    def update() -> None:
        new.append(repo.publish(repo.merge_main()))
        gh.views = [view(new[-1]), view(new[-1], state="MERGED")]

    gh.on_update = update
    return new


RUNNING = [GREEN[0], {**GREEN[1], "status": "IN_PROGRESS", "conclusion": None}]


def refusal(stderr: str) -> Callable[[], None]:
    def refuse() -> None:
        raise subprocess.CalledProcessError(1, ["gh"], "", stderr)

    return refuse


def test_a_branch_behind_main_is_brought_up_to_date(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    head = repo.publish(repo.branch())
    repo.advance_main({"b.txt": "b\n"})
    gh = GH([view(head, "BEHIND")])
    new = github_updates(repo, gh)
    assert go(gh, head) == 0
    assert updates(gh) == [update_call(head)]
    assert gh.merges() == [merge_call(new[0])]  # the new head, never the one behind
    assert "branch behind main: asked GitHub to merge main into it" in capsys.readouterr().out


def test_an_exempt_slice_behind_main_is_brought_up_to_date(repo: Repo) -> None:
    head = repo.publish(repo.branch({"docs/x.md": "x\n"}))
    repo.advance_main({"b.txt": "b\n"})
    gh = GH([view(head, "BEHIND")])
    new = github_updates(repo, gh)
    assert go(gh, head, "--exempt") == 0
    assert gh.merges() == [merge_call(new[0])]


def test_the_update_is_asked_for_once_per_head(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    repo.advance_main({"b.txt": "b\n"})
    gh = GH([view(head, "BEHIND")])  # GitHub never brings the new head
    assert go(gh, head, "--timeout-min", "2") == 3
    assert updates(gh) == [update_call(head)]
    assert gh.merges() == []


def test_a_refused_update_stops(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    head = repo.publish(repo.branch())
    repo.advance_main({"b.txt": "b\n"})
    gh = GH([view(head, "BEHIND")])

    def refuse() -> None:
        raise failing("gh")

    gh.on_update = refusal("gh: Validation Failed (HTTP 422)")
    assert go(gh, head) == 1
    assert updates(gh) == [update_call(head)]
    assert gh.merges() == []
    assert "refused: GitHub did not confirm the update" in capsys.readouterr().out


@pytest.mark.parametrize(
    "stderr", ["error: no time left before the deadline", "gh: Server Error (HTTP 502)", ""]
)
def test_an_update_with_no_clear_answer_is_not_sent_again(repo: Repo, stderr: str) -> None:
    # GitHub may still be doing it (UB-04): watch for the new head, never ask twice.
    head = repo.publish(repo.branch())
    repo.advance_main({"b.txt": "b\n"})
    gh = GH([view(head, "BEHIND")])
    gh.on_update = refusal(stderr)
    assert go(gh, head, "--timeout-min", "2") == 3
    assert updates(gh) == [update_call(head)]
    assert gh.merges() == []


def test_no_update_while_a_check_is_still_running(repo: Repo) -> None:
    # UB-02: another blocker first; the update once nothing else keeps it back.
    head = repo.publish(repo.branch())
    repo.advance_main({"b.txt": "b\n"})
    gh = GH(
        [view(head, "BEHIND", checks=RUNNING), view(head, "BEHIND", checks=RUNNING)]
        + [view(head, "BEHIND")]
    )
    seen: list[int] = []
    new = github_updates(repo, gh)
    real = gh.on_update

    def update() -> None:
        seen.append(len(gh.calls))
        real()

    gh.on_update = update
    assert go(gh, head) == 0
    views_before = [c for c in gh.calls[: seen[0]] if c[:2] == ["pr", "view"]]
    assert len(views_before) >= 3  # not sent while test was running
    assert gh.merges() == [merge_call(new[0])]


def test_a_head_checked_before_main_moved_is_still_brought_up_to_date(repo: Repo) -> None:
    # UB-01: checked (and cached) while CI ran; main moves; GitHub then says behind.
    head = repo.publish(repo.branch())

    class MainMoves(GH):
        def __call__(self, args: list[str], timeout: float | None = None) -> str:
            if (
                args[1:3] == ["pr", "view"]
                and sum(c[:2] == ["pr", "view"] for c in self.calls) == 1
            ):
                git("push", "--quiet", "origin", f"{repo.advance_main({'b.txt': 'b'})}:main")
            return super().__call__(args, timeout)

    gh = MainMoves([view(head, "BLOCKED", checks=RUNNING), view(head, "BEHIND")])
    new = github_updates(repo, gh)
    assert go(gh, head) == 0
    assert updates(gh) == [update_call(head)]
    assert gh.merges() == [merge_call(new[0])]


@pytest.mark.parametrize("answer", ["fail", "", "[]", "{}", '"x"'])
def test_a_failed_read_before_the_update_is_tried_again(repo: Repo, answer: str) -> None:
    # UB-05: the read right before the write is a look like any other.
    head = repo.publish(repo.branch())
    repo.advance_main({"b.txt": "b\n"})

    class Rechecks(GH):
        bad = 2

        def __call__(self, args: list[str], timeout: float | None = None) -> str:
            if args[-1] == "state,baseRefName,headRefOid" and self.bad > 0:
                self.bad -= 1
                self.calls.append(args[1:])
                if answer == "fail":
                    raise failing("gh")
                return answer
            return super().__call__(args, timeout)

    gh = Rechecks([view(head, "BEHIND")])
    new = github_updates(repo, gh)
    assert go(gh, head) == 0
    assert updates(gh) == [update_call(head)]
    assert gh.merges() == [merge_call(new[0])]


def test_a_read_before_the_update_failing_every_time_stops(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    repo.advance_main({"b.txt": "b\n"})

    class Rechecks(GH):
        def __call__(self, args: list[str], timeout: float | None = None) -> str:
            if args[-1] == "state,baseRefName,headRefOid":
                raise failing("gh")
            return super().__call__(args, timeout)

    gh = Rechecks([view(head, "BEHIND")])
    assert go(gh, head) == 1
    assert updates(gh) == []


def test_no_update_when_the_pull_request_was_retargeted(repo: Repo) -> None:
    # UB-03: the call pins the head, not the base, so the base is read again first.
    head = repo.publish(repo.branch())
    repo.advance_main({"b.txt": "b\n"})
    gh = GH([view(head, "BEHIND"), view(head, "BEHIND", baseRefName="release")])
    assert go(gh, head) == 1
    assert updates(gh) == []


def test_a_head_behind_main_with_another_problem_is_not_updated(repo: Repo) -> None:
    repo.branch()
    head = repo.publish(repo.commit({"src/y.py": "y = 1\n"}, "after the review"))
    repo.advance_main({"b.txt": "b\n"})
    accepted = git("rev-parse", "HEAD~1")
    gh = GH([view(head, "BEHIND")])
    assert go(gh, accepted) == 1
    assert updates(gh) == []


def test_a_conflict_with_main_stops_without_an_update(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    repo.advance_main({"src/x.py": "x = 3\n"})
    gh = GH([view(head, "DIRTY", mergeable="CONFLICTING")])
    assert go(gh, head) == 1
    assert updates(gh) == []


def test_main_moving_while_waiting_brings_the_branch_up_to_date(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    gh = GH([view(head, "BLOCKED"), view(head), view(head, "BEHIND")])
    new = github_updates(repo, gh)
    real = mwg.run

    def sh(args: list[str], timeout: float | None = None) -> str:
        if args[1] == "fetch" and gh.views[0]["mergeStateStatus"] == "CLEAN" and not new:
            git("push", "--quiet", "origin", f"{repo.advance_main({'b.txt': 'b'})}:main")
        return real(args, timeout)

    assert go(gh, head, sh=sh) == 0
    assert updates(gh) == [update_call(head)]
    assert gh.merges() == [merge_call(new[0])]


@pytest.mark.parametrize(
    "protection",
    [
        protection(strict=False),
        protection(strict=None),
        protection(contexts=["quality"]),
        protection(admins=False),
        {"required_status_checks": {"strict": True, "contexts": ["quality", "test"]}},
        {"enforce_admins": {"enabled": True}},
    ],
)
def test_no_merge_unless_github_refuses_a_branch_behind_main(repo: Repo, protection: dict) -> None:
    # Main can move between the script's look and the merge; only GitHub can close that gap.
    head = repo.publish(repo.branch())
    gh = GH([view(head)])
    gh.protection = protection
    assert go(gh, head) == 1
    assert gh.merges() == []


@pytest.mark.parametrize(
    "steps",
    [
        [step("Set up job")],
        [step(), step()],
        [step(conclusion="skipped")],
        [step(conclusion="failure")],
        [step(HEAD_STEP.lower())],
    ],
)
def test_a_run_without_the_head_step_is_not_proof(repo: Repo, steps: list[dict]) -> None:
    # A run whose workflow definition predates checking out the head, or whose check failed.
    head = repo.publish(repo.branch())
    gh = GH([view(head)])
    gh.jobs = {1: [job("quality"), job("test", steps=steps)]}
    assert go(gh, head) == 1
    assert gh.merges() == []


def test_each_required_ci_job_confirms_the_head() -> None:
    ci = (SCRIPT.parents[1] / CI_WORKFLOW).read_text(encoding="utf-8")
    for name in ("quality", "test"):
        body = ci.split(f"\n  {name}:\n", 1)[1].split("\n  # ", 1)[0]
        assert f"- name: {HEAD_STEP}\n" in body
    assert ci.count(f"- name: {HEAD_STEP}\n") == 2
    assert 'run: test "$(git rev-parse HEAD)" = "$HEAD_SHA"' in ci


def test_ci_tests_the_pull_requests_own_head() -> None:
    # Not GitHub's merge of the head with whatever base the pull request had then.
    ci = (SCRIPT.parents[1] / CI_WORKFLOW).read_text(encoding="utf-8")
    checkouts = ci.count("uses: actions/checkout@")
    assert checkouts >= 2
    assert ci.count("ref: ${{ github.event.pull_request.head.sha || github.sha }}") == checkouts


# ---- #188: this repository only


def test_gh_is_told_the_repository_and_never_inherits_one(
    repo: Repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GH_REPO", "stranger/elsewhere")
    monkeypatch.setenv("GH_HOST", "example.com")
    seen = []
    real = subprocess.run

    def spy(args: list[str], **kw: Any) -> subprocess.CompletedProcess[bytes]:
        seen.append(kw.get("env") or {})
        return real(["true"], **kw)

    monkeypatch.setattr(mwg.subprocess, "run", spy)
    mwg.run(["gh", "pr", "view", "7"])
    monkeypatch.setattr(mwg.subprocess, "run", real)
    assert seen and not {"GH_REPO", "GH_HOST"} & set(seen[0])
    head = repo.publish(repo.branch())
    gh = GH([view(head), view(head, state="MERGED")])
    assert go(gh, head) == 0
    assert all(c[c.index("--repo") + 1] == GH_REPO_ARG for c in gh.calls if c[0] == "pr")
    api = [c for c in gh.calls if c[0] == "api"]
    assert api and all(REPO in c[3] and c[c.index("--hostname") + 1] == "github.com" for c in api)


def test_git_never_uses_origin(repo: Repo) -> None:
    head = repo.publish(repo.branch())
    git("remote", "set-url", "origin", "/nonexistent/elsewhere.git")
    calls: list[list[str]] = []

    def sh(args: list[str], timeout: float | None = None) -> str:
        calls.append(args)
        return mwg.run(args, timeout)

    assert go(GH([view(head), view(head, state="MERGED")]), head, sh=sh) == 0
    assert not any(a == "origin" or "refs/remotes/origin" in a for c in calls for a in c)
    assert any(str(repo.origin) in c for c in calls if c[1] == "fetch")
    assert git("ls-remote", str(repo.origin), "refs/heads/task") == ""


def test_agent_instructions_in_any_folder_are_not_exempt() -> None:
    assert mwg.exempt_problem(["docs/AGENTS.md"]) != ""
    assert mwg.exempt_problem(["sub/CLAUDE.md"]) != ""
    assert mwg.exempt_problem(["sub/README.md"]) == ""


def test_the_printed_local_cleanup_quotes_the_branch(capsys: pytest.CaptureFixture[str]) -> None:
    name = "x;touch-y$(id)`z`'q'&w"  # git allows it (git check-ref-format --branch)
    head = "a" * 40
    assert mwg.remove_branch(view(head, headRefName=name), lambda args: "") is True
    command = re.search(r"then (git update-ref .*?), which", capsys.readouterr().out)
    assert command is not None
    assert shlex.split(command.group(1)) == ["git", "update-ref", "-d", f"refs/heads/{name}", head]


# ---- arguments


@pytest.mark.parametrize(
    "args",
    [
        ["--head", "a" * 40],  # neither --review nor --exempt
        ["--head", "a" * 40, "--review", REVIEW, "--exempt"],
        ["--head", "a" * 40, "--review", "plans/task.md"],
        ["--head", "a" * 40, "--review", "../plans/task_review.md"],
        ["--head", "abc1234", "--exempt"],  # a short SHA
        ["--review", REVIEW],  # no --head
    ],
)
def test_bad_arguments_are_refused(args: list[str]) -> None:
    with pytest.raises(SystemExit) as e:
        mwg.main(["7", *args], gh=GH([]), sh=mwg.run)
    assert e.value.code == 2


def test_a_failed_fetch_is_reported_by_its_error_line_not_gits_advice() -> None:
    stderr = (
        "ssh: connect to host github.com port 22: Connection timed out\n"
        "fatal: Could not read from remote repository.\n\n"
        "Please make sure you have the correct access rights\nand the repository exists.\n"
    )
    e = subprocess.CalledProcessError(128, ["git", "fetch"], "", stderr)
    assert mwg._failure(e) == "ssh: connect to host github.com port 22: Connection timed out"
    plain = subprocess.CalledProcessError(1, ["gh"], "", "HTTP 405: not mergeable\n")
    assert mwg._failure(plain) == "HTTP 405: not mergeable"


# ---- round 1 findings


def test_a_pull_request_into_another_branch_is_never_merged(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:  # MS-01
    accepted = repo.branch()
    git("switch", "--quiet", "-c", "release", "main")
    repo.commit({"c.txt": "release only\n"}, "on release")
    git("push", "--quiet", "origin", "release")
    git("switch", "--quiet", "task")
    git("merge", "--quiet", "--no-edit", "release")
    head = repo.publish(git("rev-parse", "HEAD"))
    gh = GH([view(head, baseRefName="release")])
    assert go(gh, accepted) == 1
    assert gh.merges() == []
    assert "the pull request targets release, not main" in capsys.readouterr().out


def test_an_exempt_slice_is_checked_again_after_main_moves(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:  # MS-02
    git("switch", "--quiet", "-c", "task", "main")
    p1 = repo.commit({"docs/a.md": "a\n", "src/x.py": "x = 2\n"}, "a doc and a code change")
    p2 = repo.publish(repo.commit({"src/x.py": "x = 1\n"}, "the code change undone"))
    waiting = view(p2, "BLOCKED", checks=[])

    class MainMoves(GH):
        def __call__(self, args: list[str], timeout: float | None = None) -> str:
            if len(self.calls) == 1:  # after the first look: main takes P1
                git("push", "--quiet", "origin", f"{p1}:refs/heads/main")
            return super().__call__(args, timeout)

    gh = MainMoves([waiting, view(p2)])
    assert go(gh, p2, "--exempt") == 1
    assert gh.merges() == []
    assert "not exempt by path: src/x.py" in capsys.readouterr().out


def test_a_pull_request_merged_at_another_head_keeps_its_branch(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:  # MS-03
    accepted = repo.publish(repo.branch())
    other = repo.publish(repo.commit({"src/x.py": "x = 6\n"}, "not allowed"))
    gh = GH([view(accepted, "BLOCKED", checks=[]), view(other, state="MERGED")])
    assert go(gh, accepted) == 1
    assert gh.merges() == []
    assert repo.remote_branch().startswith(other)
    assert (
        f"merged at {other[:7]}, but not by this run: the branch is left alone"
        in capsys.readouterr().out
    )


def test_a_merged_view_into_another_branch_keeps_its_branch(repo: Repo) -> None:  # MS-03
    head = repo.publish(repo.branch())
    gh = GH([view(head), view(head, state="MERGED", baseRefName="release")])
    assert go(gh, head) == 1
    assert repo.remote_branch() != ""


def test_a_pull_request_already_merged_before_the_run_keeps_its_branch(repo: Repo) -> None:  # MS-03
    head = repo.publish(repo.branch())
    assert go(GH([view(head, state="MERGED")]), head) == 1
    assert repo.remote_branch() != ""


def test_paths_git_would_quote_are_read_as_they_are(repo: Repo) -> None:  # MS-04
    head = repo.publish(repo.branch({"docs/café.md": "c\n"}))
    gh = GH([view(head), view(head, state="MERGED")])
    assert go(gh, head, "--exempt") == 0
    accepted = git("rev-parse", "HEAD")
    record = "plans/café_review.md"
    head = repo.publish(repo.commit({record: "accepted\n"}, "record"))
    gh = GH([view(head), view(head, state="MERGED")])
    assert go(gh, accepted, "--review", record) == 0
    assert gh.merges() == [merge_call(head)]


def test_failed_reads_do_not_outlast_the_timeout(repo: Repo) -> None:  # MS-05
    head = repo.publish(repo.branch())
    gh = GH([view(head, "BLOCKED", checks=[])])
    gh.fails["view"] = 99
    assert go(gh, head, "--timeout-min", "1") == 3
    assert sum(c[:2] == ["pr", "view"] for c in gh.calls) == 2


def test_a_call_that_hangs_is_a_failed_call(monkeypatch: pytest.MonkeyPatch) -> None:  # MS-05
    monkeypatch.setattr(mwg, "CALL_TIMEOUT_S", 0.2)
    with pytest.raises(subprocess.CalledProcessError) as e:
        mwg.run(["sleep", "5"])
    assert mwg._failure(e.value) == "error: no answer after 0.2 s"


# ---- round 2 findings


def test_a_merge_gh_finds_already_made_keeps_the_branch(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:  # MS-03
    head = repo.publish(repo.branch())
    gh = GH([view(head), view(head, state="MERGED")])
    gh.merge_says = "! Pull request OWNER/REPO#7 was already merged\n"
    assert go(gh, head) == 1
    assert gh.merges() == [merge_call(head)]
    assert repo.remote_branch() != ""
    assert "merged by someone else just before this run's merge" in capsys.readouterr().out


def test_paths_that_differ_only_in_line_endings_are_told_apart(repo: Repo) -> None:  # MS-04
    record = "plans/task\n_review.md"
    accepted = repo.branch()
    head = repo.publish(repo.commit({"plans/task\r_review.md": "r\n"}, "another file"))
    gh = GH([view(head)])
    assert go(gh, accepted, "--review", record) == 1
    assert gh.merges() == []


def test_a_record_with_a_line_feed_in_its_name_is_matched_exactly(repo: Repo) -> None:  # MS-04
    record = "plans/task\n_review.md"
    accepted = repo.branch()
    head = repo.publish(repo.commit({record: "r\n"}, "the record"))
    gh = GH([view(head), view(head, state="MERGED")])
    assert go(gh, accepted, "--review", record) == 0


@pytest.mark.parametrize(("name", "merged"), [(b"docs/\xff.md", True), (b"src/\xff.py", False)])
def test_a_name_that_is_not_utf8_is_checked_not_crashed_on(
    repo: Repo, name: bytes, merged: bool, capsys: pytest.CaptureFixture[str]
) -> None:  # MS-04
    head = repo.publish(repo.branch({os.fsdecode(name): "x\n"}))
    gh = GH([view(head), view(head, state="MERGED")])
    assert go(gh, head, "--exempt") == (0 if merged else 1)
    if not merged:
        assert "not exempt by path: 'src/\\udcff.py'" in capsys.readouterr().out


def test_no_call_before_a_merge_may_outlast_the_deadline(repo: Repo) -> None:  # MS-05
    head = repo.publish(repo.branch())
    limits: list[float | None] = []

    def sh(args: list[str], timeout: float | None = None) -> str:
        limits.append(timeout)
        return mwg.run(args, timeout)

    gh = GH([view(head, "BLOCKED", checks=[])])
    assert go(gh, head, "--timeout-min", "0.5", sh=sh) == 3
    assert limits and gh.limits
    assert all(t is not None and 0 < t <= 30 for t in [*limits, *gh.limits])


def test_a_last_failed_read_that_ends_past_the_deadline_is_a_timeout(repo: Repo) -> None:  # MS-05
    head = repo.publish(repo.branch())
    gh = GH([view(head)])
    gh.fails["view"] = 99
    gh.slow = 25  # each failed read takes 25 s, so the fifth starts in time and ends late
    assert go(gh, head, "--timeout-min", "2", "--interval", "1") == 3
    assert sum(c[:2] == ["pr", "view"] for c in gh.calls) == mwg.LOOKS


def test_a_run_keeps_the_bytes_git_prints() -> None:  # MS-04
    out = mwg.run(["printf", "a\\r\\nb\\377"])
    assert out.encode("utf-8", "surrogateescape") == b"a\r\nb\xff"


# ---- round 3 findings


def test_a_record_named_in_utf8_is_matched_under_an_ascii_locale(repo: Repo) -> None:  # MS-04
    record = "plans/caf\u00e9_review.md"
    accepted = repo.branch()
    head = repo.publish(repo.commit({record: "r\n"}, "the record"))
    other = repo.publish(repo.commit({"plans/cafe_review.md": "r\n"}, "another file"))
    child = (
        "import importlib.util, sys\n"
        f"spec = importlib.util.spec_from_file_location('m', {str(SCRIPT)!r})\n"
        "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
        "assert sys.getfilesystemencoding() != 'utf-8', sys.getfilesystemencoding()\n"
        "record, accepted, m.REMOTE = sys.argv[1:4]\n"
        "for head in sys.argv[4:]:\n"
        "    print(m._show(m.head_problem(7, head, accepted, record, m.run) or 'ok'))\n"
    )
    env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
    out = subprocess.run(
        [sys.executable, "-c", child, record.encode(), accepted, str(repo.origin), head, other],
        capture_output=True,
        env=env,
    )
    assert out.returncode == 0, out.stderr.decode()
    ok, refused = out.stdout.decode("ascii").splitlines()
    assert ok == "ok"
    assert "changes plans/cafe_review.md, and after it only" in refused


def test_no_call_starts_once_the_deadline_has_passed(repo: Repo) -> None:  # MS-05
    accepted = repo.branch()
    for n in range(8):
        head = repo.commit({REVIEW: f"{n}\n"}, "the record")
    repo.publish(head)
    gh = GH([view(head, "BLOCKED", checks=[])])
    started: list[tuple[float, float | None]] = []

    def sh(args: list[str], timeout: float | None = None) -> str:
        started.append((gh.clock.t, timeout))
        out = mwg.run(args, timeout)
        gh.clock.t += 1  # each git call takes a second
        return out

    assert go(gh, accepted, "--timeout-min", str(5 / 60), sh=sh) == 3
    assert started
    assert all(t < 5 and limit is not None and limit <= 5 - t for t, limit in started)


def test_a_call_with_no_time_left_is_not_started(monkeypatch: pytest.MonkeyPatch) -> None:  # MS-05
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("started")

    monkeypatch.setattr(mwg.subprocess, "run", refuse)
    for left in (0, -1):
        with pytest.raises(subprocess.CalledProcessError) as e:
            mwg.run(["true"], timeout=left)
        assert mwg._failure(e.value) == "error: no time left before the deadline"


def test_a_short_time_left_is_not_rounded_up(monkeypatch: pytest.MonkeyPatch) -> None:  # MS-05
    with pytest.raises(subprocess.CalledProcessError) as e:
        mwg.run(["sleep", "5"], timeout=0.03)
    assert mwg._failure(e.value) == "error: no answer after 0.03 s"


def test_a_last_refused_merge_that_ends_past_the_deadline_is_a_timeout(repo: Repo) -> None:  # MS-05
    head = repo.publish(repo.branch())
    gh = GH([view(head)])
    gh.fails["merge"] = 99
    gh.slow = 22  # each refusal takes 22 s, so the fifth starts at 108 s and ends at 130 s
    assert go(gh, head, "--timeout-min", "2", "--interval", "1") == 3
    assert len(gh.merges()) == mwg.LOOKS


def test_a_merged_title_saying_already_merged_is_this_runs_merge(repo: Repo) -> None:  # MS-06
    head = repo.publish(repo.branch())
    gh = GH([view(head), view(head, state="MERGED")])
    gh.merge_says = "\u2713 Merged pull request OWNER/REPO#7 (Say when it was already merged)\n"
    assert go(gh, head) == 0
    assert repo.remote_branch() == ""


@pytest.mark.parametrize(
    ("said", "already"),
    [
        ("! Pull request OWNER/REPO#7 was already merged\n", True),
        ("\x1b[0;33m!\x1b[0m Pull request OWNER/REPO#7 was already merged\n", True),  # a tty
        ("! Pull request OWNER/REPO#17 was already merged\n", False),
        ("\u2713 Merged pull request OWNER/REPO#7 (Pull request X/Y#7 was already merged)", False),
        ("", False),
    ],
)
def test_gh_already_merged_warning(said: str, already: bool) -> None:  # MS-06
    assert mwg._already_merged(said, 7) is already
