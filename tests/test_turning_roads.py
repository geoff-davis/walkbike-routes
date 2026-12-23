"""Walking signals and crosswalks across uncounted turning roads are not listed."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import LineString, MultiPoint, Point

from walkbike_routes.analysis.turning_roads import quiet_turning_road, read_screen

NAN = float("nan")
CRS = 32610


def _links(link_count: float = NAN, link_class: str = "primary_link") -> gpd.GeoDataFrame:
    """A crossing (way 1) of a turning road (way 2), one of a main road (way 3 across way 4),
    a junction ``t`` on the turning road alone, and ``m`` where it meets the main road."""
    rows = [
        (1, "a", "b", "footway", False, link_class, NAN, [(0, -5), (0, 5)]),
        (2, "t", "m", link_class, True, "", link_count, [(-50, 0), (50, 0)]),
        (3, "c", "d", "footway", False, "primary", NAN, [(200, -5), (200, 5)]),
        (4, "m", "e", "primary", True, "", 25_000.0, [(50, 0), (300, 0)]),
        (5, "t", "s", "residential", True, "", NAN, [(-50, 0), (-50, 60)]),
    ]
    return gpd.GeoDataFrame(
        {
            "link_id": [f"w{r[0]}-0" for r in rows], "u": [r[1] for r in rows],
            "v": [r[2] for r in rows], "highway": [r[3] for r in rows], "lanes": NAN,
            "car_allowed": [r[4] for r in rows], "crossed_road": [r[5] for r in rows],
            "crossing_road": "", "traffic_aadt": [r[6] for r in rows],
        },
        geometry=[LineString(r[7]) for r in rows], crs=CRS,
    )  # fmt: skip


def _kept(
    tmp_path: Path, links: gpd.GeoDataFrame, run: str = "walk-x", kind: str = "signal",
    school: str = "school",
) -> list[str]:  # fmt: skip
    places = {
        "w1-0": LineString([(0, -5), (0, 5)]),
        "w3-0": LineString([(200, -5), (200, 5)]),
        "J:t": Point(-50, 0),
        "J:m": Point(50, 0),
        "J:t;J:m": MultiPoint([(-50, 0), (50, 0)]),
        "J:s": Point(-50, 60),
    }
    folder = tmp_path / school / run
    folder.mkdir(parents=True)
    links.to_parquet(tmp_path / "links.parquet")
    gpd.GeoDataFrame(
        {"physical_edge_ids": list(places), "treatment": kind},
        geometry=list(places.values()), crs=CRS,
    ).to_parquet(folder / "screen.parquet")  # fmt: skip
    return list(read_screen(tmp_path, folder / "screen.parquet").physical_edge_ids)


ALL = ["w1-0", "w3-0", "J:t", "J:m", "J:t;J:m", "J:s"]
WITHOUT_TURNINGS = ["w3-0", "J:m", "J:t;J:m", "J:s"]


@pytest.mark.parametrize("kind", ["signal", "crosswalk"])
def test_a_walk_change_across_only_an_uncounted_turning_road_is_left_out(
    tmp_path: Path, kind: str
) -> None:
    assert _kept(tmp_path, _links(), kind=kind) == WITHOUT_TURNINGS


@pytest.mark.parametrize("count", [900.0, 12_000.0])
def test_a_counted_turning_road_stays_whatever_its_count(tmp_path: Path, count: float) -> None:
    assert _kept(tmp_path, _links(count)) == ALL


def test_a_freeway_ramp_stays_as_the_danger_lists_assume_it_is_busy(tmp_path: Path) -> None:
    assert _kept(tmp_path, _links(link_class="motorway_link")) == ALL


@pytest.mark.parametrize(("run", "kind"), [("bike-x", "signal"), ("walk-x", "sidewalk")])
def test_other_changes_are_not_touched(tmp_path: Path, run: str, kind: str) -> None:
    assert _kept(tmp_path, _links(), run, kind) == ALL


def test_a_destination_named_like_a_walking_run_keeps_its_bike_signals(tmp_path: Path) -> None:
    assert _kept(tmp_path, _links(), "bike-x", school="walk-campus") == ALL


@pytest.mark.parametrize(
    ("highway", "count"),
    [
        ("motorway_link", NAN),
        ("motorway", NAN),
        ("motorway_link", 900.0),
        ("motorway", 900.0),
        ("tertiary_link", 900.0),
        ("residential", 11_000.0),
    ],
)
def test_a_junction_with_another_busy_road_of_any_class_stays(
    tmp_path: Path, highway: str, count: float
) -> None:
    links = _links()
    # Way 5 meets the turning road at t.
    links.at[4, "highway"] = highway
    links.at[4, "traffic_aadt"] = count
    assert "J:t" in _kept(tmp_path, links)


def test_a_street_with_no_osm_id_does_not_change_what_is_left_out(tmp_path: Path) -> None:
    links = _links().assign(osm_way_id=[1.0, 2.0, 3.0, 4.0, NAN])
    assert _kept(tmp_path, links) == WITHOUT_TURNINGS


def test_a_turning_road_is_quiet_by_the_danger_lists_own_assumption() -> None:
    assert quiet_turning_road("secondary_link", NAN, NAN)
    assert not quiet_turning_road("secondary", NAN, NAN)
    assert not quiet_turning_road("trunk_link", NAN, NAN)
    assert not quiet_turning_road("primary_link", NAN, 100)
