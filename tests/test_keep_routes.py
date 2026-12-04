"""A run keeps a finished run's routes when nothing that affects them has changed."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import geopandas as gpd
import pytest
import yaml

from tests.test_crash_forecast import _study
from walkbike_routes import __main__ as cli
from walkbike_routes import config, demo, layers
from walkbike_routes import study as study_runs


@pytest.fixture
def worked(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Each time the routes are worked out, in order."""
    calls: list[str] = []
    real = study_runs.analyze

    def watched(*args: Any, **kwargs: Any) -> Any:
        calls.append("routes")
        return real(*args, **kwargs)

    monkeypatch.setattr(study_runs, "analyze", watched)
    return calls


def _manifest(out: Path) -> dict[str, Any]:
    found: dict[str, Any] = json.loads((out / "manifest.json").read_text())
    return found


def _change(path: Path, **settings: Any) -> None:
    raw = yaml.safe_load(path.read_text())
    path.write_text(yaml.safe_dump({**raw, **settings}))


def test_the_same_study_run_again_keeps_its_routes(worked: list[str], tmp_path: Path) -> None:
    path, out = _study(tmp_path, forecast=False), tmp_path / "out"
    cli.build(config.load(path), out)
    first = _manifest(out)
    assert worked == ["routes"] and "routes_from" not in first
    cli.build(config.load(path), out)
    again = _manifest(out)
    assert worked == ["routes"]  # not worked out a second time
    assert again["files"] == first["files"]
    assert again["routes_from"]["written"] == first["written"]
    # Kept a second time, the routes are still said to be the first run's.
    cli.build(config.load(path), out)
    assert worked == ["routes"]
    assert _manifest(out)["routes_from"] == again["routes_from"]


def test_what_is_only_drawn_can_change_without_working_the_routes_out_again(
    worked: list[str], tmp_path: Path
) -> None:
    path, out = _study(tmp_path, forecast=False), tmp_path / "out"
    cli.build(config.load(path), out)
    first = _manifest(out)
    assert "crash_forecast.parquet" not in first["files"]
    # A crash layer, the site settings and the view the map opens on.
    path = _study(tmp_path, forecast=True)
    _change(path, site={"publish": True, "city": "Demo", "crash_layers": True})
    cli.build(config.load(path), out)
    second = _manifest(out)
    assert worked == ["routes"]
    assert (out / "crash_forecast.parquet").is_file()
    assert "crash_forecast.parquet" in second["files"]
    assert second["settings"]["site"]["crash_layers"] is True
    routes = {k: v for k, v in first["files"].items() if "/" in k or k == "summary.csv"}
    assert routes and all(second["files"][k] == v for k, v in routes.items())
    # And the layer goes when the study no longer names it.
    (tmp_path / "study.local.yaml").unlink()
    cli.build(config.load(path), out)
    assert worked == ["routes"]
    assert not (out / "crash_forecast.parquet").exists()
    assert "crash_forecast.parquet" not in _manifest(out)["files"]


def _shorter_limit(path: Path, out: Path) -> None:
    raw = yaml.safe_load(path.read_text())
    _change(path, time_caps_min={"walk": raw["time_caps_min"]["walk"] - 1})


def _older_version(path: Path, out: Path) -> None:
    manifest = _manifest(out)
    manifest["run_format"] -= 1
    (out / "manifest.json").write_text(json.dumps(manifest))


def _other_streets(path: Path, out: Path) -> None:
    manifest = _manifest(out)
    manifest["files"]["links.parquet"] = "0" * 64
    (out / "manifest.json").write_text(json.dumps(manifest))


def _lost_file(path: Path, out: Path) -> None:
    name = next(k for k in _manifest(out)["files"] if k.endswith("flows.parquet"))
    (out / name).unlink()


def _edited_file(path: Path, out: Path) -> None:
    (out / "summary.csv").write_text((out / "summary.csv").read_text() + "\n")


def _other_rules(path: Path, out: Path) -> None:
    manifest = _manifest(out)
    manifest["exposure"] = {**manifest["exposure"], "made_up_rule": 1}
    (out / "manifest.json").write_text(json.dumps(manifest))


def _broken_manifest(path: Path, out: Path) -> None:
    (out / "manifest.json").write_text("{")


@pytest.mark.parametrize(
    ("change", "why"),
    [
        (_shorter_limit, "the setting time_"),
        (_older_version, "made by an older version"),
        (_other_streets, "links.parquet changed"),
        (_lost_file, "is missing or was changed"),
        (_edited_file, "summary.csv is missing or was changed"),
        (_other_rules, "the rules for the priority lists changed"),
        (_broken_manifest, ""),
    ],
)
def test_anything_the_routes_depend_on_works_them_out_again(
    change: Any, why: str, worked: list[str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path, out = _study(tmp_path, forecast=False), tmp_path / "out"
    cli.build(config.load(path), out)
    change(path, out)
    with caplog.at_level("INFO"):
        cli.build(config.load(path), out)
    assert worked == ["routes", "routes"]
    assert "routes_from" not in _manifest(out)
    assert why in caplog.text


def test_routes_kept_from_another_version_are_said_to_be(
    worked: list[str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path, out = _study(tmp_path, forecast=False), tmp_path / "out"
    cli.build(config.load(path), out)
    with caplog.at_level("INFO"):
        cli.build(config.load(path), out)
    assert "they were worked out by version" not in caplog.text  # the same version
    manifest = _manifest(out)
    manifest["routes_from"]["version"] = "0.0.1"
    (out / "manifest.json").write_text(json.dumps(manifest))
    with caplog.at_level("INFO"):
        cli.build(config.load(path), out)
    assert worked == ["routes"]
    assert "they were worked out by version 0.0.1" in caplog.text
    assert "--rerun" in caplog.text
    assert _manifest(out)["routes_from"]["version"] == "0.0.1"


def _served(path: Path, area: Path, metres: float) -> config.Study:
    """The study with the school taking homes only from within ``metres`` of it."""
    school = demo.build().destinations.set_index("destination_id").geometry["school"]
    gpd.GeoSeries([school.buffer(metres)], crs=demo.CRS).to_crs(4326).to_file(area)
    study = config.load(path)
    served = tuple(dataclasses.replace(d, serves=area) for d in study.destinations)
    return dataclasses.replace(study, destinations=served)


def test_a_named_file_edited_in_place_works_the_routes_out_again(
    worked: list[str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # Review KR-1: the area a destination serves decides whose homes count, and
    # the settings hold only the file's name; no layer changes when it is edited.
    path, out, area = _study(tmp_path, forecast=False), tmp_path / "out", tmp_path / "a.geojson"
    cli.build(_served(path, area, 700), out)
    first = _manifest(out)
    cli.build(_served(path, area, 700), out)  # written again with the same contents
    assert worked == ["routes"]
    with caplog.at_level("INFO"):
        cli.build(_served(path, area, 300), out)
    assert worked == ["routes", "routes"]
    assert "the area destination 'school' takes its homes from changed" in caplog.text
    second = _manifest(out)
    assert "routes_from" not in second
    layers = [f"{name}.parquet" for name in cli.LAYERS]
    assert all(second["files"][name] == first["files"][name] for name in layers)
    assert second["files"]["summary.csv"] != first["files"]["summary.csv"]
    # As a run into an empty folder writes it.
    fresh = tmp_path / "fresh"
    cli.build(_served(path, area, 300), fresh)
    assert _manifest(fresh)["files"]["summary.csv"] == second["files"]["summary.csv"]


@pytest.fixture
def real_town(monkeypatch: pytest.MonkeyPatch) -> None:
    """A study of a real area gets the demo town's layers, with nothing downloaded.

    The demo town itself takes no outline, and a run of it writes none.
    """
    monkeypatch.setattr(layers, "build", lambda study, cache: demo.build())


def _outlined(path: Path, area: Path, metres: float | None, *, limits: bool) -> config.Study:
    """A study of a real area, with an outline of ``metres`` round the school on its map."""
    study = config.load(path)
    study = dataclasses.replace(
        study, synthetic=False, area=dataclasses.replace(study.area, source="destinations")
    )
    if metres is None:
        return study
    school = demo.build().destinations.set_index("destination_id").geometry["school"]
    gpd.GeoSeries([school.buffer(metres)], crs=demo.CRS).to_crs(4326).to_file(area)
    drawn = config.Outline(file=area, limits=limits)
    outlined = tuple(dataclasses.replace(d, outline=drawn) for d in study.destinations)
    return dataclasses.replace(study, destinations=outlined)


@pytest.mark.usefixtures("real_town")
def test_an_outline_that_is_only_drawn_can_change_without_working_the_routes_out_again(
    worked: list[str], tmp_path: Path
) -> None:
    # Review KR-2: with limits false an outline is drawn and nothing more, so
    # adding one, editing its file in place and removing it keep the routes.
    path, out, area = _study(tmp_path, forecast=False), tmp_path / "out", tmp_path / "a.geojson"
    cli.build(_outlined(path, area, None, limits=False), out)
    first = _manifest(out)
    assert "outlines.parquet" not in first["files"]
    cli.build(_outlined(path, area, 700, limits=False), out)  # added
    added = _manifest(out)
    assert worked == ["routes"]
    cli.build(_outlined(path, area, 300, limits=False), out)  # edited in place
    edited = _manifest(out)
    assert worked == ["routes"]
    # The map's layer and the record of the file follow the study ...
    assert added["files"]["outlines.parquet"] != edited["files"]["outlines.parquet"]
    where = "destination 'school' outline"
    assert added["inputs"][where]["sha256"] != edited["inputs"][where]["sha256"]
    # ... and the routes are still the first run's.
    assert edited["routes_from"]["written"] == first["written"]
    assert edited["files"]["summary.csv"] == first["files"]["summary.csv"]
    cli.build(_outlined(path, area, None, limits=False), out)  # removed
    assert worked == ["routes"]
    assert not (out / "outlines.parquet").exists()
    assert _manifest(out)["routes_from"]["written"] == first["written"]


@pytest.mark.usefixtures("real_town")
def test_an_outline_that_limits_homes_works_the_routes_out_again(
    worked: list[str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path, out, area = _study(tmp_path, forecast=False), tmp_path / "out", tmp_path / "a.geojson"
    cli.build(_outlined(path, area, 700, limits=False), out)
    with caplog.at_level("INFO"):
        cli.build(_outlined(path, area, 700, limits=True), out)  # now it limits
    assert worked == ["routes", "routes"]
    assert "the setting destinations changed" in caplog.text
    caplog.clear()
    with caplog.at_level("INFO"):
        cli.build(_outlined(path, area, 300, limits=True), out)  # edited in place
    assert worked == ["routes", "routes", "routes"]
    assert "the area destination 'school' takes its homes from changed" in caplog.text
    fresh = tmp_path / "fresh"
    cli.build(_outlined(path, area, 300, limits=True), fresh)
    assert _manifest(fresh)["files"]["summary.csv"] == _manifest(out)["files"]["summary.csv"]


def _zones(folder: Path, first: str, second: str) -> Path:
    """A shapefile of two areas round the school, 700 m and 300 m, named in its ``zone``."""
    school = demo.build().destinations.set_index("destination_id").geometry["school"]
    folder.mkdir(exist_ok=True)
    zones = gpd.GeoDataFrame(
        {"zone": [first, second]},
        geometry=[school.buffer(700), school.buffer(300)],
        crs=demo.CRS,
    )
    zones.to_crs(4326).to_file(folder / "zones.shp")
    return folder / "zones.shp"


def _zoned(path: Path, shapes: Path, *, limits: bool) -> config.Study:
    """A study of a real area whose school's outline is the zone named "ours"."""
    study = _outlined(path, shapes, None, limits=limits)
    drawn = config.Outline(file=shapes, limits=limits, where={"zone": ("ours",)})
    outlined = tuple(dataclasses.replace(d, outline=drawn) for d in study.destinations)
    return dataclasses.replace(study, destinations=outlined)


def _rename_zones(shapes: Path, tmp_path: Path) -> None:
    """Swap the two zones' names in the attribute table, leaving the shapes' file as it is."""
    before = hashlib.sha256(shapes.read_bytes()).hexdigest()
    other = _zones(tmp_path / "swapped", "theirs", "ours")
    shutil.copy(other.with_suffix(".dbf"), shapes.with_suffix(".dbf"))
    assert hashlib.sha256(shapes.read_bytes()).hexdigest() == before


@pytest.mark.usefixtures("real_town")
def test_an_area_changed_outside_the_named_file_works_the_routes_out_again(
    worked: list[str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # Review KR-3: a shapefile keeps its attributes beside the file the config
    # names, so the zone a ``where`` picks can change while zones.shp does not.
    path, out = _study(tmp_path, forecast=False), tmp_path / "out"
    shapes = _zones(tmp_path / "zones", "ours", "theirs")
    cli.build(_zoned(path, shapes, limits=True), out)
    first = _manifest(out)
    cli.build(_zoned(path, shapes, limits=True), out)  # nothing changed
    assert worked == ["routes"]
    _rename_zones(shapes, tmp_path)
    with caplog.at_level("INFO"):
        cli.build(_zoned(path, shapes, limits=True), out)
    assert worked == ["routes", "routes"]
    assert "the area destination 'school' takes its homes from changed" in caplog.text
    second = _manifest(out)
    where = "destination 'school' outline"
    assert second["inputs"][where] == first["inputs"][where]  # the named file is as it was
    assert second["areas"]["school"] != first["areas"]["school"]
    assert second["files"]["summary.csv"] != first["files"]["summary.csv"]
    fresh = tmp_path / "fresh"
    cli.build(_zoned(path, shapes, limits=True), fresh)
    assert _manifest(fresh)["files"]["summary.csv"] == second["files"]["summary.csv"]


@pytest.mark.usefixtures("real_town")
def test_an_outline_only_drawn_changed_outside_the_named_file_keeps_the_routes(
    worked: list[str], tmp_path: Path
) -> None:
    path, out = _study(tmp_path, forecast=False), tmp_path / "out"
    shapes = _zones(tmp_path / "zones", "ours", "theirs")
    cli.build(_zoned(path, shapes, limits=False), out)
    first = _manifest(out)
    assert first["areas"] == {}
    _rename_zones(shapes, tmp_path)
    cli.build(_zoned(path, shapes, limits=False), out)
    assert worked == ["routes"]
    second = _manifest(out)
    assert second["files"]["outlines.parquet"] != first["files"]["outlines.parquet"]
    assert second["routes_from"]["written"] == first["written"]


def test_a_run_that_recorded_no_areas_is_not_trusted_for_one(
    worked: list[str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # A run made before areas were recorded: its routes cannot be shown to match.
    path, out, area = _study(tmp_path, forecast=False), tmp_path / "out", tmp_path / "a.geojson"
    cli.build(_served(path, area, 700), out)
    manifest = _manifest(out)
    del manifest["areas"]
    (out / "manifest.json").write_text(json.dumps(manifest))
    with caplog.at_level("INFO"):
        cli.build(_served(path, area, 700), out)
    assert worked == ["routes", "routes"]
    assert "does not record the areas" in caplog.text


def test_a_run_that_recorded_no_areas_is_kept_when_there_are_none(
    worked: list[str], tmp_path: Path
) -> None:
    path, out = _study(tmp_path, forecast=False), tmp_path / "out"
    cli.build(config.load(path), out)
    manifest = _manifest(out)
    del manifest["areas"]
    (out / "manifest.json").write_text(json.dumps(manifest))
    cli.build(config.load(path), out)
    assert worked == ["routes"]


def test_rerun_works_the_routes_out_again(worked: list[str], tmp_path: Path) -> None:
    path, out = _study(tmp_path, forecast=False), tmp_path / "out"
    cli.build(config.load(path), out)
    cli.build(config.load(path), out, rerun=True)
    assert worked == ["routes", "routes"]
    assert "routes_from" not in _manifest(out)
