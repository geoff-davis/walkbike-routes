"""Another model's crash forecast, drawn as a map layer from the private config."""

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
from shapely.geometry import Point, box

from walkbike_routes import __main__ as cli
from walkbike_routes import config, demo, layers
from walkbike_routes.report import map as report
from walkbike_routes.report import text as words
from walkbike_routes.report.site_export import AS_PROVIDED, ExportError, export_site

DEMO = Path(__file__).resolve().parents[1] / "config" / "demo.yaml"


def _forecast(path: Path, *, marked: bool = False) -> None:
    """Made-up corners: two in the demo town, one far outside, one with no forecast.

    ``marked`` adds what a forecast's author may write for the corners with unusually
    many crashes: the mark, and what a corner like each would usually have.
    """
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
    if marked:  # the second corner in the town, and the far one
        made["background_bike_crashes"] = [0.5, 0.3, 1.0, 0.2]
        made["unusual"] = [False, True, True, False]
    made.to_file(path, driver="GeoJSON")


def _study(folder: Path, *, forecast: bool, marked: bool = False) -> Path:
    raw = yaml.safe_load(DEMO.read_text())
    raw["destinations"] = [d for d in raw["destinations"] if d["id"] == "school"]
    raw["modes"] = ["walk"]
    raw["presets"] = {"walk": [raw["presets"]["walk"][0]]}
    raw["time_caps_min"] = {"walk": raw["time_caps_min"]["walk"]}
    path = folder / "study.yaml"
    path.write_text(yaml.safe_dump(raw))
    if forecast:
        _forecast(folder / "forecast.geojson", marked=marked)
        (folder / "study.local.yaml").write_text("crash_forecast: forecast.geojson\n")
    return path


RECORDS = list(words.CRASH_RECORD_CREDITS)


def _credits(page: str) -> list[str]:
    found = re.search(r"const CREDITS=(\[.*?\]);const CREDIT_LINE=", page, re.S)
    assert found
    return list(json.loads(found.group(1)))


def _published(
    folder: Path, site: dict[str, Any], *args: str, marked: bool = False
) -> tuple[Path, dict[str, Any]]:
    """A demo run with a made-up forecast, exported: its folder and its site.json."""
    path = _study(folder, forecast=True, marked=marked)
    raw = yaml.safe_load(path.read_text())
    raw["site"] = site
    path.write_text(yaml.safe_dump(raw))
    out = folder / "out"
    cli.build(config.load(path), out)
    report.build_maps(out)
    cli.main(["site-export", "--out", str(out), *args])
    return out, json.loads((out / "site" / "site.json").read_text())


def _data(page: str) -> dict[str, Any]:
    found = re.search(r"const D=(\{.*?\});const CREDITS=", page, re.S)
    assert found
    data: dict[str, Any] = json.loads(found.group(1))
    return data


def _crash(page: str) -> list[list[Any]]:
    return list(_data(page)["crash"])


def _unusual(page: str) -> list[list[Any]]:
    return list(_data(page)["unusual"])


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
    assert (
        '<span id="showcrashname">Risky intersections</span>'
        in (out / "school" / "map.html").read_text()
    )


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
    out, found = _published(tmp_path, {"publish": True})
    private = (out / "school" / "map.html").read_text()
    assert _crash(private)  # the private map draws it, and credits it
    # Its own credit, then whose records the forecast is made from.
    assert _credits(private)[-3:] == [words.CRASH_CREDITS["forecast"], *RECORDS]
    assert "TIMS" in RECORDS[0] and "CCRS" in RECORDS[1]
    pages = sorted((out / "site").glob("*.html"))
    assert "school.html" in [p.name for p in pages]
    for page in pages:  # the joint map and each destination's
        published = page.read_text()
        assert _crash(published) == []
        assert '"crashes":[]' in published and '"crashYears":null' in published
        assert not any("rash" in line for line in _credits(published))
    assert found["crash_layers"] == []
    assert not any("rash" in line for line in found["credits"])


@pytest.mark.parametrize(
    ("site", "args"),
    [
        ({"publish": True, "crash_layers": True}, ()),
        ({"publish": True}, ("--crash-layers",)),  # a run finished before the setting
    ],
)
def test_a_study_that_allows_it_exports_its_crash_layers_with_their_credit(
    site: dict[str, Any], args: tuple[str, ...], tmp_path: Path
) -> None:
    out, found = _published(tmp_path, site, *args)
    drawn = _crash((out / "school" / "map.html").read_text())
    assert len(drawn) == 2
    credit = words.CRASH_CREDITS["forecast"]
    for page in sorted((out / "site").glob("*.html")):
        published = page.read_text()
        assert _crash(published) == drawn
        assert _credits(published)[-3:] == [credit, *RECORDS]
    # Only the layer the run has: no recorded crashes were given.
    assert found["crash_layers"] == ["forecast"]
    assert found["credits"][-4:] == [credit, *RECORDS, AS_PROVIDED]
    assert words.CRASH_CREDITS["recorded"] not in found["credits"]


def test_allowing_crash_layers_adds_none_to_a_run_without_them(tmp_path: Path) -> None:
    path = _study(tmp_path, forecast=False)
    raw = yaml.safe_load(path.read_text())
    raw["site"] = {"publish": True, "crash_layers": True}
    path.write_text(yaml.safe_dump(raw))
    study = config.load(path)
    assert study.site.crash_layers is True
    out = tmp_path / "out"
    cli.build(study, out)
    export_site(out)
    found = json.loads((out / "site" / "site.json").read_text())
    assert found["crash_layers"] == []
    assert not any("rash" in line for line in found["credits"])
    assert _crash((out / "site" / "map.html").read_text()) == []


def test_crash_layers_are_allowed_only_by_true_or_false(tmp_path: Path) -> None:
    path = _study(tmp_path, forecast=False)
    assert config.load(path).site.crash_layers is False
    raw = yaml.safe_load(path.read_text())
    raw["site"] = {"publish": True, "crash_layers": "yes"}
    path.write_text(yaml.safe_dump(raw))
    with pytest.raises(config.ConfigError, match="site.crash_layers: expected true or false"):
        config.load(path)


@pytest.mark.parametrize("value", ["false", "true", 1, 0, ["forecast"], None])
def test_a_manifest_setting_that_is_not_true_or_false_grants_nothing(
    value: Any, tmp_path: Path
) -> None:
    # Review CE-1: the export reads the run's manifest, not the checked config.
    path = _study(tmp_path, forecast=True)
    raw = yaml.safe_load(path.read_text())
    raw["site"] = {"publish": True}
    path.write_text(yaml.safe_dump(raw))
    out = tmp_path / "out"
    cli.build(config.load(path), out)
    manifest = json.loads((out / "manifest.json").read_text())
    manifest["settings"]["site"]["crash_layers"] = value
    (out / "manifest.json").write_text(json.dumps(manifest))
    for flag in (False, True):  # the flag does not excuse a manifest that cannot be read
        with pytest.raises(ExportError, match="site.crash_layers must be true or false"):
            export_site(out, crash_layers=flag)
    assert not (out / "site").exists()


@pytest.mark.parametrize("value", ["true", "false", 1, ["yes"]])
def test_a_manifest_publish_setting_that_is_not_true_publishes_nothing(
    value: Any, tmp_path: Path
) -> None:
    path = _study(tmp_path, forecast=False)
    out = tmp_path / "out"
    cli.build(config.load(path), out)
    manifest = json.loads((out / "manifest.json").read_text())
    manifest["settings"]["site"] = {"publish": value}
    (out / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ExportError, match="site.publish is not set"):
        export_site(out)
    assert not (out / "site").exists()


# The corners with unusually many crashes: the forecast's author marks them, and the
# maps draw the marked ones as their own layer.


def test_the_marked_corners_are_drawn_as_their_own_layer(tmp_path: Path) -> None:
    out = tmp_path / "out"
    cli.build(config.load(_study(tmp_path, forecast=True, marked=True)), out)
    report.build_maps(out)
    page = (out / "school" / "map.html").read_text()
    # Only the marked corner inside the streets: its crashes on record, what a corner
    # like it would usually have, and how far the forecast puts it above that.
    assert [p[2:] for p in _unusual(page)] == [[2, 0.3, 1.3, "Made-up Ave & Side St"]]
    assert len(_crash(page)) == 2  # the forecast layer still draws every corner
    assert '<span id="showunusualname">Stand-out intersections</span>' in page
    assert _data(page)["docs"]["unusual"] == words.UNUSUAL_DOC
    assert not any("corner" in c for c in _credits(page))  # worded as the map is (MW-01)
    assert _credits(page)[-4:] == [
        words.CRASH_CREDITS["forecast"],
        words.CRASH_CREDITS["unusual"],
        *RECORDS,
    ]


def test_a_map_names_the_crash_model_not_its_repository(tmp_path: Path) -> None:
    """A map's readers do not know what bike-safety-ca is: only link addresses hold the name."""
    out = tmp_path / "out"
    cli.build(config.load(_study(tmp_path, forecast=True, marked=True)), out)
    report.build_maps(out)
    page = (out / "school" / "map.html").read_text()
    assert words.FORECAST_DOC in page and words.UNUSUAL_DOC.startswith(words.FORECAST_DOC)
    assert "bike-safety-ca" not in page.replace(words.FORECAST_DOC, "")
    for layer in ("forecast", "unusual"):
        assert "the crash model on bikesafetyca.org" in words.CRASH_CREDITS[layer]
    # Each layer's pop-up and its note in the key say whose it is.
    assert page.count("Listed by the crash model, from police reports.") == 2
    assert "From the crash model on bikesafetyca.org, made from police-recorded crashes" in page
    assert "From the crash model on bikesafetyca.org, a separate model" in page
    assert "Another model's forecast of police-recorded" not in page


def test_a_forecast_without_the_mark_has_no_such_layer(tmp_path: Path) -> None:
    out = tmp_path / "out"
    cli.build(config.load(_study(tmp_path, forecast=True)), out)
    report.build_maps(out)
    page = (out / "school" / "map.html").read_text()
    assert _crash(page) and _unusual(page) == []
    assert words.CRASH_CREDITS["unusual"] not in _credits(page)


def test_a_run_from_before_the_mark_was_read_has_no_such_layer(tmp_path: Path) -> None:
    out = tmp_path / "out"
    cli.build(config.load(_study(tmp_path, forecast=True, marked=True)), out)
    kept = gpd.read_parquet(out / "crash_forecast.parquet")
    kept.drop(columns=["unusual", "background_bike_crashes"]).to_parquet(
        out / "crash_forecast.parquet"
    )
    report.build_maps(out)
    page = (out / "school" / "map.html").read_text()
    assert len(_crash(page)) == 2 and _unusual(page) == []


def _written(path: Path, rows: list[dict[str, Any]]) -> None:
    """A forecast written by hand, one corner per row at the same made-up point, so
    that no writer tidies the values before the reader sees them."""
    features = [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]}, "properties": r}
        for r in rows
    ]
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))


EVERYWHERE = box(-1e9, -1e9, 1e9, 1e9)


ABSENT: Any = ...  # a corner whose row has no ``unusual`` at all


@pytest.mark.parametrize(
    "marks",
    [
        # A true beside a false, a null and a row without the mark: a table read
        # from this file holds 1.0, 0.0 and missing values in the column.
        [("yes", True), ("no", False), ("no", None), ("no", ABSENT)],
        # A true beside a number: the table holds 1 for both.
        [("yes", True), ("no", 1), ("no", 0)],
        # Every kind together.
        [
            ("yes", True), ("yes", "true"), ("yes", " TRUE "), ("no", False), ("no", None),
            ("no", 1), ("no", 1.0), ("no", "yes"), ("no", "1"), ("no", ABSENT),
        ],
    ],
)  # fmt: skip
# The table's reader says so when a column mixes kinds; the marks come from the text.
@pytest.mark.filterwarnings("ignore:Could not parse column:UserWarning")
def test_only_a_true_marks_a_corner_whatever_the_other_corners_say(
    marks: list[tuple[str, Any]], tmp_path: Path
) -> None:
    study = replace(config.load(DEMO), crash_forecast=tmp_path / "f.geojson")
    rows = []
    for rank, (_, mark) in enumerate(marks, 1):
        row: dict[str, Any] = {"rank": rank, "expected_bike_crashes": 1.0}
        if mark is not ABSENT:
            row["unusual"] = mark
        rows.append(row)
    _written(tmp_path / "f.geojson", rows)
    read = layers.crash_forecast(study, "EPSG:32610", EVERYWHERE).sort_values("rank")
    assert read.unusual.tolist() == [want == "yes" for want, _ in marks]
    assert read.unusual.dtype == bool
    assert read.background_bike_crashes.isna().all()  # not given: no figure, not zero


def test_a_true_beside_a_corner_without_a_mark_reaches_the_map(tmp_path: Path) -> None:
    path = _study(tmp_path, forecast=True)
    made = json.loads((tmp_path / "forecast.geojson").read_text())
    inside = [f for f in made["features"] if f["properties"]["rank"] in (1, 2)]
    assert len(inside) == 2
    for feature in inside:
        feature["properties"]["background_bike_crashes"] = 0.3
    next(f for f in inside if f["properties"]["rank"] == 1)["properties"]["unusual"] = True
    made["features"] = inside  # the other corner says nothing about being unusual
    (tmp_path / "forecast.geojson").write_text(json.dumps(made))
    out = tmp_path / "out"
    cli.build(config.load(path), out)
    report.build_maps(out)
    page = (out / "school" / "map.html").read_text()
    assert len(_crash(page)) == 2
    assert [p[2:] for p in _unusual(page)] == [[2, 0.3, 1.3, "Made-up Ave & Side St"]]


def _table(path: Path, marks: Any) -> None:
    """A GeoPackage of made-up corners at one point, ranked in the order given."""
    ranks = list(range(1, len(marks) + 1))
    gpd.GeoDataFrame(
        {"rank": ranks, "expected_bike_crashes": [1.0] * len(marks), "unusual": marks},
        geometry=[Point(0, 0)] * len(marks),
        crs=4326,
    ).to_file(path, driver="GPKG")


def test_a_true_in_a_table_is_a_mark_beside_a_corner_with_none(tmp_path: Path) -> None:
    study = replace(config.load(DEMO), crash_forecast=tmp_path / "f.gpkg")
    _table(tmp_path / "f.gpkg", pd.array([True, False, None], dtype="boolean"))
    # The hazard: read as usual, the column is numbers, and a true is a 1.0.
    assert gpd.read_file(tmp_path / "f.gpkg").unusual.tolist()[:2] == [1.0, 0.0]
    read = layers.crash_forecast(study, "EPSG:32610", EVERYWHERE).sort_values("rank")
    assert read.unusual.tolist() == [True, False, False]


@pytest.mark.parametrize(
    ("marks", "want"),
    [
        ([True, False], [True, False]),  # a Boolean column with every value given
        ([1, 0], [False, False]),  # numbers are not marks
        ([1.0, None], [False, False]),
        (["true", "1"], [True, False]),
    ],
)
def test_a_table_marks_only_with_a_true(marks: list[Any], want: list[bool], tmp_path: Path) -> None:
    study = replace(config.load(DEMO), crash_forecast=tmp_path / "f.gpkg")
    _table(tmp_path / "f.gpkg", marks)
    read = layers.crash_forecast(study, "EPSG:32610", EVERYWHERE).sort_values("rank")
    assert read.unusual.tolist() == want


def test_a_true_in_a_table_beside_a_corner_with_none_reaches_the_map(tmp_path: Path) -> None:
    path = _study(tmp_path, forecast=True)
    made = gpd.read_file(tmp_path / "forecast.geojson").sort_values("rank")
    assert made["rank"].tolist() == [1, 2, 3, 4]
    made["background_bike_crashes"] = [0.3, 0.5, 1.0, 0.2]
    # The first corner in the town is marked, the second says nothing, the far one is not.
    made["unusual"] = pd.array([True, None, False, None], dtype="boolean")
    made.to_file(tmp_path / "forecast.gpkg", driver="GPKG")
    (tmp_path / "study.local.yaml").write_text("crash_forecast: forecast.gpkg\n")
    out = tmp_path / "out"
    cli.build(config.load(path), out)
    report.build_maps(out)
    page = (out / "school" / "map.html").read_text()
    assert len(_crash(page)) == 2  # the corners in the town are both still forecast
    assert [p[2:] for p in _unusual(page)] == [[2, 0.3, 1.3, "Made-up Ave & Side St"]]


def test_a_geojson_that_starts_with_a_byte_order_mark_keeps_its_marks(tmp_path: Path) -> None:
    study = replace(config.load(DEMO), crash_forecast=tmp_path / "f.geojson")
    rows: list[dict[str, Any]] = [
        {"rank": 1, "expected_bike_crashes": 1.0, "unusual": True},
        {"rank": 2, "expected_bike_crashes": 1.0, "unusual": 1},
        {"rank": 3, "expected_bike_crashes": 1.0},
    ]
    _written(tmp_path / "f.geojson", rows)
    text = (tmp_path / "f.geojson").read_bytes()
    (tmp_path / "f.geojson").write_bytes(b"\xef\xbb\xbf" + text)
    read = layers.crash_forecast(study, "EPSG:32610", EVERYWHERE).sort_values("rank")
    assert read.unusual.tolist() == [True, False, False]


def test_marks_that_are_not_this_tables_rows_are_passed_over(tmp_path: Path) -> None:
    # A file named as a GeoJSON that holds one feature per line: its text is not one
    # document, so the marks come from its column.
    study = replace(config.load(DEMO), crash_forecast=tmp_path / "f.geojson")
    lines = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [0, 0]},
            "properties": {"rank": rank, "expected_bike_crashes": 1.0, "unusual": mark},
        }
        for rank, mark in ((1, True), (2, None), (3, False))
    ]
    (tmp_path / "f.geojson").write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    read = layers.crash_forecast(study, "EPSG:32610", EVERYWHERE).sort_values("rank")
    assert read.unusual.tolist() == [True, False, False]


def test_the_usual_figure_reaches_the_page_as_it_was_given(tmp_path: Path) -> None:
    path = _study(tmp_path, forecast=True)
    made = json.loads((tmp_path / "forecast.geojson").read_text())
    inside = [f for f in made["features"] if f["properties"]["rank"] in (1, 2)]
    for feature, given in zip(inside, (0.0499, 0.049999999999999996), strict=True):
        feature["properties"].update(unusual=True, background_bike_crashes=given)
    made["features"] = inside
    (tmp_path / "forecast.geojson").write_text(json.dumps(made))
    out = tmp_path / "out"
    cli.build(config.load(path), out)
    report.build_maps(out)
    # Neither is rounded up to 0.05, where the page stops saying "fewer than 0.1".
    shown = sorted(float(p[3]) for p in _unusual((out / "school" / "map.html").read_text()))
    assert shown == [0.0499, 0.049999999999999996] and max(shown) < 0.05


def test_the_marked_corners_are_exported_only_when_the_study_allows_it(tmp_path: Path) -> None:
    (tmp_path / "kept").mkdir()
    out, found = _published(tmp_path / "kept", {"publish": True}, marked=True)
    assert _unusual((out / "school" / "map.html").read_text())
    for page in sorted((out / "site").glob("*.html")):
        assert '"unusual":[]' in page.read_text()
    assert found["crash_layers"] == []

    (tmp_path / "allowed").mkdir()
    out, found = _published(
        tmp_path / "allowed", {"publish": True, "crash_layers": True}, marked=True
    )
    drawn = _unusual((out / "school" / "map.html").read_text())
    assert drawn
    for page in sorted((out / "site").glob("*.html")):
        assert _unusual(page.read_text()) == drawn
    assert found["crash_layers"] == ["forecast", "unusual"]
    credits = [words.CRASH_CREDITS["forecast"], words.CRASH_CREDITS["unusual"]]
    assert found["credits"][-5:] == [*credits, *RECORDS, AS_PROVIDED]
