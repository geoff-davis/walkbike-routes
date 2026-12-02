"""Another model's crash forecast, drawn as a map layer from the private config."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import geopandas as gpd
import pytest
import yaml
from shapely.geometry import Point, box

from walkbike_routes import __main__ as cli
from walkbike_routes import config, demo, layers
from walkbike_routes.report import map as report
from walkbike_routes.report.site_export import export_site

DEMO = Path(__file__).resolve().parents[1] / "config" / "demo.yaml"


def _forecast(path: Path) -> None:
    """Made-up corners: two in the demo town, one far outside, one with no forecast."""
    nodes = demo.build().nodes
    xs, ys = nodes.geometry.x, nodes.geometry.y
    inside = nodes.geometry.within(nodes.union_all().envelope.buffer(-100))  # off the edge
    xs, ys = xs[inside], ys[inside]
    a, b = Point(xs.iloc[0], ys.iloc[0]), Point(xs.iloc[-1], ys.iloc[-1])
    made = gpd.GeoDataFrame(
        {
            "rank": [2, 1, 3, 4],
            "streets": ["Made-up St & Other St", "Made-up Ave & Side St", "Far Rd", "Blank Ln"],
            "expected_bike_crashes": [0.4, 1.6, 9.0, None],
            "observed_bike_crashes": [0, 2, 5, 1],
        },
        geometry=[a, b, Point(a.x + 50_000, a.y), a],
        crs=nodes.crs,
    ).to_crs(4326)
    made.to_file(path, driver="GeoJSON")


def _study(folder: Path, *, forecast: bool) -> Path:
    raw = yaml.safe_load(DEMO.read_text())
    raw["destinations"] = [d for d in raw["destinations"] if d["id"] == "school"]
    raw["modes"] = ["walk"]
    raw["presets"] = {"walk": [raw["presets"]["walk"][0]]}
    raw["time_caps_min"] = {"walk": raw["time_caps_min"]["walk"]}
    path = folder / "study.yaml"
    path.write_text(yaml.safe_dump(raw))
    if forecast:
        _forecast(folder / "forecast.geojson")
        (folder / "study.local.yaml").write_text("crash_forecast: forecast.geojson\n")
    return path


def _crash(page: str) -> list[list[Any]]:
    found = re.search(r"const D=(\{.*?\});const CREDITS=", page, re.S)
    assert found
    data: dict[str, Any] = json.loads(found.group(1))
    return list(data["crash"])


def test_the_forecast_is_drawn_on_each_map_and_only_inside_the_streets(tmp_path: Path) -> None:
    study = config.load(_study(tmp_path, forecast=True))
    assert study.crash_forecast == tmp_path / "forecast.geojson"
    out = tmp_path / "out"
    cli.build(study, out)
    assert "crash_forecast.parquet" in json.loads((out / "manifest.json").read_text())["files"]
    report.build_maps(out)
    points = _crash((out / "school" / "map.html").read_text())
    # Most expected first; the far corner and the one without a forecast are left out.
    assert [(p[2], p[3], p[4], p[5]) for p in points] == [
        (1, 1.6, 2, "Made-up Ave & Side St"),
        (2, 0.4, 0, "Made-up St & Other St"),
    ]
    assert 'id="showcrash"> Crash forecast' in (out / "school" / "map.html").read_text()


def test_without_a_forecast_the_layer_is_empty_and_an_old_file_is_removed(tmp_path: Path) -> None:
    out = tmp_path / "out"
    cli.build(config.load(_study(tmp_path, forecast=True)), out)
    (tmp_path / "study.local.yaml").unlink()
    study = config.load(tmp_path / "study.yaml")
    assert study.crash_forecast is None
    cli.build(study, out)
    assert not (out / "crash_forecast.parquet").exists()
    report.build_maps(out)
    assert _crash((out / "school" / "map.html").read_text()) == []


def test_a_forecast_without_its_columns_or_coordinates_is_refused(tmp_path: Path) -> None:
    study = replace(config.load(DEMO), crash_forecast=tmp_path / "f.geojson")
    area = box(-1e9, -1e9, 1e9, 1e9)
    gpd.GeoDataFrame({"rank": [1]}, geometry=[Point(0, 0)], crs=4326).to_file(
        tmp_path / "f.geojson", driver="GeoJSON"
    )
    with pytest.raises(config.ConfigError, match="no expected_bike_crashes column"):
        layers.crash_forecast(study, "EPSG:32610", area)


def test_the_main_config_may_not_name_a_crash_forecast(tmp_path: Path) -> None:
    """Only the private file may: a forecast in the main config is refused, not ignored."""
    raw = yaml.safe_load(DEMO.read_text())
    with pytest.raises(config.ConfigError, match="unknown setting 'crash_forecast'"):
        config.parse({**raw, "crash_forecast": "forecast.geojson"}, base=DEMO.parent)
    path = tmp_path / "study.yaml"
    path.write_text(yaml.safe_dump({**raw, "crash_forecast": "forecast.geojson"}))
    for local in (True, False):
        with pytest.raises(config.ConfigError, match="unknown setting 'crash_forecast'"):
            config.load(path, local=local)


def test_a_missing_forecast_file_is_refused_when_the_config_loads(tmp_path: Path) -> None:
    """A moved or misspelt forecast stops the run at once, naming the file."""
    study = _study(tmp_path, forecast=True)
    (tmp_path / "forecast.geojson").unlink()
    with pytest.raises(config.ConfigError, match=r"crash_forecast: .*forecast\.geojson not found"):
        config.load(study, local=True)
    assert config.load(study, local=False).crash_forecast is None


def test_the_forecast_years_reach_the_map(tmp_path: Path) -> None:
    path = _study(tmp_path, forecast=True)
    private = "crash_forecast:\n  file: forecast.geojson\n  years: [2014, 2026]\n"
    (tmp_path / "study.local.yaml").write_text(private)
    study = config.load(path)
    assert study.crash_forecast_years == (2014, 2026)
    out = tmp_path / "out"
    cli.build(study, out)
    report.build_maps(out)
    found = re.search(
        r"const D=(\{.*?\});const CREDITS=", (out / "school" / "map.html").read_text(), re.S
    )
    assert found and json.loads(found.group(1))["crashYears"] == [2014, 2026]
    # Without years the map says only "expected", with no time frame.
    (tmp_path / "study.local.yaml").write_text("crash_forecast: forecast.geojson\n")
    cli.build(config.load(path), out)
    report.build_maps(out)
    found = re.search(
        r"const D=(\{.*?\});const CREDITS=", (out / "school" / "map.html").read_text(), re.S
    )
    assert found and json.loads(found.group(1))["crashYears"] is None


@pytest.mark.parametrize(
    ("private", "message"),
    [
        ("crash_forecast:\n  years: [2014, 2026]\n", "needs file"),
        ("crash_forecast:\n  file: forecast.geojson\n  years: [2026, 2014]\n", "years should be"),
        ("crash_forecast:\n  file: forecast.geojson\n  years: 2014\n", "years should be"),
        ("crash_forecast:\n  file: forecast.geojson\n  span: 13\n", "'span'"),
        ("crash_forecast:\n  file: gone.geojson\n", r"crash_forecast\.file: .*gone"),
    ],
)
def test_a_forecast_setting_is_checked_when_the_config_loads(
    tmp_path: Path, private: str, message: str
) -> None:
    path = _study(tmp_path, forecast=True)
    (tmp_path / "study.local.yaml").write_text(private)
    with pytest.raises(config.ConfigError, match=message):
        config.load(path)


def test_the_main_config_may_not_name_forecast_years() -> None:
    raw = yaml.safe_load(DEMO.read_text())
    with pytest.raises(config.ConfigError, match="unknown setting 'crash_forecast_years'"):
        config.parse({**raw, "crash_forecast_years": [2014, 2026]}, base=DEMO.parent)


def test_a_site_export_leaves_the_crash_layers_out(tmp_path: Path) -> None:
    path = _study(tmp_path, forecast=True)
    raw = yaml.safe_load(path.read_text())
    raw["site"] = {"publish": True}
    path.write_text(yaml.safe_dump(raw))
    out = tmp_path / "out"
    cli.build(config.load(path), out)
    report.build_maps(out)
    assert _crash((out / "school" / "map.html").read_text())  # the private map draws it
    export_site(out)
    pages = sorted((out / "site").glob("*.html"))
    assert "school.html" in [p.name for p in pages]
    for page in pages:  # the joint map and each destination's
        published = page.read_text()
        assert _crash(published) == []
        assert '"crashes":[]' in published and '"crashYears":null' in published
