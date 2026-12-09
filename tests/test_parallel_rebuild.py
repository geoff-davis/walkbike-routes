"""``report`` and ``site-export`` with ``--jobs``: each destination worked out in a
worker process, with the same files as one process writes."""

from __future__ import annotations

import dataclasses
import logging
import multiprocessing
import os
import re
import shutil
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ALL_COMPLETED, Future, wait
from concurrent.futures.process import BrokenProcessPool
from functools import partial
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import pytest
import yaml
from shapely.geometry import Point

from tests import runs
from walkbike_routes import __main__ as cli
from walkbike_routes import config, demo
from walkbike_routes.report import cache, parallel

DEMO = Path(__file__).resolve().parents[1] / "config" / "demo.yaml"
# A made-up school on the demo town's grid, at a block's corner (row, column).
EXTRA = "far-school"
EXTRA_SPOT = (1, 10)


def _demo_run(folder: Path) -> Path:
    """The demo run to both its destinations, with the site published (built once,
    copied here)."""
    raw = yaml.safe_load(DEMO.read_text())
    raw["site"] = {"publish": True}
    raw["shorter_limits_min"] = [10]
    return runs.built(folder, raw)


def _three_run(folder: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The demo run to its own two destinations (the school with its gates and ages,
    downtown with its area) and to a third, made-up school: more destinations than
    two workers, so one waits for the first worker free."""
    real = demo.build

    def town(seed: int = demo.SEED) -> demo.Town:
        made = real(seed)
        x, y = demo.xy(*EXTRA_SPOT)
        extra = gpd.GeoDataFrame(
            {"destination_id": [EXTRA], "name": [EXTRA], "kind": ["point"]},
            geometry=[Point(x + 60, y + 60)],
            crs=demo.CRS,
        )
        three = gpd.GeoDataFrame(pd.concat([made.destinations, extra], ignore_index=True))
        return dataclasses.replace(made, destinations=three)

    monkeypatch.setattr(demo, "build", town)
    raw = yaml.safe_load(DEMO.read_text())
    raw.update(
        site={"publish": True},
        destinations=[*raw["destinations"], {"id": EXTRA, "name": EXTRA, "kind": "point"}],
        shorter_limits_min=[10],
    )
    path = folder / "study.yaml"
    path.write_text(yaml.safe_dump(raw))
    cli.build(config.load(path), folder / "out")
    return folder / "out"


def _written(out: Path) -> dict[str, bytes]:
    """Every file a rebuild writes, the saved figures' tables included."""
    found = {
        str(p.relative_to(out)): p.read_bytes()
        for p in sorted(out.rglob("*"))
        if p.is_file() and p.suffix in (".html", ".md", ".json") and cache.FOLDER not in p.parts
    }
    for p in sorted((out / cache.FOLDER).rglob("*")):
        if p.is_file():  # by name within the key's folder, which is the same in both
            found[str(p.relative_to(out))] = p.read_bytes()
    return found


# Four whole rebuilds, two of them with worker pools of their own. Under parallel
# tests on a 4-core CI runner the two tests this one replaced took over the usual 60 s.
@pytest.mark.timeout(240)
def test_one_job_and_two_write_the_same_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _three_run(tmp_path, monkeypatch)
    one, several = out.parent / "one", out.parent / "several"
    shutil.copytree(out, one)
    shutil.copytree(out, several)
    cli.main(["report", "--site", "--jobs", "1", "--out", str(one)])
    cli.main(["report", "--site", "--jobs", "2", "--out", str(several)])
    first, second = _written(one), _written(several)
    assert any(name.endswith(".parquet") for name in first)  # the saved lists are compared too
    assert {p.parent.name for p in one.glob("*/map.html")} >= {"school", "downtown", EXTRA}
    assert list(first) == list(second)
    assert first == second
    # site-export on its own, working everything out again.
    cli.main(["site-export", "--fresh", "--jobs", "1", "--out", str(one)])
    cli.main(["site-export", "--fresh", "--jobs", "2", "--out", str(several)])
    assert _written(one) == _written(several)


@pytest.mark.parametrize("command", ["report", "site-export"])
def test_jobs_is_read_and_must_be_one_or_more(
    command: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "manifest.json").write_text('{"run_format": 3, "files": {}}')
    asked: list[int] = []

    def ask(*_: object, jobs: int, **__: object) -> Path:
        asked.append(jobs)
        return out

    monkeypatch.setattr(cli, "_write_reports", ask)
    monkeypatch.setattr(cli, "export_site", ask)
    cli.main([command, "--jobs", "3", "--out", str(out)])
    cli.main([command, "--out", str(out)])
    assert asked == [3, parallel.DEFAULT_JOBS]
    for bad in ("0", "-2", "two"):
        with pytest.raises(SystemExit) as stopped:
            cli.main([command, "--jobs", bad, "--out", str(out)])
        assert stopped.value.code == 2
        assert "--jobs" in capsys.readouterr().err


def _slow_square(context: int, item: float) -> str:
    time.sleep(item)
    return f"{context}: {item}"


def _after(context: int, item: tuple[Path, str, str]) -> str:
    """Finish only once the parent has logged ``after`` as done (if given), so the order is set."""
    folder, name, after = item
    deadline = time.monotonic() + 60
    while after and not (folder / f"logged-{after}").exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    return f"{context}: {name}"


class _MarkLogged(logging.Handler):
    """In the parent: touch ``logged-<name>`` once "<doing> <name> (n of N done" is logged."""

    def __init__(self, folder: Path, doing: str) -> None:
        super().__init__()
        self.folder, self.doing = folder, doing

    def emit(self, record: logging.LogRecord) -> None:
        done = re.match(rf"{self.doing} (\S+) \(\d+ of \d+ done", record.getMessage())
        if done:
            (self.folder / f"logged-{done[1]}").touch()


def _fails_on_two(context: int, item: int) -> int:
    if item == 2:
        raise ValueError(f"no {item}")
    return item


def _ten() -> int:
    return 10


def _probe(context: int, item: tuple[Path, str]) -> str:
    """Note the item's start in a file, then act as its name says."""
    record, name = item
    with record.open("a") as file:
        file.write(name + "\n")
    if name == "slow-first":
        time.sleep(1)
    elif name == "held":
        # Runs until the scheduler holds an item's error (the test marks it), however
        # late either worker starts or the error arrives; 60 s only guards a hang.
        seen, until = record.with_name("failure-seen"), time.monotonic() + 60
        while not seen.exists() and time.monotonic() < until:
            time.sleep(0.02)
    elif name == "first":
        pass
    elif name == "second":
        time.sleep(0.3)  # while the slow one runs
        raise ValueError("second failed")
    elif name == "dies":
        time.sleep(0.3)
        os._exit(3)
    else:
        time.sleep(0.2)
    return name


def _one_late_setup(claim: Path) -> int:
    """A worker's setup: every worker but the first to claim ``claim`` starts 2 s late,
    as on a busy machine."""
    try:
        os.close(os.open(claim, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        time.sleep(2)
    return 10


def _dies_in_one_setup(claim: Path) -> int:
    """A worker's setup: the first worker to claim ``claim`` dies starting up."""
    try:
        os.close(os.open(claim, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        return 10
    time.sleep(0.3)
    os._exit(3)


@pytest.fixture
def no_stray_errors(
    monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> Iterator[None]:
    """Nothing printed or raised by the pool's own threads, and no worker left alive."""
    raised: list[threading.ExceptHookArgs] = []
    monkeypatch.setattr(threading, "excepthook", raised.append)
    yield
    assert not raised, raised
    assert not multiprocessing.active_children()
    err = capfd.readouterr().err
    assert "Traceback" not in err and "OSError" not in err, err


@pytest.mark.usefixtures("no_stray_errors")
@pytest.mark.parametrize("late", [False, True], ids=["prompt", "one-worker-late"])
def test_the_first_error_stops_the_queued_items_from_starting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, late: bool
) -> None:
    record = tmp_path / "started.txt"
    quick = [f"quick-{i}" for i in range(15)]
    items = [(n, (record, n)) for n in ["held", "second", *quick]]
    setup = partial(_one_late_setup, tmp_path / "claimed") if late else _ten
    seen = record.with_name("failure-seen")
    real_wait = wait

    def mark(future: Future[Any]) -> None:
        if not future.cancelled() and future.exception() is not None:
            seen.touch()  # this future already holds the error: "held" may end

    def watched(futures: Any, **kwargs: Any) -> Any:
        for future in futures:
            future.add_done_callback(mark)
        return real_wait(futures, **kwargs)

    monkeypatch.setattr(parallel, "wait", watched)
    with pytest.raises(ValueError, match="second failed") as raised:
        parallel.each(_probe, items, jobs=2, setup=setup, doing="scoring")
    assert "while scoring second," in " ".join(raised.value.__notes__)
    assert "held" in record.read_text().split()  # it ran to its end first
    time.sleep(1)  # nothing starts later, either
    begun = record.read_text().split()
    assert not set(begun) & set(quick), begun


@pytest.mark.usefixtures("no_stray_errors")
@pytest.mark.parametrize("attempt", range(3))
def test_an_error_that_lands_while_a_success_is_logged_stops_the_next_item(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, attempt: int
) -> None:
    """The first item's progress line is held until the second has failed: the item
    after them must not be handed out."""
    record = tmp_path / "started.txt"
    items = [(n, (record, n)) for n in ["first", "second", "third", "fourth"]]
    handed: list[Future[Any]] = []
    real_wait = wait

    def watched(futures: Any, **kwargs: Any) -> Any:
        handed.extend(f for f in futures if f not in handed)
        return real_wait(futures, **kwargs)

    class HeldLog:
        def info(self, message: str, *args: object) -> None:
            if "(1 of" in message % args:  # the first success: wait for every item handed out
                wait(handed, return_when=ALL_COMPLETED)

    monkeypatch.setattr(parallel, "wait", watched)
    monkeypatch.setattr(parallel, "log", HeldLog())
    with pytest.raises(ValueError, match="second failed") as raised:
        parallel.each(_probe, items, jobs=2, setup=_ten, doing="scoring")
    assert "while scoring second," in " ".join(raised.value.__notes__)
    assert sorted(record.read_text().split()) == ["first", "second"]


@pytest.mark.usefixtures("no_stray_errors")
def test_a_worker_that_dies_lists_the_destinations_in_progress(tmp_path: Path) -> None:
    record = tmp_path / "started.txt"
    items = [(n, (record, n)) for n in ["slow-first", "dies", "quick-1", "quick-2"]]
    with pytest.raises(BrokenProcessPool) as raised:
        parallel.each(_probe, items, jobs=2, setup=_ten, doing="scoring")
    notes = " ".join(raised.value.__notes__)
    assert "while scoring" not in notes  # no one destination is blamed
    # Which ran beside it depends on how fast the workers started; the one that died is listed.
    listed = notes.split("in progress were: ")[1].split(".")[0].split(", ")
    assert "dies" in listed, notes
    assert "while starting up (--jobs 1 runs them in this process)" in notes


@pytest.mark.usefixtures("no_stray_errors")
@pytest.mark.parametrize("attempt", range(3))
def test_a_worker_that_dies_starting_up_blames_no_destination(tmp_path: Path, attempt: int) -> None:
    record = tmp_path / "started.txt"
    items = [(n, (record, n)) for n in ["slow-first", "quick-1", "quick-2", "quick-3"]]
    setup = partial(_dies_in_one_setup, tmp_path / "claimed")
    with pytest.raises(BrokenProcessPool) as raised:
        parallel.each(_probe, items, jobs=2, setup=setup, doing="scoring")
    notes = " ".join(raised.value.__notes__)
    assert "while scoring" not in notes
    assert "It may have died on one of them or while starting up" in notes


def test_workers_give_results_in_the_order_asked(
    caplog: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    caplog.set_level("INFO")
    # The first finishes last: a returns only once c is logged as done, c once b is,
    # however slowly the workers start or the parent takes results in.
    ordered = [("a", (tmp_path, "a", "c")), ("b", (tmp_path, "b", "")), ("c", (tmp_path, "c", "b"))]
    marker = _MarkLogged(tmp_path, "squaring")
    parallel.log.addHandler(marker)
    try:
        found = parallel.each(_after, ordered, jobs=3, setup=_ten, doing="squaring")
    finally:
        parallel.log.removeHandler(marker)
    assert found == ["10: a", "10: b", "10: c"]
    assert "squaring c (3 of 3 done)" not in caplog.text  # logged as each finishes
    assert "squaring a (3 of 3 done)" in caplog.text
    # One process: the context given, each logged before it starts.
    items = [("a", 0.4), ("b", 0.0), ("c", 0.1)]
    found = parallel.each(_slow_square, items, jobs=1, setup=_ten, doing="squaring", local=2)
    assert found == ["2: 0.4", "2: 0.0", "2: 0.1"]
    assert re.search(r"squaring b \(2 of 3, ETA \d\d:\d\d\)", caplog.text)
    # A finishing time once one item is done, from the pace so far (none on "3 of 3 done").
    assert "squaring a (1 of 3)" in caplog.text and "squaring c (3 of 3, ETA" in caplog.text


def test_a_worker_error_is_raised_here_naming_the_destination() -> None:
    items = [(f"place-{i}", i) for i in range(1, 6)]
    with pytest.raises(ValueError, match="no 2") as raised:
        parallel.each(_fails_on_two, items, jobs=2, setup=_ten, doing="scoring")
    notes = " ".join(raised.value.__notes__)
    assert "while scoring place-2" in notes
    assert "--jobs 1" in notes


def test_a_missing_run_file_stops_the_rebuild_with_its_error(tmp_path: Path) -> None:
    out = _demo_run(tmp_path)
    (out / "downtown" / "walk-broach-2016" / "route_shares.parquet").unlink()
    with pytest.raises(FileNotFoundError) as raised:
        cli.main(["report", "--jobs", "2", "--out", str(out)])
    assert "while scoring downtown" in " ".join(raised.value.__notes__)


def test_the_saved_figures_are_reused_with_several_jobs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _demo_run(tmp_path)
    sent: list[tuple[str, list[str]]] = []
    real = parallel.each

    def each(work: Any, items: Any, **kwargs: Any) -> Any:
        sent.append((kwargs["doing"], [name for name, _ in items]))
        return real(work, items, **kwargs)

    monkeypatch.setattr(parallel, "each", each)
    cli.main(["report", "--site", "--jobs", "2", "--out", str(out)])
    first = _written(out)
    assert sent == [
        # Scored in a process of its own (report/fill.py), which saved the lists.
        ("drawing the map of", ["school", "downtown"]),
        ("drawing the map of", []),  # the site's maps: saved a moment ago
    ]
    sent.clear()
    cli.main(["report", "--site", "--jobs", "2", "--out", str(out)])
    # Nothing scored or worked out again: every destination's page data read back.
    assert sent == [("drawing the map of", []), ("drawing the map of", [])]
    assert _written(out) == first
