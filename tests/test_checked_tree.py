"""The pre-push skip (#141): `make check` records the tree it passed on, and the
pre-push hook skips the tests for a pushed commit with that tree, allowing only
review records to differ. Everything else must still run the tests."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
CHECKED_TREE = SCRIPTS / "checked_tree.sh"
PREPUSH = SCRIPTS / "prepush_tests.sh"


def clean_env(**extra: str) -> dict[str, str]:
    """Git settings of our own, so a pre-push hook's GIT_DIR or a user's global
    config (signing, hooks) does not reach the throwaway repository. An outer
    make's MAKEFLAGS is dropped too: CI's `make test PYTEST_ARGS=...` would
    otherwise reach the inner `make check` and rightly stop it recording."""
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("GIT_", "PYTEST_", "PRE_COMMIT_", "MAKE", "MFLAGS"))
    }
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_NAME="t",
        GIT_AUTHOR_EMAIL="t@example.com",
        GIT_COMMITTER_NAME="t",
        GIT_COMMITTER_EMAIL="t@example.com",
    )
    env.update(extra)
    return env


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", *args], cwd=repo, env=clean_env(), check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def tree_script(repo: Path, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(CHECKED_TREE), *args], cwd=repo, env=clean_env(**env), capture_output=True, text=True
    )


def commit_all(repo: Path, message: str) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def check_passes(repo: Path) -> str:
    """What `make check` does around a passing run: snapshot, then record."""
    tree = tree_script(repo, "snapshot").stdout.strip()
    assert tree
    assert tree_script(repo, "record", tree).returncode == 0
    return tree


def is_verified(repo: Path, ref: str = "HEAD") -> bool:
    return tree_script(repo, "verified", ref).returncode == 0


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "work")
    (repo / ".gitignore").write_text("output/\n")
    (repo / "plans").mkdir()
    (repo / "plans" / "task_review.md").write_text("# Review\n")
    (repo / "code.py").write_text("x = 1\n")
    commit_all(repo, "start")
    return repo


def test_a_checked_commit_is_verified(repo: Path) -> None:
    check_passes(repo)
    assert is_verified(repo)


def test_nothing_is_verified_before_a_check(repo: Path) -> None:
    assert not is_verified(repo)


def test_a_later_review_record_does_not_need_the_tests_again(repo: Path) -> None:
    check_passes(repo)
    (repo / "plans" / "task_review.md").write_text("# Review\n\nAccepted.\n")
    (repo / "plans" / "other_review.md").write_text("# Another review\n")
    commit_all(repo, "record the review")
    assert is_verified(repo)


@pytest.mark.parametrize(
    "path",
    ["code.py", "plans/notes.md", "plans/deep/x_review.md", "x_review.md"],
)
def test_any_other_change_needs_the_tests(repo: Path, path: str) -> None:
    check_passes(repo)
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text("changed\n")
    commit_all(repo, "change")
    assert not is_verified(repo)


def test_a_deleted_file_needs_the_tests(repo: Path) -> None:
    check_passes(repo)
    (repo / "code.py").unlink()
    commit_all(repo, "delete")
    assert not is_verified(repo)


def test_the_check_covers_the_files_on_disk_not_the_last_commit(repo: Path) -> None:
    """A check run on uncommitted edits says nothing about the commit before them,
    and a commit leaving some of the checked edits out is not the checked tree."""
    (repo / "code.py").write_text("x = 2\n")
    (repo / "new.py").write_text("y = 1\n")
    check_passes(repo)
    assert not is_verified(repo)

    git(repo, "add", "code.py")
    git(repo, "commit", "-q", "-m", "half")  # new.py still untracked
    assert not is_verified(repo)

    commit_all(repo, "the rest")
    assert is_verified(repo)


@pytest.mark.parametrize("flag", ["--assume-unchanged", "--skip-worktree"])
def test_index_flags_do_not_hide_files_on_disk(repo: Path, flag: str) -> None:
    """The tests read code.py from disk; an index entry marked unchanged must not
    make the snapshot claim the committed content was checked."""
    git(repo, "update-index", flag, "code.py")
    (repo / "code.py").write_text("x = 2\n")
    check_passes(repo)
    assert not is_verified(repo)


def test_a_tracked_file_matching_an_ignore_rule_is_part_of_the_tree(repo: Path) -> None:
    """PS-6: a force-added file the tests read must be in the checked tree, so a
    commit removing it is not taken for the checked one."""
    (repo / ".gitignore").write_text("output/\nfixture.txt\n")
    (repo / "fixture.txt").write_text("data\n")
    git(repo, "add", "-f", "fixture.txt")
    commit_all(repo, "fixture")
    check_passes(repo)
    assert is_verified(repo)

    git(repo, "rm", "-q", "fixture.txt")
    commit_all(repo, "drop the fixture")
    assert not is_verified(repo)


def test_a_staged_ignored_file_is_part_of_the_tree(repo: Path) -> None:
    (repo / ".gitignore").write_text("output/\nfixture.txt\n")
    commit_all(repo, "ignore")
    (repo / "fixture.txt").write_text("data\n")
    git(repo, "add", "-f", "fixture.txt")
    check_passes(repo)
    git(repo, "commit", "-q", "-m", "fixture")
    assert is_verified(repo)


def test_a_file_untracked_with_rm_cached_is_not_dropped(repo: Path) -> None:
    """Still on disk and in HEAD, so the tests may read it: the commit dropping it
    is not the checked tree."""
    (repo / ".gitignore").write_text("output/\ncode.py\n")
    commit_all(repo, "ignore code.py")
    git(repo, "rm", "-q", "--cached", "code.py")
    check_passes(repo)
    git(repo, "commit", "-q", "-m", "untrack")
    assert not is_verified(repo)


def damage_index(repo: Path) -> bytes:
    """Cut the index short of its header, so `git ls-files` fails (exit 128)."""
    index = repo / ".git" / "index"
    whole = index.read_bytes()
    index.write_bytes(whole[:10])
    return whole


def test_a_damaged_index_gives_no_snapshot_and_no_record(repo: Path) -> None:
    """PS-7: the staged, ignored fixture is listed only in the real index, so an
    unreadable index must not leave a snapshot built from HEAD alone."""
    (repo / ".gitignore").write_text("output/\nfixture.txt\n")
    commit_all(repo, "ignore")
    (repo / "fixture.txt").write_text("data\n")
    git(repo, "add", "-f", "fixture.txt")
    tree = tree_script(repo, "snapshot").stdout.strip()
    whole = damage_index(repo)

    done = tree_script(repo, "snapshot")
    assert done.returncode != 0
    assert done.stdout == ""
    assert "not recording" in tree_script(repo, "record", tree).stderr

    (repo / ".git" / "index").write_bytes(whole)
    git(repo, "rm", "-q", "--cached", "fixture.txt")
    assert not is_verified(repo)


def test_a_broken_head_ref_gives_no_snapshot(repo: Path) -> None:
    """PS-9: a branch ref git cannot read must not pass for a branch with no
    commit; the HEAD list is needed for files untracked with `rm --cached`."""
    (repo / ".gitignore").write_text("output/\nfixture.txt\n")
    (repo / "fixture.txt").write_text("data\n")
    git(repo, "add", "-f", ".gitignore", "fixture.txt")
    commit_all(repo, "fixture")
    git(repo, "rm", "-q", "--cached", "fixture.txt")
    tree = tree_script(repo, "snapshot").stdout.strip()
    ref = repo / ".git" / "refs" / "heads" / "work"
    good = ref.read_text()
    ref.write_text("not a hash\n")
    try:
        done = tree_script(repo, "snapshot")
        assert done.returncode != 0
        assert done.stdout == ""
        assert "not recording" in tree_script(repo, "record", tree).stderr
    finally:
        ref.write_text(good)
    (repo / "fixture.txt").unlink()
    git(repo, "commit", "-q", "-m", "drop the fixture")
    assert not is_verified(repo)


def test_a_branch_with_no_commit_gives_no_snapshot(tmp_path: Path) -> None:
    repo = tmp_path / "new"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "work")
    (repo / "code.py").write_text("x = 1\n")
    assert tree_script(repo, "snapshot").returncode != 0


def test_a_file_replaced_by_a_directory_is_snapshotted(repo: Path) -> None:
    """PS-8: update-index refuses a tracked path that is now a directory."""
    git(repo, "rm", "-q", "code.py")
    (repo / "code.py").mkdir()
    (repo / "code.py" / "module.py").write_text("y = 1\n")
    git(repo, "add", "code.py/module.py")
    check_passes(repo)
    git(repo, "commit", "-q", "-m", "a package")
    assert is_verified(repo)


def test_ignored_files_are_not_part_of_the_tree(repo: Path) -> None:
    (repo / "output").mkdir()
    (repo / "output" / "result.csv").write_text("a\n")
    check_passes(repo)
    assert is_verified(repo)


def test_files_changed_during_the_run_are_not_recorded(repo: Path) -> None:
    tree = tree_script(repo, "snapshot").stdout.strip()
    (repo / "code.py").write_text("x = 3\n")
    done = tree_script(repo, "record", tree)
    assert done.returncode == 0
    assert "not recording" in done.stderr
    commit_all(repo, "edit")
    assert not is_verified(repo)
    (repo / "code.py").write_text("x = 1\n")
    commit_all(repo, "undo")
    assert not is_verified(repo)


@pytest.mark.parametrize("variable", ["PYTEST_ARGS", "PYTEST_ADDOPTS"])
def test_a_partial_run_is_not_recorded(repo: Path, variable: str) -> None:
    tree = tree_script(repo, "snapshot").stdout.strip()
    done = tree_script(repo, "record", tree, **{variable: "-k one"})
    assert "not recording" in done.stderr
    assert not is_verified(repo)


def test_a_record_naming_a_missing_tree_is_not_trusted(repo: Path) -> None:
    records = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    (records / "walkbike-checked-trees").write_text("0123456789abcdef0123456789abcdef01234567 1\n")
    assert not is_verified(repo)


def test_an_unknown_ref_is_not_verified(repo: Path) -> None:
    check_passes(repo)
    assert not is_verified(repo, "no-such-branch")


def test_records_keep_the_last_fifty(repo: Path) -> None:
    for n in range(55):
        (repo / "code.py").write_text(f"x = {n}\n")
        check_passes(repo)
    records = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    lines = (records / "walkbike-checked-trees").read_text().splitlines()
    assert len(lines) == 50
    commit_all(repo, "last")
    assert is_verified(repo)


@pytest.mark.skipif(shutil.which("flock") is None, reason="no flock: a lost line is accepted")
def test_checks_finishing_together_keep_every_record(repo: Path) -> None:
    tree = tree_script(repo, "snapshot").stdout.strip()
    writers = [
        subprocess.Popen([str(CHECKED_TREE), "record", tree], cwd=repo, env=clean_env())
        for _ in range(20)
    ]
    assert all(w.wait() == 0 for w in writers)
    records = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    assert len((records / "walkbike-checked-trees").read_text().splitlines()) == 20


def test_worktrees_share_the_records(repo: Path, tmp_path: Path) -> None:
    other = tmp_path / "other"
    git(repo, "worktree", "add", "-q", "-b", "side", str(other))
    check_passes(other)
    assert is_verified(repo, "side")


def fake_uv(tmp_path: Path) -> tuple[dict[str, str], Path]:
    """A `uv` that logs its arguments instead of running anything; it fails a
    pytest run when FAIL_TESTS is set. Returns the environment and the log."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    log = tmp_path / "uv.log"
    uv = bin_dir / "uv"
    uv.write_text(
        "#!/bin/sh\n"
        f'echo "$*" >>"{log}"\n'
        'case "$*" in *pytest*) [ -z "${FAIL_TESTS:-}" ] || exit 1 ;; esac\n'
    )
    uv.chmod(0o755)
    return {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}, log


def ran_tests(log: Path) -> bool:
    return log.exists() and "pytest" in log.read_text()


# The hook, end to end under a real `git push`. The shim stands in for prek
# 0.6.0: it passes on only the first pushed ref and swallows the rest.
needs_proc = pytest.mark.skipif(
    not sys.platform.startswith("linux"), reason="the single-ref proof reads /proc"
)


@pytest.fixture
def pushing(repo: Path, tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    hook = repo / ".git" / "hooks" / "pre-push"
    hook.write_text(
        "#!/bin/sh\n"
        "read -r _ sha _ _\n"
        "cat >/dev/null\n"
        'PRE_COMMIT_TO_REF="$sha" ' + str(PREPUSH) + "\n"
    )
    hook.chmod(0o755)
    env, log = fake_uv(tmp_path)
    return repo, log, env


def push(pushing: tuple[Path, Path, dict[str, str]], *args: str) -> bool:
    """Push and say whether the hook ran the tests."""
    repo, log, env = pushing
    log.unlink(missing_ok=True)
    subprocess.run(
        ["git", "push", "-q", *args],
        cwd=repo,
        env=clean_env(**env),
        check=True,
        capture_output=True,
    )
    return ran_tests(log)


def test_the_hook_runs_the_tests_on_an_unchecked_push(
    pushing: tuple[Path, Path, dict[str, str]],
) -> None:
    assert push(pushing, "origin", "work")


@needs_proc
@pytest.mark.parametrize(
    "args",
    [("origin", "work"), ("origin", "HEAD"), ("-u", "--force-with-lease", "origin", "work:work")],
)
def test_the_hook_skips_a_checked_single_ref_push(
    pushing: tuple[Path, Path, dict[str, str]], args: tuple[str, ...]
) -> None:
    check_passes(pushing[0])
    assert not push(pushing, *args)


@needs_proc
def test_the_hook_checks_the_pushed_commit_not_head(
    pushing: tuple[Path, Path, dict[str, str]],
) -> None:
    repo = pushing[0]
    check_passes(repo)
    git(repo, "branch", "checked")
    (repo / "code.py").write_text("x = 9\n")
    commit_all(repo, "unchecked")
    assert not push(pushing, "origin", "checked")
    assert push(pushing, "origin", "work")


@pytest.mark.parametrize("order", ["checked first", "unchecked first"])
def test_a_second_unchecked_ref_runs_the_tests(
    pushing: tuple[Path, Path, dict[str, str]], order: str
) -> None:
    """prek names only the first ref, so a checked first ref must not cover a second."""
    repo = pushing[0]
    check_passes(repo)
    git(repo, "branch", "checked")
    (repo / "code.py").write_text("x = 9\n")
    commit_all(repo, "unchecked")
    refs = ["checked", "work"] if order == "checked first" else ["work", "checked"]
    assert push(pushing, "origin", *refs)


@pytest.mark.parametrize(
    "args", [("--all", "origin"), ("--follow-tags", "origin", "work"), ("origin", "refs/heads/*")]
)
def test_options_that_can_add_refs_run_the_tests(
    pushing: tuple[Path, Path, dict[str, str]], args: tuple[str, ...]
) -> None:
    check_passes(pushing[0])
    assert push(pushing, *args)


@needs_proc
def test_a_plain_push_of_the_current_branch_skips(
    pushing: tuple[Path, Path, dict[str, str]],
) -> None:
    """The control for the config cases below: `git push` with no arguments."""
    repo = pushing[0]
    push(pushing, "-u", "origin", "work")
    (repo / "code.py").write_text("x = 7\n")
    commit_all(repo, "next")
    check_passes(repo)
    assert not push(pushing)


@pytest.mark.parametrize(
    ("key", "value"),
    [("push.followTags", "true"), ("push.default", "matching"), ("remote.origin.mirror", "true")],
)
def test_config_that_can_add_refs_runs_the_tests(
    pushing: tuple[Path, Path, dict[str, str]], key: str, value: str
) -> None:
    repo = pushing[0]
    push(pushing, "-u", "origin", "work")
    (repo / "code.py").write_text("x = 7\n")
    commit_all(repo, "next")
    check_passes(repo)
    git(repo, "config", key, value)
    assert push(pushing)


def test_the_hook_runs_pytest_as_make_test_does(
    pushing: tuple[Path, Path, dict[str, str]],
) -> None:
    """The same workers and scheduler as `make test`, less coverage (TS3-1)."""
    assert push(pushing, "origin", "work")
    hook = pushing[1].read_text().split()
    make = subprocess.run(
        ["make", "-n", "--no-print-directory", "test", "TEST_WORKERS=8", "PYTEST_ARGS="],
        cwd=ROOT,
        env=clean_env(),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    assert make[0] == "uv" and "--cov" in make
    assert hook == [word for word in make[1:] if word != "--cov"]
    assert "worksteal" in hook


def test_the_hook_runs_the_tests_outside_git_push(repo: Path, tmp_path: Path) -> None:
    check_passes(repo)
    env, log = fake_uv(tmp_path)
    # The suite itself may run inside a real `git push` (the pre-push hook),
    # which the script would find among its ancestors. `setsid -f` re-parents
    # it away from them; the captured stdout still makes run() wait for it.
    detach = ["setsid", "-f"] if shutil.which("setsid") else []
    subprocess.run(
        [*detach, str(PREPUSH)], cwd=repo, env=clean_env(**env), check=True, capture_output=True
    )
    assert ran_tests(log)


# `make check` itself, with the real Makefile and scripts and a fake uv.


@pytest.fixture
def make_repo(repo: Path, tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    shutil.copy(ROOT / "Makefile", repo / "Makefile")
    shutil.copytree(SCRIPTS, repo / "scripts")
    commit_all(repo, "make")
    env, log = fake_uv(tmp_path)
    return repo, log, env


def make(make_repo: tuple[Path, Path, dict[str, str]], *args: str, **env: str) -> int:
    repo, _, base = make_repo
    done = subprocess.run(
        ["make", "--no-print-directory", *args, "check"],
        cwd=repo,
        env=clean_env(**base, **env),
        capture_output=True,
        text=True,
    )
    return done.returncode


def test_a_passing_make_check_records(make_repo: tuple[Path, Path, dict[str, str]]) -> None:
    assert make(make_repo) == 0
    assert ran_tests(make_repo[1])
    assert is_verified(make_repo[0])


def test_a_failing_make_check_records_nothing(make_repo: tuple[Path, Path, dict[str, str]]) -> None:
    assert make(make_repo, FAIL_TESTS="1") != 0
    assert not is_verified(make_repo[0])


@pytest.mark.parametrize("flag", ["-n", "-t", "-q", "-i", "-ik"])
def test_make_flags_that_skip_or_hide_the_tests_record_nothing(
    make_repo: tuple[Path, Path, dict[str, str]], flag: str
) -> None:
    make(make_repo, flag, FAIL_TESTS="1")
    assert not is_verified(make_repo[0])


def test_extra_pytest_arguments_record_nothing(
    make_repo: tuple[Path, Path, dict[str, str]],
) -> None:
    assert make(make_repo, "PYTEST_ARGS=-k one") == 0
    assert not is_verified(make_repo[0])


def test_a_damaged_index_still_runs_the_checks(
    make_repo: tuple[Path, Path, dict[str, str]],
) -> None:
    repo, log, _ = make_repo
    whole = damage_index(repo)
    try:
        assert make(make_repo) == 0
    finally:
        (repo / ".git" / "index").write_bytes(whole)
    assert ran_tests(log)
    assert not is_verified(repo)


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores the read-only object store")
def test_a_failed_snapshot_still_runs_the_checks(
    make_repo: tuple[Path, Path, dict[str, str]],
) -> None:
    repo, log, _ = make_repo
    (repo / "code.py").write_text("x = 5\n")  # a blob the snapshot must write
    objects = repo / ".git" / "objects"
    dirs = [objects, *[p for p in objects.rglob("*") if p.is_dir()]]
    for d in dirs:
        d.chmod(0o555)
    try:
        assert make(make_repo) == 0
    finally:
        for d in dirs:
            d.chmod(0o755)
    calls = log.read_text()
    assert "ruff check" in calls and "mypy" in calls and "pytest" in calls
    commit_all(repo, "edit")
    assert not is_verified(repo)
