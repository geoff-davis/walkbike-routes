"""Walking signals and crosswalks left off the lists: those across an uncounted turning road.

A turning road or ramp (an OSM ``*_link``) with no traffic count is assumed to
carry the least traffic (:func:`~walkbike_routes.network.broach.traffic_band`),
so the traffic danger lists give it no points for traffic.  The walking model charges a
crossing by its road's class alone, as if a turning road were the main road it leaves, and so
credits a signal there with minutes the danger lists' own figure does not support.
Such a place is not listed until the turning road has a count.

This reads a saved run's screens and streets, so a run made earlier needs no rerouting.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

from walkbike_routes.analysis.exposure_crossings import nearest_road
from walkbike_routes.analysis.exposure_lists import has_count, text_of
from walkbike_routes.analysis.places import JUNCTION, way_of
from walkbike_routes.network.broach import traffic_band
from walkbike_routes.network.broach_walk import BUSY_HIGHWAYS

CROSSING_CHANGES = frozenset({"signal", "crosswalk"})
NEEDED = ("osm_way_id", "u", "v", "highway", "car_allowed", "geometry")
LINK_COLUMNS = [
    "osm_way_id", "u", "v", "highway", "lanes", "car_allowed", "crossed_road", "crossing_road",
    "traffic_aadt", "geometry",
]  # fmt: skip


def quiet_turning_road(highway: object, lanes: object, aadt: object) -> bool:
    """A turning road or ramp with no count, assumed to be in the quietest traffic band."""
    road = text_of(highway)
    return road.endswith("_link") and not has_count(aadt) and traffic_band(road, lanes) <= 0


class Streets:
    """What a run's walks cross, by mapped way and by junction."""

    def __init__(self, links: gpd.GeoDataFrame) -> None:
        links = links.reindex(columns=[c for c in LINK_COLUMNS if c in links]).copy()
        for column in ("highway", "crossed_road", "crossing_road"):
            links[column] = links[column].map(text_of) if column in links else ""
        for column in ("lanes", "traffic_aadt"):
            if column not in links:
                links[column] = float("nan")
        crossed = links.crossed_road.where(links.crossed_road.ne(""), links.crossing_road)
        ways = links.osm_way_id.map(lambda w: f"w{w}")
        self.crossed: dict[str, str] = dict(
            zip(ways[crossed.ne("")], crossed[crossed.ne("")], strict=True)
        )
        self.roads = links[links.car_allowed.fillna(False).astype(bool)]
        busy = self.roads[self.roads.highway.isin(BUSY_HIGHWAYS)]
        self.meeting: dict[str, list[Any]] = {}
        for road in busy.itertuples(index=False):
            for node in {str(road.u), str(road.v)}:
                self.meeting.setdefault(node, []).append(road)

    def only_quiet_turnings(self, place: Any) -> bool:
        """Whether all a saved crossing place crosses is quiet turning roads.

        A mapped crossing takes its road's details as the danger lists do.  A junction
        crosses a turning road only when no other busy road meets it.
        """
        ids = [i for i in str(place["physical_edge_ids"] or "").split(";") if i]
        nodes = [i.removeprefix(JUNCTION) for i in ids if i.startswith(JUNCTION)]
        if nodes:
            met = [r for node in nodes for r in self.meeting.get(node, [])]
            return bool(met) and all(
                quiet_turning_road(r.highway, r.lanes, r.traffic_aadt) for r in met
            )
        classes = {self.crossed.get(way_of(i), "") for i in ids}
        if not classes or not all(c.endswith("_link") for c in classes):
            return False
        at = place["geometry"].centroid
        found = [(c, nearest_road(self.roads, c, at)) for c in classes]
        return all(
            quiet_turning_road(c, None, None)
            if road is None
            else quiet_turning_road(road.highway, road.lanes, road.traffic_aadt)
            for c, road in found
        )


@lru_cache(maxsize=2)
def _streets(path: Path, saved_ns: int) -> Streets | None:
    """``saved_ns`` is the file's time, so a changed run is read again.  None for streets
    saved without the columns a crossing is judged by: nothing is left out then."""
    links = gpd.read_parquet(path)
    return Streets(links) if set(NEEDED) <= set(links) else None


def read_screen(out: Path, path: Path) -> gpd.GeoDataFrame:
    """A destination's saved screen, without walking signals and crosswalks that
    only cross uncounted turning roads assumed to be quiet."""
    screen = gpd.read_parquet(path)
    walking = any(p.startswith("walk-") for p in path.relative_to(out).parts)
    links = out / "links.parquet"
    if screen.empty or not walking or not links.is_file():
        return screen
    rows = screen.treatment.astype(str).isin(CROSSING_CHANGES)
    if not rows.any():
        return screen
    streets = _streets(links, links.stat().st_mtime_ns)
    if streets is None:
        return screen
    changes = screen[rows]
    quiet = [streets.only_quiet_turnings(r) for r in changes.to_dict("records")]
    return screen.drop(index=changes.index[pd.Series(quiet).to_numpy()])
