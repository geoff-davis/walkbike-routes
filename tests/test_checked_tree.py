"""The pre-push skip (#141): `make check` records the tree it passed on, and the
pre-push hook skips the tests for a pushed commit with that tree, allowing only
review records to differ. Everything else must still run the tests."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CHECKED_TREE = SCRIPTS / "checked_tree.sh"
PREPUSH = SCRIPTS / "prepush_tests.sh"


def clean_env(**extra: str) -> dict[str, str]:
    """Git settings of our own, so a pre-push hook's GIT_DIR or a user's global
    config (signing, hooks) does not reach the throwaway repository."""
    env = {
        k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PYTEST_", "PRE_COMMIT_"))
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


def test_worktrees_share_the_records(repo: Path, tmp_path: Path) -> None:
    other = tmp_path / "other"
    git(repo, "worktree", "add", "-q", "-b", "side", str(other))
    check_passes(other)
    assert is_verified(repo, "side")


def fake_uv(tmp_path: Path) -> dict[str, str]:
    """A `uv` that says it ran, so the hook's test branch is seen without running pytest."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    uv = bin_dir / "uv"
    uv.write_text('#!/bin/sh\necho "fake uv $*"\n')
    uv.chmod(0o755)
    return {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}


def prepush(repo: Path, tmp_path: Path, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(PREPUSH)],
        cwd=repo,
        env=clean_env(**fake_uv(tmp_path), **env),
        capture_output=True,
        text=True,
    )


def test_the_hook_runs_the_tests_on_an_unchecked_push(repo: Path, tmp_path: Path) -> None:
    done = prepush(repo, tmp_path)
    assert done.returncode == 0
    assert "fake uv run --locked pytest -q -n 8" in done.stdout


def test_the_hook_skips_a_checked_push(repo: Path, tmp_path: Path) -> None:
    check_passes(repo)
    done = prepush(repo, tmp_path)
    assert done.returncode == 0
    assert "skipped" in done.stdout
    assert "fake uv" not in done.stdout


def test_the_hook_checks_the_pushed_commit_not_head(repo: Path, tmp_path: Path) -> None:
    checked = git(repo, "rev-parse", "HEAD")
    check_passes(repo)
    (repo / "code.py").write_text("x = 9\n")
    unchecked = commit_all(repo, "unchecked")

    assert "skipped" in prepush(repo, tmp_path, PRE_COMMIT_TO_REF=checked).stdout
    assert "fake uv" in prepush(repo, tmp_path, PRE_COMMIT_TO_REF=unchecked).stdout
