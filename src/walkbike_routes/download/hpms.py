"""Daily traffic counts from the FHWA Highway Performance Monitoring System (HPMS).

Every state reports annual average daily traffic (AADT) to the Federal Highway
Administration for every federal-aid road: interstates and freeways through
arterials and major collectors, and some minor collectors and local streets.
FHWA publishes each state's submission as a public map service, one per
year.  The latest year for each state the area touches is read.

That server is often down.  When it fails, the same data is read from the
national HPMS layer FHWA publishes on ArcGIS Online, which may be a year
older; each section's ``source`` says which it came from.

The figures are two-way daily totals.  Off the state highways many are older
local counts that the state grows forward each year, so they are better than
a guess from road class but not a current count.
"""

from __future__ import annotations

import logging
import re

import geopandas as gpd
import pandas as pd

from walkbike_routes.download.http import DownloadError, Fetcher

log = logging.getLogger(__name__)

SERVICES = "https://geo.dot.gov/server/rest/services/Hosted"
# FHWA's "Highway Performance Monitoring System (Current)": every state in one
# layer, hosted on ArcGIS Online and not on FHWA's own server.
NATIONAL = (
    "https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services"
    "/HPMS_National_Current/FeatureServer/0"
)
STATES = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer/0"
PAGE = 2000
FIELDS = ("aadt", "f_system", "route_id", "data_year")


def _error(answer: object, what: str) -> str | None:
    if not isinstance(answer, dict):
        return f"{what}: not a JSON object"
    if "error" in answer:
        return f"{what} refused the request: {answer['error']}"
    return None


def _features_problem(answer: object) -> str | None:
    problem = _error(answer, "the service")
    if (
        problem is None
        and isinstance(answer, dict)
        and not isinstance(answer.get("features"), list)
    ):
        return "the answer has no features"
    return problem


def _envelope(bbox: tuple[float, float, float, float]) -> dict[str, str]:
    return {
        "geometry": ",".join(f"{v:.6f}" for v in bbox),
        "geometryType": "esriGeometryEnvelope",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
    }


def states(bbox: tuple[float, float, float, float], fetcher: Fetcher) -> list[str]:
    """The postal codes of the states a bounding box (in degrees) touches."""
    answer = fetcher.json(
        f"{STATES}/query",
        {**_envelope(bbox), "outFields": "STUSAB", "returnGeometry": "false", "f": "json"},
        name="states",
        check=_features_problem,
    )
    return sorted({str(f["attributes"]["STUSAB"]) for f in answer["features"]})


def latest_years(fetcher: Fetcher) -> dict[str, int]:
    """The most recent year FHWA publishes for each state."""
    answer = fetcher.json(
        SERVICES, {"f": "json"}, name="hpms-services", check=lambda a: _error(a, "FHWA")
    )
    years: dict[str, int] = {}
    for service in answer.get("services", []):
        found = re.fullmatch(r"Hosted/HPMS_FULL_([A-Z]{2})_(\d{4})", str(service.get("name")))
        if found:
            state, year = found[1], int(found[2])
            years[state] = max(year, years.get(state, 0))
    return years


def segments(bbox: tuple[float, float, float, float], fetcher: Fetcher) -> gpd.GeoDataFrame:
    """HPMS road sections with a count in a bounding box, in degrees.

    Columns: ``aadt``, ``f_system`` (the federal functional class), ``route_id``,
    ``data_year`` and ``source``.  Read from each state's own service; if that
    fails, from the national layer.  If both fail, the error gives both reasons.
    """
    try:
        return _state_segments(bbox, fetcher)
    except DownloadError as first:
        log.warning("FHWA's HPMS server failed (%s); reading the national HPMS layer", first)
        try:
            return _national_segments(bbox, fetcher)
        except DownloadError as second:
            raise DownloadError(
                f"HPMS traffic counts: {first}; and the national layer failed too: {second}"
            ) from second


def _pages(
    layer: str, bbox: tuple[float, float, float, float], fetcher: Fetcher, name: str,
    where: str, fields: tuple[str, ...], order: str,
) -> list[gpd.GeoDataFrame]:  # fmt: skip
    """Every page of a layer's sections in the box, as the service sends them."""
    frames = []
    offset = 0
    while True:
        answer = fetcher.json(
            f"{layer}/query",
            {
                **_envelope(bbox),
                "where": where,
                "outFields": ",".join(fields),
                "outSR": "4326",
                "orderByFields": order,
                "resultOffset": str(offset),
                "resultRecordCount": str(PAGE),
                "f": "geojson",
            },
            name=name,
            check=_features_problem,
        )
        features = answer["features"]
        if features:
            frames.append(gpd.GeoDataFrame.from_features(features, crs=4326))
        more = answer.get("exceededTransferLimit") or answer.get("properties", {}).get(
            "exceededTransferLimit"
        )
        if not more:
            return frames
        # A spatial query may send an empty page and still say more follow.
        offset += len(features) or PAGE


def _table(frames: list[gpd.GeoDataFrame]) -> gpd.GeoDataFrame:
    columns = [*FIELDS, "source", "geometry"]
    if not frames:
        return gpd.GeoDataFrame(columns=columns, geometry="geometry", crs=4326)
    found = pd.concat(frames, ignore_index=True)
    found = found[found.geometry.notna() & ~found.geometry.is_empty]
    return gpd.GeoDataFrame(found[columns], geometry="geometry", crs=4326)


def _national_segments(
    bbox: tuple[float, float, float, float], fetcher: Fetcher
) -> gpd.GeoDataFrame:
    """The same sections from the national layer, whose field names are in capitals."""
    fields = tuple(name.upper() for name in FIELDS)
    names = dict(zip(fields, FIELDS, strict=True))
    frames = [
        frame.rename(columns=names)
        for frame in _pages(
            NATIONAL, bbox, fetcher, "hpms-national", "AADT > 0", fields, "OBJECTID"
        )
    ]
    for frame in frames:
        years = pd.to_numeric(frame.data_year, errors="coerce")
        frame["source"] = [
            f"FHWA HPMS national layer {int(year)}"
            if pd.notna(year)
            else "FHWA HPMS national layer"
            for year in years
        ]
    return _table(frames)


def _state_segments(bbox: tuple[float, float, float, float], fetcher: Fetcher) -> gpd.GeoDataFrame:
    years = latest_years(fetcher)
    frames = []
    for state in states(bbox, fetcher):
        if state not in years:
            raise DownloadError(f"FHWA publishes no HPMS layer for {state}")
        layer = f"{SERVICES}/HPMS_FULL_{state}_{years[state]}/FeatureServer/0"
        for frame in _pages(layer, bbox, fetcher, "hpms", "aadt > 0", FIELDS, "objectid"):
            frame["source"] = f"FHWA HPMS {state} {years[state]}"
            frames.append(frame)
    return _table(frames)
