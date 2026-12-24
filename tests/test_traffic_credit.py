"""The traffic count credit names sources, never the ids of hand corrections."""

import json
from pathlib import Path

import geopandas as gpd
import pytest
import yaml
from shapely.geometry import LineString

from walkbike_routes import __main__ as cli
from walkbike_routes import overrides
from walkbike_routes.report.text import credits

ROOT = Path(__file__).parents[1]
FILES = sorted((ROOT / "config" / "overrides").glob("*.yaml"))
DEMO = ROOT / "config" / "demo.yaml"
HPMS = "FHWA HPMS CA 2025"


def _links(sources: list[str | None]) -> gpd.GeoDataFrame:
    lines = [LineString([(i, 0), (i, 1)]) for i in range(len(sources))]
    return gpd.GeoDataFrame({"traffic_aadt_source": sources}, geometry=lines, crs=26910)


def _corrections(tmp_path: Path) -> tuple[overrides.Override, ...]:
    path = tmp_path / "overrides.yaml"
    path.write_text(
        "- {id: town-ramp, reason: r, source: 'Caltrans Traffic Census, District 4 (SM 101)',"
        " change: {ways: [1], set: {traffic_aadt: 4700}}}\n"
        "- {id: town-a, reason: r, source: s, change: {ways: [2], set: {traffic_aadt: unknown}}}\n"
        "- {id: town-b, reason: r, source: s, change: {ways: [3], set: {traffic_aadt: unknown}}}\n"
        "- {id: town-unused, reason: r, source: Elsewhere,"
        " change: {ways: [4], set: {traffic_aadt: 10}}}\n"
    )
    return overrides.load(path)


def test_each_correction_is_credited_to_its_real_source(tmp_path: Path) -> None:
    used = [HPMS, "override town-ramp", "override town-ramp", "override town-a", "override town-b"]
    assert overrides.traffic_credits(_links([*used, None]), _corrections(tmp_path)) == [
        "Traffic counts: FHWA HPMS CA 2025 (each state DOT, via FHWA)",
        "Traffic count corrected at 1 place: Caltrans Traffic Census",
        "Traffic estimated from the type of road at 2 places, "
        "where the published count did not fit the road",
    ]
    assert overrides.traffic_credits(_links([None]), ()) == []


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_no_study_s_corrections_show_their_ids(path: Path) -> None:
    corrections = overrides.load(path)
    links = _links([HPMS, *(f"override {o.id}" for o in corrections)])
    text = " ".join(overrides.traffic_credits(links, corrections))
    assert "override" not in text
    assert not [o.id for o in corrections if o.id in text]


def test_a_saved_credit_of_corrections_alone_names_no_agency() -> None:
    line = "Traffic counts: override town-a, override town-b (each state DOT, via FHWA)"
    assert credits({"sources": [line]}) == [
        "Traffic counts: corrected by hand at 2 places, "
        "to another published count or an estimate from the type of road"
    ]


def test_a_saved_run_s_ids_reach_no_page_or_site_file(tmp_path: Path) -> None:
    config = yaml.safe_load(DEMO.read_text())
    config["site"] = {"publish": True, "city": "Demo Town"}
    file = tmp_path / "demo.yaml"
    file.write_text(json.dumps(config))
    out = tmp_path / "run"
    cli.main(["run", "--config", str(file), "--out", str(out), "--jobs", "1"])
    manifest = json.loads((out / "manifest.json").read_text())
    manifest["sources"] = [
        f"Traffic counts: {HPMS}, override town-ramp, override town-a (each state DOT, via FHWA)"
    ]
    (out / "manifest.json").write_text(json.dumps(manifest))
    assert credits(manifest) == [
        "Traffic counts: FHWA HPMS CA 2025 (each state DOT, via FHWA); corrected by hand at "
        "2 places, to another published count or an estimate from the type of road"
    ]
    cli.main(["report", "--out", str(out)])
    cli.main(["site-export", "--out", str(out)])
    pages = [p for p in out.rglob("*") if p.suffix in {".html", ".md", ".json", ".csv"}]
    shown = {p.name for p in pages if "corrected by hand at 2 places" in p.read_text()}
    assert {"site.json", "report.md", "map.html"} <= shown
    assert not [p for p in pages if p.name != "manifest.json" and "town-ramp" in p.read_text()]
