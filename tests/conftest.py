"""Shared test setup."""

from __future__ import annotations

import pytest

from tests import runs
from walkbike_routes import __main__ as cli
from walkbike_routes.report import parallel


@pytest.fixture(scope="session", autouse=True)
def _demo_runs(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Where :mod:`tests.runs` keeps the demo runs it built, for this test process."""
    runs.ROOT = tmp_path_factory.mktemp("demo-runs")


@pytest.fixture(autouse=True)
def _no_env_file(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep a developer's .env (and its keys) out of tests that call the CLI."""
    monkeypatch.setattr(cli, "load_env_file", lambda *args, **kwargs: [])


@pytest.fixture(autouse=True)
def _one_process(monkeypatch: pytest.MonkeyPatch) -> None:
    """``report`` and ``site-export`` work in this one process unless a test asks for
    more with ``--jobs``: a test's monkeypatch does not reach a worker process."""
    monkeypatch.setattr(parallel, "DEFAULT_JOBS", 1)
