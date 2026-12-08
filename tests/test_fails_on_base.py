"""scripts/fails_on_base.sh refuses what it cannot run, before touching any worktree."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "fails_on_base.sh"


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(SCRIPT), *args], capture_output=True, text=True, cwd=SCRIPT.parents[1], check=False
    )


def test_it_needs_a_base_and_a_test() -> None:
    for args in ((), ("HEAD",)):
        ran = _run(*args)
        assert ran.returncode == 2 and "usage: scripts/fails_on_base.sh" in ran.stderr


def test_it_refuses_a_base_it_cannot_resolve() -> None:
    ran = _run("no-such-ref-anywhere", "tests/test_fails_on_base.py")
    assert ran.returncode == 2 and "cannot resolve no-such-ref-anywhere" in ran.stderr


def test_it_stops_and_removes_nothing_when_it_has_no_temporary_folder(tmp_path: Path) -> None:
    before = subprocess.run(["git", "worktree", "list"], capture_output=True, text=True, check=True)
    ran = subprocess.run(
        [str(SCRIPT), "HEAD", "tests/test_fails_on_base.py"],
        capture_output=True,
        text=True,
        cwd=SCRIPT.parents[1],
        check=False,
        env={**os.environ, "TMPDIR": str(tmp_path / "missing")},
    )
    after = subprocess.run(["git", "worktree", "list"], capture_output=True, text=True, check=True)
    assert ran.returncode == 2 and "could not make a temporary directory" in ran.stderr
    assert "worktree remove" not in ran.stderr and before.stdout == after.stdout


def test_it_unregisters_a_worktree_whose_checkout_hook_failed(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    (hooks / "post-checkout").write_text("#!/bin/sh\nexit 1\n")
    (hooks / "post-checkout").chmod(0o755)
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts" / "fails_on_base.sh").write_bytes(SCRIPT.read_bytes())
    (repo / "scripts" / "fails_on_base.sh").chmod(0o755)

    # A git hook (pre-push runs this suite) exports GIT_DIR and the like, which
    # would point these commands at the outer repository.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True, env=env
        ).stdout

    git("init", "-q")
    git("add", ".")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "t")
    git("config", "core.hooksPath", str(hooks))
    ran = subprocess.run(
        [str(repo / "scripts" / "fails_on_base.sh"), "HEAD", "tests/x.py"],
        capture_output=True,
        text=True,
        cwd=repo,
        check=False,
        env={**env, "TMPDIR": str(tmp_path)},
    )
    assert ran.returncode == 2 and "could not check out" in ran.stderr
    assert git("worktree", "list", "--porcelain").count("worktree ") == 1
