"""scripts/fails_on_base.sh refuses what it cannot run, before touching any worktree."""

from __future__ import annotations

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
