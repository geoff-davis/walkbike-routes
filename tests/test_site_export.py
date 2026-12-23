"""The site export: written only when a study allows it, in the documented format."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import pytest
import yaml
from shapely.geometry import LineString, Point

from tests.test_report import _code, _credits, _data, site_bar_is_first
from walkbike_routes import __main__ as cli
from walkbike_routes import config
from walkbike_routes.analysis.exposure_factors import BIKE_LTS, factor, factors_json, factors_text
from walkbike_routes.report import scoring, site_export
from walkbike_routes.report import text as words
from walkbike_routes.report.map import OSM_CREDIT, build_maps, credit_line, read_summary
from walkbike_routes.report.scoring import score
from walkbike_routes.report.site_export import (
    AS_PROVIDED,
    METHODS_PAGES,
    RESERVED_NAMES,
    VERSION,
    ExportError,
    changes,
    export_site,
    page_name,
    page_title,
    priority,
)
from walkbike_routes.report.tables import _first

DEMO = Path(__file__).resolve().parents[1] / "config" / "demo.yaml"
DOCS = Path(__file__).resolve().parents[1] / "docs" / "methods"


def _run(folder: Path, site: dict[str, Any] | None, kind: str | None = None) -> Path:
    raw = yaml.safe_load(DEMO.read_text())
    raw["presets"] = {"walk": ["shortest"], "bike": ["shortest"]}
    raw["modes"] = ["walk", "bike"]
    raw["time_caps_min"] = {"walk": 20, "bike": 20}
    for d in raw["destinations"]:
        d["category"] = kind or ("school" if d["id"] == "school" else "downtown")
    if site is not None:
        raw["site"] = site
    path = folder / "study.yaml"
    path.write_text(yaml.safe_dump(raw))
    out = folder / "out"
    cli.build(config.load(path), out)
    return out


@pytest.fixture(scope="module")
def published(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = _run(tmp_path_factory.mktemp("site"), {"publish": True, "city": "Demo Town"})
    cli.main(["site-export", "--out", str(out)])
    return out / "site"


def test_a_study_is_exported_only_when_its_config_says_publish(tmp_path: Path) -> None:
    out = _run(tmp_path, None)
    with pytest.raises(ExportError, match="site.publish is not set"):
        export_site(out)
    with pytest.raises(SystemExit) as stop:
        cli.main(["site-export", "--out", str(out)])
    assert stop.value.code == 2
    assert not (out / "site").exists()


def test_the_export_names_its_files_and_says_what_it_is(published: Path) -> None:
    found = json.loads((published / "site.json").read_text())
    assert found["version"] == VERSION
    assert (found["study"], found["city"], found["draft"]) == ("Demo town", "Demo Town", True)
    assert found["synthetic"] is True
    assert found["destinations"] == [
        {"id": "school", "name": "Demo Elementary", "kind": "school", "nearest": None},
        {"id": "downtown", "name": "Downtown", "kind": "downtown", "nearest": None},
    ]
    # The joint map, then each destination's own, keyed by the ids in "destinations".
    files = found["files"]
    assert sorted(files) == ["destinations", "guide", "map", "methods"]
    assert files["map"] == "map.html"
    assert files["destinations"] == {"school": "school.html", "downtown": "downtown.html"}
    assert sorted(files["methods"]) == sorted(METHODS_PAGES)
    assert sorted(p.name for p in published.iterdir()) == [
        "downtown.html",
        "images",
        "map.html",
        "methods",
        "school.html",
        "site.json",
        "using-the-maps.md",
    ]
    assert found["credits"][-1] == AS_PROVIDED
    # Data and code in their own blocks, so a site can share the code between maps.
    page = (published / "map.html").read_text()
    assert page.count('<script id="map-data">') == 1 and page.count('<script id="map-code">') == 1


def test_the_methods_pages_are_exported_as_markdown_with_their_titles(published: Path) -> None:
    methods = json.loads((published / "site.json").read_text())["files"]["methods"]
    assert list(methods) == ["index", "routes", "risk", "barriers", "data"]
    for key, entry in methods.items():
        assert entry["file"] == f"methods/{key}.md"
        page = (published / entry["file"]).read_text(encoding="utf-8")
        assert page == (DOCS / f"{key}.md").read_text(encoding="utf-8")
        assert page.splitlines()[0] == f"# {entry['title']}"
    assert methods["index"]["title"] == "How the route maps are made"
    assert sorted(p.name for p in (published / "methods").iterdir()) == sorted(
        f"{key}.md" for key in METHODS_PAGES
    )


LINK = r"\[[^\]]+\]\(([^)]+)\)"


def test_the_guide_is_exported_with_its_pictures_and_absolute_links(published: Path) -> None:
    docs = DOCS.parent
    guide = json.loads((published / "site.json").read_text())["files"]["guide"]
    assert guide["file"] == "using-the-maps.md" and guide["title"] == "How to use the route maps"
    page = (published / guide["file"]).read_text(encoding="utf-8")
    assert page.splitlines()[0] == f"# {guide['title']}"
    # Its pictures: every one it shows, at the address it shows it, as in docs/.
    shown = re.findall("!" + LINK, page)
    assert guide["images"] and guide["images"] == sorted(set(shown))
    for name in guide["images"]:
        assert name.startswith("images/guide/") and name.endswith(".png")
        assert (published / name).read_bytes() == (docs / name).read_bytes()
    assert sorted(p.name for p in (published / "images" / "guide").iterdir()) == sorted(
        Path(name).name for name in guide["images"]
    )
    # Every other link is an absolute address under docs/, for a site to point at its own pages.
    links = re.findall("(?<!!)" + LINK, page)
    assert links and all(link.startswith(f"{words.DOCS}/") for link in links)
    assert f"{words.METHODS_PAGES}/barriers.md" in links
    assert f"{words.METHODS_PAGES}/routes.md#route-models" in links
    # Nothing but the links differs from the page in docs/.
    source = (docs / "using-the-maps.md").read_text(encoding="utf-8")
    assert re.sub(LINK, "", page) == re.sub(LINK, "", source)
    assert len(re.findall(LINK, page)) == len(re.findall(LINK, source))
    # The maps link to the guide by the address a site looks for.
    assert _data((published / "map.html").read_text())["docs"]["guide"] == words.GUIDE_DOC


def test_a_built_package_carries_the_guide_where_the_export_reads_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = DOCS.parents[1]
    wheel = tomllib.loads((root / "pyproject.toml").read_text())["tool"]["hatch"]["build"]
    assert wheel["targets"]["wheel"]["force-include"] == {
        "docs/using-the-maps.md": "walkbike_routes/report/guide/using-the-maps.md",
        "docs/images/guide": "walkbike_routes/report/guide/images/guide",
    }
    assert (root / "docs" / "using-the-maps.md").is_file()
    assert (root / "docs" / "images" / "guide").is_dir()
    # A package's own copy is read before the checkout's docs.
    shipped = tmp_path / "guide"
    (shipped / "images" / "guide").mkdir(parents=True)
    (shipped / "using-the-maps.md").write_text(
        "# Shipped\n\n![A picture](images/guide/a.png) [How](methods/index.md) [Top](#shipped)"
        " [Elsewhere](https://example.org/a.png)\n"
    )
    (shipped / "images" / "guide" / "a.png").write_bytes(b"png")
    monkeypatch.setattr(site_export, "_shipped_guide", lambda: shipped)
    page, pictures = site_export.guide_page()
    assert page == (
        "# Shipped\n\n![A picture](images/guide/a.png) "
        f"[How]({words.METHODS_PAGES}/index.md) [Top](#shipped)"
        " [Elsewhere](https://example.org/a.png)\n"  # ordinary links there are left alone
    )
    assert pictures == {"images/guide/a.png": b"png"}


@pytest.mark.parametrize(
    "picture",
    [
        "images/guide/missing.png",
        "images/other.png",
        "../a.png",
        "https://example.invalid/a.png",  # not a file the export can list
        "http://example.invalid/a.png",
        "#a-picture",
    ],
)
def test_a_guide_picture_that_is_not_in_its_folder_is_refused(
    picture: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "images" / "guide").mkdir(parents=True)
    (tmp_path / "images" / "other.png").write_bytes(b"png")
    (tmp_path.parent / "a.png").write_bytes(b"png")
    (tmp_path / "using-the-maps.md").write_text(f"# Guide\n\n![A picture]({picture})\n")
    monkeypatch.setattr(site_export, "_shipped_guide", lambda: tmp_path)
    with pytest.raises(ExportError, match="not one of its pictures"):
        site_export.guide_page()


def test_an_installation_without_the_guide_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(site_export, "_shipped_guide", lambda: tmp_path / "guide")
    monkeypatch.setattr(site_export, "_CHECKOUT_DOCS", tmp_path / "docs")
    with pytest.raises(ExportError, match="not in this installation"):
        site_export.guide_page()


def test_a_methods_page_without_a_title_is_refused() -> None:
    assert page_title("# How it works\n\nText.\n") == "How it works"
    with pytest.raises(ExportError, match="# title"):
        page_title("How it works\n")


def test_a_run_made_before_the_demo_credit_changed_shows_the_new_one(tmp_path: Path) -> None:
    """Pages are rebuilt on finished runs, whose manifests keep the credit as first written."""
    old = "Made-up demo town (walkbike_routes.demo): no real streets, homes or people"
    out = _run(tmp_path, {"publish": True, "city": "Demo Town"})
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["sources"] == [words.DEMO_CREDIT]
    (out / "manifest.json").write_text(json.dumps({**manifest, "sources": [old]}))
    cli.main(["report", "--out", str(out)])
    cli.main(["site-export", "--out", str(out)])
    assert json.loads((out / "site" / "site.json").read_text())["credits"][0] == words.DEMO_CREDIT
    made = [out / "report.html", out / "report.md", out / "site" / "site.json"]
    made += [*out.glob("*/map.html"), *(out / "site").glob("*.html")]
    assert len(made) > 6
    for path in made:
        assert "walkbike_routes.demo" not in path.read_text(), path
        assert words.DEMO_CREDIT in path.read_text(), path


def test_the_site_map_credits_like_every_other_map(published: Path) -> None:
    page = (published / "map.html").read_text()
    found = re.search(r"const CREDITS=(\[.*?\]);const CREDIT_LINE=(\".*?\");", page, re.S)
    assert found
    credits, line = json.loads(found.group(1)), json.loads(found.group(2))
    manifest = json.loads((published.parent / "manifest.json").read_text())
    assert credits == manifest["sources"] and line == credit_line(credits)
    assert line == "made-up demo town" and OSM_CREDIT not in line  # made up: no OSM data
    assert '<span class="srcs"' in page and '<details id="sources"' in page


def test_each_destinations_page_is_its_own_map_made_like_the_joint_one(published: Path) -> None:
    out = published.parent
    build_maps(out)  # the run folder's own maps, to compare with
    files = json.loads((published / "site.json").read_text())["files"]
    joint = (published / files["map"]).read_text()
    for destination_id, name in files["destinations"].items():
        page = (published / name).read_text()
        assert _data(page)["id"] == destination_id and _data(page)["name"] != "All destinations"
        # The same short credit line and full list, and the site's empty slot first.
        assert _credits(page) == _credits(joint)
        assert '<a href="#sources" class="allsrc">All sources</a>' in page
        assert site_bar_is_first(page)
        # One version's code, whichever map: the site's own and the run folder's.
        assert _code(page) == _code(joint) == _code((out / destination_id / "map.html").read_text())
        # The run folder's map of it, less the crash layers and the other pages' addresses.
        own = _data((out / destination_id / "map.html").read_text())
        differs = ("crash", "pages")
        assert {k: v for k, v in _data(page).items() if not k.startswith(differs)} == {
            k: v for k, v in own.items() if not k.startswith(differs)
        }
    assert site_bar_is_first(joint)


def test_the_exported_maps_link_to_each_other_by_their_file_names(published: Path) -> None:
    files = json.loads((published / "site.json").read_text())["files"]
    assert files["destinations"] == {"school": "school.html", "downtown": "downtown.html"}
    menu = [
        ("all-destinations", "All destinations", files["map"]),
        ("school", "Demo Elementary", "school.html"),
    ]
    menu.append(("downtown", "Downtown", "downtown.html"))
    for name in (files["map"], *files["destinations"].values()):
        # Every page lists the same pages in the same order, with no address for itself.
        assert _data((published / name).read_text())["pages"] == [
            {"id": page_id, "name": label, "href": None if file == name else file}
            for page_id, label, file in menu
        ]
        assert all((published / file).is_file() for _, _, file in menu)


def test_a_study_of_one_destination_has_no_destination_menu(tmp_path: Path) -> None:
    raw = yaml.safe_load(DEMO.read_text())
    raw["presets"] = {"walk": ["shortest"]}
    raw["modes"] = ["walk"]
    raw["time_caps_min"] = {"walk": 20}
    raw["destinations"] = [d for d in raw["destinations"] if d["id"] == "school"]
    raw["site"] = {"publish": True}
    path = tmp_path / "study.yaml"
    path.write_text(yaml.safe_dump(raw))
    out = tmp_path / "out"
    cli.build(config.load(path), out)
    cli.main(["site-export", "--out", str(out)])
    assert _data((out / "site" / "map.html").read_text())["pages"] == []
    for page in build_maps(out):
        assert _data(page.read_text())["pages"] == []


@pytest.mark.parametrize(
    ("destination_id", "name"),
    [
        ("school", "school.html"),
        ("map", "destination.map.html"),
        ("Map", "destination.Map.html"),  # a disk that ignores case
        ("index", "destination.index.html"),
        ("destination-map", "destination-map.html"),  # an id has no dots: no clash
    ],
)
def test_a_destination_never_takes_the_joint_maps_file(destination_id: str, name: str) -> None:
    assert page_name(destination_id) == name
    assert page_name(destination_id).lower() not in {f"{n}.html" for n in RESERVED_NAMES}


def test_each_priority_place_says_where_why_how_many_and_for_which_mode(published: Path) -> None:
    places = json.loads((published / "site.json").read_text())["priority"]
    assert places, "the demo town has priority places"
    for place in places:
        assert set(place) == {
            "mode", "tag", "where", "why", "people", "at", "points", "signal_helps", "reason",
        }  # fmt: skip
        assert place["mode"] in ("walk", "bike") and place["tag"][0] in "SC"
        assert place["why"] and isinstance(place["people"], int)
    modes = [p["mode"] for p in places]
    assert modes == sorted(modes, key=["walk", "bike"].index)  # walking first, then cycling


def test_a_local_layer_takes_a_credit() -> None:
    raw = {"kind": "sidewalks", "file": "s.shp", "name": "Sidewalks", "credit": "City of Demo"}
    layer = config._layer(raw, Path("."), 1)
    assert layer.credit == "City of Demo"


def _own_priority(out: Path, destination: str, run: str) -> list[tuple[str, int]]:
    """A destination's own priority places, as (tag, people), worst first."""
    found = []
    scored = score(out, json.loads((out / "manifest.json").read_text()))
    for kind, name in (
        ("street", "exposure_streets.parquet"),
        ("crossing", "exposure_crossings.parquet"),
    ):
        path = out / destination / run / name
        if path in scored:
            table = _first(scored[path])
            found += [
                (float(r["exposure"]), (words.tag(kind, int(r["rank"])), round(float(r["people"]))))
                for r in table.to_dict("records")
            ]
    return [p for _, p in sorted(found, key=lambda f: -f[0])]


def test_an_earlier_run_into_the_same_folder_is_not_exported(tmp_path: Path) -> None:
    raw = yaml.safe_load(DEMO.read_text())
    raw["modes"], raw["presets"], raw["time_caps_min"] = (
        ["walk"],
        {"walk": ["shortest"]},
        {"walk": 20},
    )
    path, out = tmp_path / "study.yaml", tmp_path / "out"
    path.write_text(yaml.safe_dump(raw))  # every destination, not published
    cli.build(config.load(path), out)
    cli.main(["report", "--out", str(out)])  # the joint map, for every destination
    assert (out / "all-destinations" / "map.html").is_file()
    raw["destinations"] = [d for d in raw["destinations"] if d["id"] == "school"]
    raw["site"] = {"publish": True}
    path.write_text(yaml.safe_dump(raw))
    cli.build(config.load(path), out)  # the old joint map and runs are left on disk
    places = json.loads(export_site(out).read_text())["priority"]
    assert [(p["tag"], p["people"]) for p in places] == _own_priority(
        out, "school", "walk-shortest"
    )


def test_a_destination_called_na_keeps_its_priority_places(tmp_path: Path) -> None:
    out = tmp_path / "out"
    run = out / "NA" / "walk-shortest"
    run.mkdir(parents=True)
    streets = gpd.GeoDataFrame(
        {"rank": [1], "tier": ["priority"], "label": ["Made-up Street"], "people": [12.4],
         "risk_factors": ["no known sidewalk (+2); 35 mph or faster (+1)"], "exposure": [37.2],
         "risk_points": [3.0], "tier_reason": ["Priority: a made-up reason."]},
        geometry=[Point(0, 0)],  # with no CRS: no place to point to
    )  # fmt: skip
    pd.DataFrame(
        {"destination_id": ["NA"], "mode": ["walk"], "preset": ["shortest"], "weight_unit": [""]}
    ).to_csv(out / "summary.csv", index=False)
    (out / "manifest.json").write_text(json.dumps({"settings": {"destinations": []}}))
    places = priority(out, read_summary(out), {run / "exposure_streets.parquet": streets})
    assert [(p["tag"], p["where"], p["people"]) for p in places] == [("S1", "Made-up Street", 12)]
    assert (places[0]["points"], places[0]["signal_helps"]) == (3.0, 0)
    assert places[0]["reason"] == "Priority: a made-up reason."
    assert priority(out, read_summary(out), {}) == []


def test_a_priority_place_says_why_in_the_current_words(tmp_path: Path) -> None:
    """The site reads a place's factors again, not the words its run saved (bsc#227)."""
    out = tmp_path / "out"
    run = out / "school" / "bike-shortest"
    run.mkdir(parents=True)
    kept = (factor(BIKE_LTS, 4, level=4),)
    streets = gpd.GeoDataFrame(
        {"rank": [1], "tier": ["priority"], "label": ["Made-up Street"], "people": [12.4],
         "risk_factors": ["words an older run saved (+4)"],
         "factors": [factors_json(kept)], "exposure": [49.6],
         "risk_points": [4.0], "tier_reason": ["Priority: a made-up reason."]},
        geometry=[Point(0, 0)],
    )  # fmt: skip
    pd.DataFrame(
        {"destination_id": ["school"], "mode": ["bike"], "preset": ["shortest"],
         "weight_unit": [""]}
    ).to_csv(out / "summary.csv", index=False)  # fmt: skip
    (out / "manifest.json").write_text(json.dumps({"settings": {"destinations": []}}))
    places = priority(out, read_summary(out), {run / "exposure_streets.parquet": streets})
    assert [p["why"] for p in places] == [factors_text(kept)]


def test_the_joint_map_of_mixed_kinds_is_all_destinations(published: Path) -> None:
    found = json.loads((published / "site.json").read_text())
    assert found["map_name"] == "All destinations"
    assert _data((published / found["files"]["map"]).read_text())["name"] == "All destinations"


def test_the_joint_map_of_one_kind_is_named_for_it_everywhere(tmp_path: Path) -> None:
    out = _run(tmp_path, {"publish": True, "city": "Demo Town"}, kind="school")
    cli.main(["site-export", "--out", str(out)])
    found = json.loads((out / "site" / "site.json").read_text())
    assert found["map_name"] == "All schools"
    joint = (out / "site" / found["files"]["map"]).read_text()
    assert _data(joint)["name"] == "All schools"
    assert "<title>All schools, " in joint
    # The Destination menu on every page names it the same way.
    for page in [
        joint,
        *((out / "site" / f).read_text() for f in found["files"]["destinations"].values()),
    ]:
        assert _data(page)["pages"][0] == {
            "id": "all-destinations", "name": "All schools", "href": _data(page)["pages"][0]["href"]
        }  # fmt: skip


def test_a_study_title_holding_the_data_marker_still_names_the_map() -> None:
    page = (
        '<title>Demo const D= Town</title><script id="map-data">\nconst D={"name":"All schools"};'
    )
    assert site_export.map_name(page) == "All schools"


def test_the_changes_say_how_many_people_and_minutes_per_mile(tmp_path: Path) -> None:
    run = tmp_path / "school" / "walk-shortest"
    run.mkdir(parents=True)
    gpd.GeoDataFrame(
        {"treatment": ["sidewalk"], "section_id": ["S1"], "rank": [1], "place_kind": ["street"],
         "place_streets": [["Main Street"]], "place_near": [""], "section_count": [1],
         "physical_edge_ids": ["a"], "weighted_generalized_minutes_saved": [80.0],
         "benefiting_weight": [30.0], "helped_0p5_min": [20.0], "analyzed_weight": [100.0]},
        geometry=[LineString([(0, 0), (600, 0)])], crs="EPSG:26910",
    ).to_parquet(run / "screen.parquet")  # fmt: skip
    summary = pd.DataFrame({"destination_id": ["school"], "mode": ["walk"], "preset": ["shortest"]})
    (row,) = changes(tmp_path, summary)
    assert (row["change"], row["people_helped"], row["minutes_saved"]) == ("sidewalk", 20, 80.0)
    assert (row["miles"], row["minutes_per_mile"]) == (0.37, 214.6)


def test_a_signal_helps_those_it_saves_a_quarter_minute(tmp_path: Path) -> None:
    rows = pd.DataFrame(
        {"treatment": ["signal", "sidewalk"], "physical_edge_ids": ["J:a;J:b", "s"],
         "benefiting_weight": [30.0, 9.0], "helped_0p25_min": [12.0, 9.0],
         "helped_0p5_min": [3.0, 9.0]}
    )  # fmt: skip
    rows.to_parquet(tmp_path / "screen.parquet")
    assert scoring._signal_helps(tmp_path) == {"J:a": 12.0, "J:b": 12.0}
    rows.drop(columns=["helped_0p25_min", "helped_0p5_min"]).to_parquet(tmp_path / "screen.parquet")
    assert scoring._signal_helps(tmp_path) == {"J:a": 30.0, "J:b": 30.0}


def test_each_destination_names_its_nearest_group(tmp_path: Path) -> None:
    """A reader can add up trips within a group: each home goes to one of it (#205)."""
    out = _run(tmp_path, {"publish": True})
    path = out / "manifest.json"
    manifest = json.loads(path.read_text())
    for d in manifest["settings"]["destinations"]:
        d["nearest"] = "town"
    path.write_text(json.dumps(manifest))
    export_site(out)
    found = json.loads((out / "site" / "site.json").read_text())["destinations"]
    assert [d["nearest"] for d in found] == ["town", "town"]


def test_every_list_words_a_study_with_its_own_sidewalks_alike(tmp_path: Path) -> None:
    """The site's list, both kinds of map and the report read the study's wording."""
    out = _run(tmp_path, {"publish": True, "city": "Demo Town"}, kind="school")
    path = out / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["local_layers"] = [{"kind": "sidewalks", "name": "Made-up sidewalks"}]
    path.write_text(json.dumps(manifest))
    cli.main(["report", "--site", "--out", str(out)])
    site = out / "site"
    shown = {
        "site list": (site / "site.json").read_text(),
        "report": (out / "report.html").read_text(),
        "joint map": (site / "map.html").read_text(),
        "school map": (site / "school.html").read_text(),
    }
    for name, page in shown.items():
        assert "no sidewalk on record (check on site)" in page, name
        assert "no sidewalk recorded on the map" not in page, name


def test_a_walk_signal_across_only_an_uncounted_turning_road_is_not_exported(
    tmp_path: Path,
) -> None:
    lines = [LineString([(0, -5), (0, 5)]), LineString([(-50, 0), (50, 0)])]
    links = {
        "link_id": ["w1-0", "w2-0"], "u": ["a", "t"], "v": ["b", "s"],
        "highway": ["footway", "primary_link"], "car_allowed": [False, True],
        "crossed_road": ["primary_link", ""],
    }  # fmt: skip
    gpd.GeoDataFrame(links, geometry=lines, crs=26910).to_parquet(tmp_path / "links.parquet")
    summary = pd.DataFrame({"mode": ["walk"], "preset": ["x"], "destination_id": ["school"]})
    folder = tmp_path / "school" / "walk-x"
    folder.mkdir(parents=True)
    gpd.GeoDataFrame(
        {
            "rank": [1, 2], "section_id": ["X:w1", "J:n9"], "place_kind": ["crossing", "junction"],
            "place_streets": [["Ramp"], ["1st", "Elm"]], "place_near": ["", ""],
            "section_count": [0, 0], "treatment": ["signal", "signal"], "length_m": [0.0, 0.0],
            "treated_flow": [30.0, 20.0], "benefiting_weight": [30.0, 20.0],
            "analyzed_weight": [100.0, 100.0], "weighted_generalized_minutes_saved": [40.0, 25.0],
            "mean_generalized_minutes_saved_benefiting": [1.3, 1.3],
            "maximum_generalized_minutes_saved": [2.0, 2.0],
            "best_part_id": ["", ""], "best_part_kind": ["", ""],
            "best_part_streets": [[], []], "best_part_near": ["", ""],
            "best_part_section_count": [0, 0], "best_part_minutes_saved": [float("nan")] * 2,
            "physical_edge_ids": ["w1-0", "J:n9"],
        },
        geometry=[lines[0], Point(500, 0)], crs=26910,
    ).to_parquet(folder / "screen.parquet")  # fmt: skip
    listed = site_export.changes(tmp_path, summary)
    assert [(c["rank"], c["where"]) for c in listed] == [(1, "1st and Elm")]
