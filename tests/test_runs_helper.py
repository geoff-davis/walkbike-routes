"""The tests' shared demo runs: each study built once, each test given its own copy."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tests import runs
from walkbike_routes import __main__ as cli
from walkbike_routes import config


def test_a_study_is_built_once_and_each_folder_gets_its_own_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    built: list[Path] = []

    def build(study: Any, out: Path) -> Path:
        built.append(out)
        out.mkdir()
        (out / "links.parquet").write_text(study.study)
        return out / "manifest.json"

    monkeypatch.setattr(runs, "ROOT", tmp_path / "root")
    monkeypatch.setattr(runs, "_built", {})
    (tmp_path / "root").mkdir()
    monkeypatch.setattr(cli, "build", build)
    monkeypatch.setattr(config, "load", lambda path: type("Study", (), {"study": "one"}))
    first = runs.built(tmp_path / "a", {"study": "one"})
    second = runs.built(tmp_path / "b", {"study": "one"})
    assert len(built) == 1
    assert first == tmp_path / "a" / "out" and second == tmp_path / "b" / "out"
    assert (tmp_path / "b" / "study.yaml").read_text() == "study: one\n"
    (first / "links.parquet").write_text("changed by one test")
    assert (second / "links.parquet").read_text() == "one"  # not shared
    assert (built[0] / "links.parquet").read_text() == "one"  # nor the kept build
    runs.built(tmp_path / "c", {"study": "two"})
    assert len(built) == 2  # another study is another build


def test_a_build_that_fails_part_way_is_built_again_next_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A build that raised leaves nothing behind that the next test would trip on."""
    calls: list[Path] = []

    def build(study: Any, out: Path) -> Path:
        calls.append(out)
        out.mkdir()
        (out / "links.parquet").write_text("partial")
        if len(calls) == 1:
            raise OSError("interrupted")
        (out / "links.parquet").write_text("whole")
        return out / "manifest.json"

    monkeypatch.setattr(runs, "ROOT", tmp_path / "root")
    monkeypatch.setattr(runs, "_built", {})
    (tmp_path / "root").mkdir()
    monkeypatch.setattr(cli, "build", build)
    monkeypatch.setattr(config, "load", lambda path: type("Study", (), {"study": "one"}))
    with pytest.raises(OSError, match="interrupted"):
        runs.built(tmp_path / "a", {"study": "one"})
    out = runs.built(tmp_path / "b", {"study": "one"})
    assert len(calls) == 2
    assert (out / "links.parquet").read_text() == "whole"
