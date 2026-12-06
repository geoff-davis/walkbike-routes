"""Police-recorded bike crashes: read from SWITRS-layout files, drawn on the maps only."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import pytest
import yaml
from shapely.geometry import LineString, Point, box

from walkbike_routes import __main__ as cli
from walkbike_routes import config, demo, layers, switrs
from walkbike_routes.report import map as report
from walkbike_routes.report import text as words
from walkbike_routes.report.site_export import ExportError, export_site

DEMO = Path(__file__).resolve().parents[1] / "config" / "demo.yaml"


def _crashes(points: list[Point], crs: Any) -> gpd.GeoDataFrame:
    """Made-up crash rows in the SWITRS layout: four bike crashes and one car-only."""
    return gpd.GeoDataFrame(
        {
            "CASE_ID": ["1", "2", "3", "4", "5"],
            "ACCIDENT_YEAR": ["2019", "2021", "2023", "2020", "2022"],
            "COLLISION_SEVERITY": ["4", "2", "1", "3", "4"],
            "BICYCLE_ACCIDENT": ["Y", "Y", "Y", "Y", None],
        },
        geometry=points,
        crs=crs,
    )


def _parties() -> pd.DataFrame:
    """Riders (type 4) and drivers (type 1); crash 2 has two riders, crash 4 an unknown age."""
    return pd.DataFrame(
        {
            "CASE_ID": ["1", "1", "2", "2", "2", "4"],
            "PARTY_TYPE": ["4", "1", "4", "4", "1", "4"],
            "PARTY_AGE": ["34", "9", "15", "11", "50", "998"],
        }
    )


def test_bike_crashes_keep_year_severity_and_the_youngest_rider(tmp_path: Path) -> None:
    _crashes([Point(i, i) for i in range(5)], 4326).to_parquet(tmp_path / "c.parquet")
    _parties().to_parquet(tmp_path / "p.parquet")
    read = switrs.bike_crashes(tmp_path / "c.parquet", tmp_path / "p.parquet")
    # The car-only crash is left out, and the worst come last, to be drawn on top.
    assert read[["year", "severity", "rider"]].values.tolist() == [
        [2019, "complaint of pain", "adult"],  # the driver's age 9 is not the rider's
        [2020, "other visible injury", "age not recorded"],  # 998: not stated
        [2021, "severe injury", "child (under 13)"],  # riders of 15 and 11: the youngest
        [2023, "killed", "age not recorded"],  # no parties row
    ]
    assert switrs.bike_crashes(tmp_path / "c.parquet").rider.eq("age not recorded").all()


def test_a_tims_csv_gives_its_points_and_skips_crashes_without_one(tmp_path: Path) -> None:
    table = pd.DataFrame(_crashes([Point(0, 0)] * 5, 4326).drop(columns="geometry"))
    table["POINT_X"] = ["-122.1", "-122.2", "0", "", "-122.3"]
    table["POINT_Y"] = ["37.3", "37.4", "0", "", "37.5"]
    table.to_csv(tmp_path / "c.csv", index=False)
    read = switrs.bike_crashes(tmp_path / "c.csv")
    assert read.crs == "EPSG:4326"
    assert sorted(zip(read.geometry.x, read.geometry.y, strict=True)) == [
        (-122.2, 37.4),
        (-122.1, 37.3),
    ]


def test_crash_files_without_their_columns_are_refused(tmp_path: Path) -> None:
    crashes = _crashes([Point(0, 0)] * 5, 4326)
    crashes.drop(columns="BICYCLE_ACCIDENT").to_parquet(tmp_path / "c.parquet")
    with pytest.raises(config.ConfigError, match="no BICYCLE_ACCIDENT column"):
        switrs.bike_crashes(tmp_path / "c.parquet")
    pd.DataFrame(crashes.drop(columns="geometry")).to_csv(tmp_path / "c.csv", index=False)
    with pytest.raises(config.ConfigError, match=r"no points \(POINT_X and POINT_Y\)"):
        switrs.bike_crashes(tmp_path / "c.csv")
    crashes.to_parquet(tmp_path / "ok.parquet")
    _parties().drop(columns="PARTY_AGE").to_parquet(tmp_path / "p.parquet")
    with pytest.raises(config.ConfigError, match="no PARTY_AGE column"):
        switrs.bike_crashes(tmp_path / "ok.parquet", tmp_path / "p.parquet")


def test_a_source_with_no_bike_crashes_gives_an_empty_layer(tmp_path: Path) -> None:
    crashes = _crashes([Point(i, i) for i in range(5)], 4326)
    cars = crashes.assign(BICYCLE_ACCIDENT=None)
    for name, table in [("empty", crashes.iloc[0:0]), ("cars", cars)]:
        table.to_parquet(tmp_path / f"{name}.parquet")
        read = switrs.bike_crashes(tmp_path / f"{name}.parquet", None)
        assert read.empty and list(read.columns) == switrs.COLUMNS and read.crs == "EPSG:4326"
    unplaced = pd.DataFrame(crashes.drop(columns="geometry")).assign(POINT_X="0", POINT_Y="")
    unplaced.to_csv(tmp_path / "c.csv", index=False)
    read = switrs.bike_crashes(tmp_path / "c.csv")
    assert read.empty and list(read.columns) == switrs.COLUMNS
    # And an empty layer draws nothing: the run removes the file, the map hides the toggle.
    study = replace(config.load(DEMO), recorded_crashes=tmp_path / "cars.parquet")
    assert layers.recorded_crashes(study, "EPSG:32610", box(-1e9, -1e9, 1e9, 1e9)).empty


def test_a_spatial_file_of_lines_is_refused(tmp_path: Path) -> None:
    crashes = _crashes([Point(i, i) for i in range(5)], 4326)
    crashes.geometry = [LineString([(i, i), (i + 1, i)]) for i in range(5)]
    crashes.to_parquet(tmp_path / "lines.parquet")
    with pytest.raises(
        config.ConfigError, match="holds LineString shapes; each crash must be a point"
    ):
        switrs.bike_crashes(tmp_path / "lines.parquet")


def _study(folder: Path, private: str | None) -> Path:
    raw = yaml.safe_load(DEMO.read_text())
    raw["destinations"] = [d for d in raw["destinations"] if d["id"] == "school"]
    raw["modes"] = ["walk"]
    raw["presets"] = {"walk": [raw["presets"]["walk"][0]]}
    raw["time_caps_min"] = {"walk": raw["time_caps_min"]["walk"]}
    path = folder / "study.yaml"
    path.write_text(yaml.safe_dump(raw))
    nodes = demo.build().nodes
    inside = nodes[nodes.geometry.within(nodes.union_all().envelope.buffer(-100))]
    xs, ys = inside.geometry.x, inside.geometry.y
    a, b = Point(xs.iloc[0], ys.iloc[0]), Point(xs.iloc[-1], ys.iloc[-1])
    far = Point(a.x + 50_000, a.y)
    _crashes([a, b, a, far, b], nodes.crs).to_crs(4326).to_parquet(folder / "crashes.parquet")
    _parties().to_csv(folder / "parties.csv", index=False)
    if private is not None:
        (folder / "study.local.yaml").write_text(private)
    return path


FILES = "recorded_crashes:\n  crashes: crashes.parquet\n  parties: parties.csv\n"


def _drawn(page: str) -> list[list[Any]]:
    found = re.search(r"const D=(\{.*?\});const CREDITS=", page, re.S)
    assert found
    data: dict[str, Any] = json.loads(found.group(1))
    return list(data["crashes"])


def test_recorded_crashes_are_drawn_on_each_map_and_only_inside_the_streets(
    tmp_path: Path,
) -> None:
    study = config.load(_study(tmp_path, FILES))
    assert study.recorded_crashes == tmp_path / "crashes.parquet"
    assert study.crash_parties == tmp_path / "parties.csv"
    out = tmp_path / "out"
    cli.build(study, out)
    assert "recorded_crashes.parquet" in json.loads((out / "manifest.json").read_text())["files"]
    report.build_maps(out)
    for page in [out / "school" / "map.html"]:  # one destination: no combined map
        text = page.read_text()
        # The far crash (2020) and the car-only one are left out. The two at
        # one point share a dot, worst first, and the worst place comes last.
        assert [row[2] for row in _drawn(text)] == [
            [[2021, "severe injury", "child (under 13)"]],
            [[2023, "killed", "age not recorded"], [2019, "complaint of pain", "adult"]],
        ]
        assert 'id="showcrashes"> <span class="full">Recorded bike crashes</span>' in text
        assert '<span class="short">Bike crashes</span>' in text  # as the site says it
        assert "yclist crash" not in text


def test_without_crash_records_the_layer_is_empty_and_an_old_file_is_removed(
    tmp_path: Path,
) -> None:
    out = tmp_path / "out"
    cli.build(config.load(_study(tmp_path, FILES)), out)
    (tmp_path / "study.local.yaml").unlink()
    study = config.load(tmp_path / "study.yaml")
    assert study.recorded_crashes is None
    cli.build(study, out)
    assert not (out / "recorded_crashes.parquet").exists()
    report.build_maps(out)
    assert _drawn((out / "school" / "map.html").read_text()) == []


@pytest.mark.parametrize(
    ("private", "message"),
    [
        ("recorded_crashes:\n  crashes: gone.parquet\n", r"recorded_crashes\.crashes: .*gone"),
        ("recorded_crashes:\n  crashes: crashes.parquet\n  parties: gone.csv\n", "parties: .*gone"),
        ("recorded_crashes:\n  parties: parties.csv\n", "recorded_crashes needs crashes"),
        ("recorded_crashes: {}\n", "recorded_crashes needs crashes"),
        ("recorded_crashes:\n", "recorded_crashes: expected a mapping"),
        ("recorded_crashes:\n  crashes: crashes.parquet\n  victims: v.csv\n", "'victims'"),
    ],
)
def test_the_private_file_is_checked_when_the_config_loads(
    tmp_path: Path, private: str, message: str
) -> None:
    path = _study(tmp_path, private)
    with pytest.raises(config.ConfigError, match=message):
        config.load(path, local=True)
    assert config.load(path, local=False).recorded_crashes is None


@pytest.mark.parametrize("key", ["recorded_crashes", "crash_parties"])
def test_the_main_config_may_not_name_crash_records(key: str) -> None:
    raw = yaml.safe_load(DEMO.read_text())
    with pytest.raises(config.ConfigError, match=f"unknown setting '{key}'"):
        config.parse({**raw, key: "crashes.parquet"}, base=DEMO.parent)


def test_recorded_crashes_are_exported_only_when_the_study_allows_it(tmp_path: Path) -> None:
    path = _study(tmp_path, FILES)
    raw = yaml.safe_load(path.read_text())
    raw["site"] = {"publish": True, "crash_layers": True}
    path.write_text(yaml.safe_dump(raw))
    out = tmp_path / "out"
    cli.build(config.load(path), out)
    report.build_maps(out)
    drawn = _drawn((out / "school" / "map.html").read_text())
    assert len(drawn) == 2
    export_site(out)
    found = json.loads((out / "site" / "site.json").read_text())
    assert found["crash_layers"] == ["recorded"]
    # Its own credit, then whose records they are, each once.
    at = found["credits"].index(words.CRASH_CREDITS["recorded"])
    assert found["credits"][at + 1 : at + 3] == list(words.CRASH_RECORD_CREDITS)
    assert all(found["credits"].count(line) == 1 for line in words.CRASH_RECORD_CREDITS)
    assert _drawn((out / "site" / "school.html").read_text()) == drawn
    # The same run, exported by a study that does not allow it, and by one
    # finished before the setting existed.
    manifest = json.loads((out / "manifest.json").read_text())
    for site in ({"publish": True, "crash_layers": False}, {"publish": True}):
        manifest["settings"]["site"] = site
        (out / "manifest.json").write_text(json.dumps(manifest))
        export_site(out)
        found = json.loads((out / "site" / "site.json").read_text())
        assert found["crash_layers"] == []
        assert words.CRASH_CREDITS["recorded"] not in found["credits"]
        assert not set(words.CRASH_RECORD_CREDITS) & set(found["credits"])
        assert _drawn((out / "site" / "school.html").read_text()) == []
    # Allowing crash layers does not publish a study that is not for publishing.
    manifest["settings"]["site"] = {"publish": False, "crash_layers": True}
    (out / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ExportError, match="site.publish is not set"):
        export_site(out, crash_layers=True)


def test_recorded_crashes_are_drawn_only_near_the_destinations_own_areas(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Streets run 1,440 m east from x = 500,000. The school's outline is the
    # western 300 m: a crash 400 m east of it is within the margin, one 1,000 m
    # east is on the streets but not near the area.
    study = config.load(_study(tmp_path, FILES))
    west = box(500_000, 4_400_000, 500_300, 4_401_440)
    gpd.GeoDataFrame(geometry=[west], crs=demo.CRS).to_file(tmp_path / "west.geojson")
    outline = config.Outline(file=tmp_path / "west.geojson", name="West")
    limited = replace(study, destinations=(replace(study.destinations[0], outline=outline),))
    streets = box(500_000, 4_400_000, 501_440, 4_401_440)
    y = 4_400_700.0
    points = [Point(500_150, y), Point(500_700, y), Point(501_300, y)] + [Point(500_150, y)] * 2
    _crashes(points, demo.CRS).to_crs(4326).to_parquet(tmp_path / "crashes.parquet")
    near = cli.crash_area(limited, demo.CRS, streets)
    drawn = layers.recorded_crashes(limited, demo.CRS, near)
    assert sorted(drawn.year.tolist()) == [2019, 2020, 2021]  # 2023, 1,000 m out, is left out
    assert near.within(streets)  # never past the streets
    # With a destination that counts every home in reach, all the streets.
    assert cli.crash_area(study, demo.CRS, streets).equals(streets)
    # And a run draws within crash_area.
    monkeypatch.setattr(cli, "crash_area", lambda *_: box(0, 0, 1, 1))
    cli.build(study, tmp_path / "out")
    assert not (tmp_path / "out" / "recorded_crashes.parquet").exists()
