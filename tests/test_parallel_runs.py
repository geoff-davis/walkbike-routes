"""Destinations routed in parallel give the same outputs as one after another."""

from __future__ import annotations

import dataclasses
import logging
import multiprocessing
import os
import re
import time
import types
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from walkbike_routes import __main__ as cli
from walkbike_routes import config
from walkbike_routes import study as study_module

DEMO = Path(__file__).resolve().parents[1] / "config" / "demo.yaml"


def _study() -> config.Study:
    """The demo town, with a shorter limit."""
    return dataclasses.replace(config.load(DEMO), shorter_limits_min=(5.0,))


def _shared_out(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """How many tasks each pool of workers is given, from now on."""
    sizes: list[int] = []
    forked = study_module._forked

    def counted(tasks: Any, *args: Any) -> Any:
        sizes.append(len(tasks))
        return forked(tasks, *args)

    monkeypatch.setattr(study_module, "_forked", counted)
    return sizes


def _progress(caplog: pytest.LogCaptureFixture) -> list[tuple[str, int, int, bool]]:
    """Each "... done (n of N done, ETA hh:mm)" line since the last clear: (run, n, N, ETA?)."""
    found = []
    for record in caplog.records:
        line = record.getMessage()
        if hit := re.fullmatch(
            r".+?: (\S+ by \S+ \(\S+\)) done \((\d+) of (\d+) done(, ETA \d\d:\d\d)?\)", line
        ):
            found.append((hit[1], int(hit[2]), int(hit[3]), hit[4] is not None))
    return found


@pytest.mark.parametrize("by_preset", [True, False], ids=["presets", "destinations"])
def test_parallel_workers_write_the_same_outputs(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    by_preset: bool,
) -> None:
    """With two workers and two destinations, whole presets are shared out; when that is
    turned off, the first destination is routed in this process and the second in a worker."""
    if not by_preset:
        monkeypatch.setattr(study_module, "_by_preset", lambda *counts: False)
    sizes = _shared_out(monkeypatch)
    alone, together = tmp_path / "alone", tmp_path / "together"
    study = _study()
    runs = {
        f"{d.id} by {mode} ({name})"
        for d in study.destinations
        for mode in study.modes
        for name in study.presets[mode]
    }
    caplog.set_level(logging.INFO, logger="walkbike_routes.study")
    for out, workers in ((alone, 1), (together, 2)):
        caplog.clear()
        cli.build(_study(), out, workers=workers)
        # Each run is logged once as it finishes, counted up to all of them, with an
        # ETA while some are left.
        lines = _progress(caplog)
        assert sorted(run for run, *_ in lines) == sorted(runs), workers
        assert [(n, total) for _, n, total, _ in lines] == [
            (n, len(runs)) for n in range(1, len(runs) + 1)
        ]
        assert [eta for *_, eta in lines] == [True] * (len(runs) - 1) + [False]
    presets = sum(len(study.presets[mode]) for mode in study.modes)
    assert sizes == ([presets] if by_preset else [1] * presets)
    found = sorted(p.relative_to(alone) for p in alone.rglob("*.parquet"))
    assert found == sorted(p.relative_to(together) for p in together.rglob("*.parquet"))
    assert {p.parts[0] for p in found} >= {"school", "downtown"}
    for path in found:
        pd.testing.assert_frame_equal(
            pd.read_parquet(alone / path), pd.read_parquet(together / path), obj=str(path)
        )
    pd.testing.assert_frame_equal(
        pd.read_csv(alone / "summary.csv"), pd.read_csv(together / "summary.csv")
    )


def test_jobs_below_one_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        cli.main(["run", "--config", str(DEMO), "--out", str(tmp_path), "--jobs", "0"])
    assert "--jobs: expected 1 or more" in capsys.readouterr().err


def test_each_preset_builds_on_the_smallest_destination_then_routes_the_largest_first() -> None:
    """The first destination builds the network alone, so it is the quickest; the rest
    start with the most homes, so a long one does not run by itself at the end."""
    study = _study()
    homes = {"a": 5, "b": 40, "c": 2, "d": 40, "e": 9}
    pairs = [
        (types.SimpleNamespace(origins=range(n)), dataclasses.replace(study.destinations[0], id=k))
        for k, n in homes.items()
    ]
    first, rest = study_module._order(pairs)  # type: ignore[arg-type]
    assert [d.id for _, d in first] == ["c"]
    assert [d.id for _, d in rest] == ["b", "d", "e", "a"]  # ties keep the study's order
    assert study_module._order([]) == ([], [])


def test_a_worker_error_waits_for_the_other_runs_to_finish_writing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Leaving the pool at the first error would kill a sibling mid-write and leave
    a broken file behind; the error is raised once the others are done."""
    study = _study()

    def run(
        context: object, destination: config.Destination, *args: object, **kw: object
    ) -> tuple[list[Path], list[dict[str, object]], None]:
        if destination.id == "boom":
            raise ValueError("boom")
        time.sleep(1)
        (tmp_path / destination.id).write_text("whole")
        return [], [], None

    monkeypatch.setattr(study_module, "_run", run)
    pairs = [(None, dataclasses.replace(study.destinations[0], id=k)) for k in ("boom", "slow")]
    finished: list[str] = []
    with pytest.raises(ValueError, match="boom"):
        study_module._each(
            pairs,  # type: ignore[arg-type]
            "walk",
            "x",
            None,
            True,
            2,
            lambda d: finished.append(d.id),
        )
    assert (tmp_path / "slow").read_text() == "whole"
    assert finished == ["slow"]


def test_runs_route_three_destinations_at_once_by_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: dict[str, int] = {}
    monkeypatch.setattr(
        cli, "build", lambda *args, workers, **kw: seen.update(workers=workers) or []
    )
    monkeypatch.setattr(cli, "_write_reports", lambda *args, **kw: [], raising=False)
    cli.main(["run", "--config", str(DEMO), "--out", str(tmp_path), "--no-map"])
    assert seen["workers"] == cli.DEFAULT_JOBS == min(3, os.cpu_count() or 1)


@pytest.mark.parametrize(
    ("presets", "destinations", "workers", "expected"),
    [
        (6, 1, 3, True),  # one destination has nothing else to share out
        (6, 1, 1, False),
        (1, 1, 3, False),
        (6, 2, 2, True),  # the first destination is routed alone, so one is left
        (6, 3, 2, False),  # two are left for two workers, on one network
        (6, 3, 8, True),
        (6, 8, 8, False),  # seven at once beats six
        (6, 20, 3, False),
    ],
)
def test_presets_are_shared_out_only_where_that_keeps_more_workers_busy(
    presets: int, destinations: int, workers: int, expected: bool
) -> None:
    assert study_module._by_preset(presets, destinations, workers) is expected


def test_one_destination_runs_where_workers_cannot_be_forked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_context = multiprocessing.get_context

    def only_spawn(method: str | None = None) -> Any:
        if method == "fork":
            raise ValueError("cannot find context for 'fork'")
        return get_context(method)

    monkeypatch.setattr(multiprocessing, "get_context", only_spawn)
    study = _study()
    study = dataclasses.replace(study, destinations=study.destinations[:1])
    alone, asked_for_three = tmp_path / "alone", tmp_path / "three"
    for out, workers in ((alone, 1), (asked_for_three, 3)):
        cli.build(study, out, workers=workers)
    tables = sorted(p.relative_to(alone) for p in alone.rglob("*.parquet"))
    assert tables
    for table in tables:
        assert (asked_for_three / table).read_bytes() == (alone / table).read_bytes()
