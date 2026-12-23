"""Daily traffic counts laid onto the street network.

Counts come as lines (HPMS road sections) drawn independently of
OpenStreetMap.  A street segment takes the count of the nearest counted line
within ``MAX_DISTANCE_M`` of its midpoint that runs the same way, within
``MAX_ANGLE_DEG``.  OpenStreetMap draws each side of a divided road as its
own one-way line, often 15-25 m from the counted centre line, so one-way
streets reach ``MAX_DIVIDED_DISTANCE_M``; the direction test stops a cross street from taking the
count of the road it meets.  Both directions are measured within 10 m of
the matched point, so a bend elsewhere in either line does not matter.

A count also has to belong to the street, not to a bigger road beside, above
or below it:

- a freeway section (federal functional class 1 or 2) is taken only by
  motorways, trunk roads and ramps, so a street under a viaduct or a frontage
  road never takes a freeway's count;
- a street does not take a section's count when a street of a higher road
  class runs the same way nearer to the section: that street is the counted
  one, and this one is its frontage road or a parallel side street.  A
  motorway is no such rival for a section that is not a freeway's, and
  neither is a main road of the same name, whose two sides
  OpenStreetMap may class differently.

A street whose nearest section is refused may still take the next nearest.

Only streets cars may use are matched, so a cycleway or footway beside an
arterial keeps no count.  Streets with no
match keep a missing count, and presets fall back to road class there.
"""

from __future__ import annotations

import math

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely.geometry.base import BaseGeometry

MAX_DISTANCE_M = 15.0
MAX_DIVIDED_DISTANCE_M = 30.0  # one carriageway of a divided road, drawn apart from its centre
MAX_ANGLE_DEG = 20.0
MIN_LENGTH_M = 1.0
COUNTED_HIGHWAYS = {
    "motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
    "living_street", "motorway_link", "trunk_link", "primary_link", "secondary_link",
    "tertiary_link",
}  # fmt: skip

FREEWAY_CLASSES = {1, 2}  # HPMS f_system: Interstate, other freeway or expressway
_CLASS_ORDER = (
    "living_street", "residential", "unclassified", "tertiary", "secondary", "primary",
    "trunk", "motorway",
)  # fmt: skip
_LOCAL_RANK = 2  # living, residential and unclassified streets rank alike
_MAIN_RANK = 3  # tertiary: main roads are this and up


def _class_rank(highway: str) -> float:
    """A road class as a number, higher for bigger roads; a ramp is just below its road."""
    name = highway.removesuffix("_link")
    rank = float(max(_CLASS_ORDER.index(name), _LOCAL_RANK)) if name in _CLASS_ORDER else 0.0
    return rank - 0.5 if highway.endswith("_link") else rank


def _is_main_road(highway: str) -> bool:
    """Tertiary and up, but never a ramp."""
    return not highway.endswith("_link") and _class_rank(highway) >= _MAIN_RANK


def _may_be_freeway(highway: str) -> bool:
    return highway in {"motorway", "trunk"} or highway.endswith("_link")


def _angle_between(first: float, second: float) -> float:
    """The angle between two undirected bearings, in degrees; NaN if either is."""
    difference = abs(first - second)
    return min(difference, 180.0 - difference)


def _bearing(line: BaseGeometry, at: float, half: float) -> float:
    """The undirected bearing in degrees of a line around a distance along it."""
    start = line.interpolate(max(at - half, 0.0))
    end = line.interpolate(min(at + half, line.length))
    if start.equals(end):
        return math.nan
    return math.degrees(math.atan2(end.y - start.y, end.x - start.x)) % 180.0


def match_counts(links: gpd.GeoDataFrame, counts: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """The links with ``traffic_aadt`` and ``traffic_aadt_source`` columns.

    ``counts`` holds lines with ``aadt`` and ``source`` columns, in any
    coordinate system, and may hold ``f_system``, the federal functional class;
    ``links`` must be in a projected one, in metres.
    """
    out = links.copy()
    out["traffic_aadt"] = np.nan
    out["traffic_aadt_source"] = pd.Series(None, index=out.index, dtype=object)
    if out.empty or counts.empty:
        return out
    if out.crs is None or not out.crs.is_projected:
        raise ValueError("links must be in a projected coordinate system, in meters")
    lines = counts.to_crs(out.crs).explode(index_parts=False)  # a bearing needs one line
    lines = lines[(lines.aadt.astype(float) > 0) & lines.geom_type.eq("LineString")]
    lines = lines.reset_index(drop=True)
    systems = lines.f_system if "f_system" in lines else pd.Series(np.nan, index=lines.index)
    freeway = pd.to_numeric(systems, errors="coerce").isin(FREEWAY_CLASSES).to_numpy()
    eligible = out.highway.astype(str).isin(COUNTED_HIGHWAYS) & (out.length >= MIN_LENGTH_M)
    if "car_allowed" in out:
        eligible &= out.car_allowed.fillna(True).astype(bool)
    if lines.empty or not eligible.any():
        return out
    streets = out.loc[eligible, ["geometry"]].copy()
    oneway = out.get("oneway", pd.Series("no", index=out.index)).astype(str).isin({"yes", "-1"})
    streets["reach"] = np.where(oneway[eligible], MAX_DIVIDED_DISTANCE_M, MAX_DISTANCE_M)
    streets["bearing"] = [
        _bearing(g, g.length / 2, min(10.0, g.length / 2)) for g in streets.geometry
    ]
    streets["geometry"] = streets.geometry.interpolate(0.5, normalized=True)
    near = gpd.sjoin(
        streets,
        gpd.GeoDataFrame(geometry=lines.buffer(MAX_DIVIDED_DISTANCE_M), crs=out.crs),
        predicate="within",
    )
    highways = dict(zip(out.index, out.highway.astype(str), strict=True))
    called = out["name"].fillna("") if "name" in out else pd.Series("", index=out.index)
    named = dict(zip(out.index, called.astype(str), strict=True))
    candidates: dict[object, list[tuple[float, int, float]]] = {}
    for index, row in near.iterrows():
        line = lines.geometry.iloc[row.index_right]
        distance = float(line.distance(row.geometry))
        if distance > row.reach:
            continue
        if freeway[row.index_right] and not _may_be_freeway(highways[index]):
            continue
        along = line.project(row.geometry)
        # NaN, from a line too short for a bearing, fails too.
        if not _angle_between(row.bearing, _bearing(line, along, 10.0)) <= MAX_ANGLE_DEG:
            continue
        candidates.setdefault(index, []).append((distance, int(row.index_right), along))
    roads = out.loc[eligible, ["highway", "geometry"]]
    names = called[eligible].astype(str).to_numpy()
    motorway = roads.highway.astype(str).str.startswith("motorway").to_numpy()
    surface = pd.to_numeric(systems, errors="coerce").gt(max(FREEWAY_CLASSES)).to_numpy()
    ranks = roads.highway.astype(str).map(_class_rank).to_numpy()
    main = roads.highway.astype(str).map(_is_main_road).to_numpy()
    shapes = roads.geometry.to_numpy()
    tree = shapely.STRtree(shapes)
    for index, found in candidates.items():
        rank = _class_rank(highways[index])
        name = named[index] if _is_main_road(highways[index]) else ""
        for distance, line_index, along in sorted(found):
            line = lines.geometry.iloc[line_index]
            at = line.interpolate(along)
            heading = _bearing(line, along, 10.0)
            if any(
                ranks[i] > rank
                and not (surface[line_index] and motorway[i])
                and not (name and main[i] and names[i] == name)
                and shapes[i].distance(at) < distance
                and _angle_between(_bearing(shapes[i], shapes[i].project(at), 10.0), heading)
                <= MAX_ANGLE_DEG
                for i in tree.query(at, predicate="dwithin", distance=distance)
            ):
                continue  # the section counts that bigger street, not this one
            out.loc[index, "traffic_aadt"] = float(lines.aadt.iloc[line_index])
            out.loc[index, "traffic_aadt_source"] = str(lines.source.iloc[line_index])
            break
    return out


def search_bbox(links: gpd.GeoDataFrame) -> tuple[float, float, float, float]:
    """The links' bounds in degrees, widened so a count just beyond them is found."""
    west, south, east, north = links.to_crs(4326).total_bounds
    pad = 0.001  # about 110 m north-south and 85 m east-west at 40 degrees north
    return (west - pad, south - pad, east + pad, north + pad)


def coverage(links: gpd.GeoDataFrame) -> pd.DataFrame:
    """Street length, and the share with a count, by road class."""
    motor = links[links.highway.astype(str).isin(COUNTED_HIGHWAYS)]
    length = motor.length
    counted = motor.traffic_aadt.notna() if "traffic_aadt" in motor else False
    table = pd.DataFrame({"highway": motor.highway.astype(str), "km": length / 1000})
    table["counted_km"] = np.where(counted, table.km, 0.0)
    summary = table.groupby("highway")[["km", "counted_km"]].sum()
    summary["share_counted"] = summary.counted_km / summary.km
    return summary
