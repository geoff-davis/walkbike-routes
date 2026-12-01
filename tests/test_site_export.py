"""The site export: written only when a study allows it, in the documented format."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from walkbike_routes import __main__ as cli
from walkbike_routes import config
from walkbike_routes.report.site_export import AS_PROVIDED, VERSION, ExportError, export_site

DEMO = Path(__file__).resolve().parents[1] / "config" / "demo.yaml"


def _run(folder: Path, site: dict[str, Any] | None) -> Path:
    raw = yaml.safe_load(DEMO.read_text())
    raw["presets"] = {"walk": ["shortest"], "bike": ["shortest"]}
    raw["modes"] = ["walk", "bike"]
    raw["time_caps_min"] = {"walk": 20, "bike": 20}
    for d in raw["destinations"]:
        d["category"] = "school" if d["id"] == "school" else "downtown"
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
        {"id": "school", "name": "Demo Elementary", "kind": "school"},
        {"id": "downtown", "name": "Downtown", "kind": "downtown"},
    ]
    assert found["files"] == {"map": "map.html"}
    assert sorted(p.name for p in published.iterdir()) == ["map.html", "site.json"]
    assert found["credits"][-1] == AS_PROVIDED
    # Data and code in their own blocks, so a site can share the code between maps.
    page = (published / "map.html").read_text()
    assert page.count('<script id="map-data">') == 1 and page.count('<script id="map-code">') == 1


def test_each_priority_place_says_where_why_how_many_and_for_which_mode(published: Path) -> None:
    places = json.loads((published / "site.json").read_text())["priority"]
    assert places, "the demo town has priority places"
    for place in places:
        assert set(place) == {"mode", "tag", "where", "why", "people", "at"}
        assert place["mode"] in ("walk", "bike") and place["tag"][0] in "SC"
        assert place["why"] and isinstance(place["people"], int)
    modes = [p["mode"] for p in places]
    assert modes == sorted(modes, key=["walk", "bike"].index)  # walking first, then cycling


def test_a_local_layer_takes_a_credit() -> None:
    raw = {"kind": "sidewalks", "file": "s.shp", "name": "Sidewalks", "credit": "City of Demo"}
    layer = config._layer(raw, Path("."), 1)
    assert layer.credit == "City of Demo"
