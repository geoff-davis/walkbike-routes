"""A map of a study run: one page per destination, ``out/<destination>/map.html``.

The page shows each run's potential flow (line width), where homes can reach
the destination from (grid squares shaded by travel time), the streets that
are busy under every route-choice preset of a mode and those busy under only
some, the improvement screen's top sections, and where car flow overlaps
the mode's own (walking or cycling; either for driving).  When the study wrote lists for all its destinations
together, ``out/all-destinations/map.html`` shows those, over every
destination's trips added up.  A switcher picks the run; "Print" prints the map at
its current zoom with the key and a summary.

It is a single HTML file with the study's own streets drawn as a background,
so it opens from disk.  ``offline`` also builds the map library (Leaflet,
``report/vendor``) into the page, leaving no link to the internet.
"""

from __future__ import annotations

import html
import json
import logging
import math
import re
from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from functools import partial
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely.geometry import Point, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import polylabel, unary_union

from walkbike_routes.analysis import exposure_factors, screens
from walkbike_routes.analysis.exposure import ALL_DESTINATIONS
from walkbike_routes.analysis.overlap import mode_tiers
from walkbike_routes.analysis.screens import priorities
from walkbike_routes.analysis.turning_roads import read_screen
from walkbike_routes.costs import presets
from walkbike_routes.demand import decay
from walkbike_routes.report import parallel, text
from walkbike_routes.report.scoring import Scored, run_rules, score

if TYPE_CHECKING:
    from walkbike_routes.report.cache import RenderCache
from walkbike_routes.report.text import (
    DRAFT,
    NOT_COUNTS,
    SYNTHETIC,
    from_each,
)
from walkbike_routes.study_context import limit_folder

log = logging.getLogger(__name__)

WGS84 = "EPSG:4326"
CELL_M = 150.0  # catchment grid squares: coarse enough not to show single buildings
TOP_SHARE = 0.10  # "busy": the top tenth of a run's streets with flow
JUNCTION_REACH_M = 1.0  # streets meeting at a junction end within this of its point
OPENING_FLOW_SHARE = 0.05  # the opening view frames streets with this share of the top flow
MARGIN_M = 400.0  # background streets drawn this far beyond the flows and homes
REACH_M = 150.0  # background streets farther than this from any street with trips are faded
STREET_CLASSES = {  # basemap line classes, most important first
    "M": ("motorway", "trunk", "primary", "secondary"),
    "T": ("tertiary",),
    "L": ("residential", "unclassified", "living_street"),
    "S": ("service",),
}
# Characters that could end a <script> block or open an HTML comment inside one,
# and the two line separators JavaScript treats as line ends, as JSON escapes.
SCRIPT_SAFE = {
    "<": "\\u003c",
    ">": "\\u003e",
    "&": "\\u0026",
    " ": "\\u2028",
    " ": "\\u2029",
}
LEAFLET_CSS = '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">'
LEAFLET_JS = (
    '<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>'
)
# The OpenStreetMap tile layer, offered only on the online page.
TILES = 'const TILES="https://tile.openstreetmap.org/{z}/{x}/{y}.png";'
NO_TILES = "const TILES=null;"


def flow_figure(flow: float) -> float:
    """A street's flow to two places, kept between 0 and 0.5 when it lies there, so the
    page still shows a part of a trip as "fewer than 1" (not 0 or 1)."""
    shown = round(flow, 2)
    return min(max(shown, 0.01), 0.49) if 0 < flow < 0.5 else shown


# The map's one-line credit: OpenStreetMap first whenever a credit line names it
# (a real study's streets are its data, and the ODbL asks for the credit on the
# map), then the short name of each other source a credit line names.  Every
# full line is in the side panel.
OSM_CREDIT = "\u00a9 OpenStreetMap contributors"
SHORT_CREDITS = (  # (text a full credit line contains, its short name)
    ("Made-up demo town", "made-up demo town"),
    ("Census Bureau", "U.S. Census Bureau"),
    ("Overture", "Overture Maps"),
    ("FHWA", "FHWA"),
    ("USGS", "USGS"),
    ("(TIMS)", "TIMS"),
    ("(CCRS)", "CCRS"),
)
LOCAL_CREDIT = "local data"  # for any line naming none of the sources above


@dataclass(frozen=True)
class Run:
    """One mode and preset's outputs for a destination."""

    mode: str
    preset: str
    folder: Path
    summary: dict[str, Any]
    main: bool
    # A shorter time limit's view of the run: its folder is inside the run's,
    # and the routes (the same at every limit) stay in ``routes_folder``.
    limit: float | None = None
    routes_folder: Path | None = None

    @property
    def id(self) -> str:
        return f"{self.mode}-{self.preset}{_at(self.limit)}"

    @property
    def agreement_key(self) -> str:
        """Runs are compared for agreement with the mode's other runs at the same limit."""
        return f"{self.mode}{_at(self.limit)}"


def _at(limit: float | None) -> str:
    return "" if limit is None else f"@{limit:g}"


def limit_folders(folder: Path, listed: set[Path]) -> list[Path]:
    """A run's shorter-limit folders this run wrote, shortest first."""
    found = {
        p.parent for p in listed if p.parent.parent == folder and p.parent.name.startswith("limit-")
    }
    return sorted(found, key=lambda sub: float(sub.name.removeprefix("limit-")))


def _limit_views(runs: list[Run], listed: set[Path], study: Mapping[str, Any]) -> list[Run]:
    """Each run's views at the shorter limits, each read from its own summary."""
    views = []
    for run in runs:
        for sub in limit_folders(run.folder, listed):
            if sub / "summary.csv" not in listed:
                continue
            read = pd.read_csv(sub / "summary.csv", dtype={"destination_id": str, "mode": str,
                                                           "preset": str})  # fmt: skip
            row = with_homes_counted(read, study).iloc[0]
            views.append(
                Run(run.mode, run.preset, sub, _clean({str(k): v for k, v in row.items()}),
                    run.main, limit=float(row["time_cap_min"]), routes_folder=run.folder)
            )  # fmt: skip
    return views


def read_summary(out: Path) -> pd.DataFrame:
    """A run's ``summary.csv``, each destination's main run first."""
    # Identifiers stay text: a destination "001" is not the number 1.
    # (Nor is "NA" missing.)
    ids = ["destination_id", "mode", "preset"]
    summary = pd.read_csv(out / "summary.csv")
    summary[ids] = pd.read_csv(out / "summary.csv", usecols=ids, dtype=str, keep_default_na=False)[
        ids
    ]
    study = json.loads((out / "manifest.json").read_text())["settings"]
    return in_order(with_homes_counted(summary, study))


def with_homes_counted(
    summary: pd.DataFrame, study: Mapping[str, Any], none: object = math.nan
) -> pd.DataFrame:
    """``summary`` with each row's ``homes_counted`` words, made from the run's settings.

    The column goes after ``weight_unit``, where runs before format 3 saved
    it; ``none`` stands for a destination with no area of its own ("" as text).
    """
    words = [text.homes_counted(study, str(d)) for d in summary.destination_id]
    found = summary.copy()
    found.insert(
        list(found.columns).index("weight_unit") + 1,
        "homes_counted",
        pd.Series([w or none for w in words], index=summary.index, dtype=object),
    )
    return found


@dataclass(frozen=True)
class _Inputs:
    """What every map of a run is drawn from."""

    manifest: dict[str, Any]
    summary: pd.DataFrame
    links: gpd.GeoDataFrame
    homes: gpd.GeoDataFrame
    destinations: gpd.GeoDataFrame
    listed: set[Path]
    outlines: gpd.GeoDataFrame | None
    to_degrees: Transformer
    scored: Scored  # the risk lists and overlap, by the path each would have in the run


def _inputs(out: Path, scored: Scored | None = None) -> _Inputs:
    manifest = json.loads((out / "manifest.json").read_text())
    summary = read_summary(out)
    links = gpd.read_parquet(out / "links.parquet")
    homes = gpd.read_parquet(out / "homes.parquet")
    destinations = gpd.read_parquet(out / "destinations.parquet")
    # Only files this run wrote: a rerun into the same folder leaves old ones.
    listed = {out / name for name in manifest["files"]}
    outlines = (
        gpd.read_parquet(out / "outlines.parquet") if out / "outlines.parquet" in listed else None
    )
    to_degrees = Transformer.from_crs(links.crs, 4326, always_xy=True)
    if scored is None:
        scored = score(out, manifest)
    return _Inputs(
        manifest, summary, links, homes, destinations, listed, outlines, to_degrees, scored
    )


def _saved(cache: RenderCache | None, name: str, compute: Callable[[], Any]) -> Any:
    """Page data from the run's saved figures when there is a cache, else worked out."""
    return compute() if cache is None else cache.data(name, compute)


def _destination_data(out: Path, got: _Inputs, destination_id: str) -> dict[str, Any]:
    """One destination's page data, before the crash layers are added."""
    summary, listed, outlines = got.summary, got.listed, got.outlines
    rows = summary[summary.destination_id.astype(str).eq(destination_id)]
    runs, seen = [], set()
    for row in rows.to_dict("records"):
        mode, preset = str(row["mode"]), str(row["preset"])
        runs.append(
            Run(mode, preset, out / destination_id / f"{mode}-{preset}",
                _clean({str(k): v for k, v in row.items()}), main=mode not in seen)
        )  # fmt: skip
        seen.add(mode)
    runs += _limit_views(runs, listed, got.manifest["settings"])
    destinations = got.destinations
    target = destinations[destinations.destination_id.astype(str).eq(destination_id)]
    drawn = (
        None
        if outlines is None
        else outlines[outlines.destination_id.astype(str).eq(destination_id)]
    )
    return page_data(
        destination_id, runs, got.links, got.homes, target, out / destination_id, listed, drawn,
        scored=got.scored, said=exposure_factors.wording(got.manifest),
    )  # fmt: skip


def _each_destination_data(
    out: Path, got: _Inputs, ids: list[str], cache: RenderCache | None, jobs: int
) -> dict[str, dict[str, Any]]:
    """Each destination's page data, by id in ``ids``' order: saved data where the
    cache has it, the rest worked out ``jobs`` destinations at once.

    Only this process reads and writes the cache; the workers only work out.
    """
    found: dict[str, dict[str, Any]] = {}
    if cache is not None:
        for destination_id in ids:
            try:
                found[destination_id] = cache.data(f"destination-{destination_id}", _not_saved)
            except _NotSavedError:
                pass
    missing = [d for d in ids if d not in found]
    # Each destination's own lists only: a worker is sent those, not every one's.
    lists: dict[str, dict[Path, gpd.GeoDataFrame]] = defaultdict(dict)
    for path, table in got.scored.items():
        if path.is_relative_to(out) and path != out:
            lists[path.relative_to(out).parts[0]][path] = table
    worked = parallel.each(
        _own_destination_data,
        [(d, (out, d, lists.get(d, {}))) for d in missing],
        jobs=jobs,
        setup=partial(_inputs, out, {}),
        doing="drawing the map of",
        local=got,
    )
    for destination_id, data in zip(missing, worked, strict=True):
        name = f"destination-{destination_id}"
        found[destination_id] = data if cache is None else cache.data(name, partial(_as_is, data))
    return {d: found[d] for d in ids}


class _NotSavedError(Exception):
    """Page data the cache has not saved: raised to ask it without working any out."""


def _not_saved() -> Any:
    raise _NotSavedError


def _as_is(data: Any) -> Any:
    return data


def _own_destination_data(
    got: _Inputs, item: tuple[Path, str, Mapping[Path, gpd.GeoDataFrame]]
) -> dict[str, Any]:
    """One destination's page data, from the run's inputs and that destination's lists."""
    out, destination_id, lists = item
    return _destination_data(out, replace(got, scored=lists), destination_id)


def site_maps(
    out: Path,
    files: Mapping[str, str],
    joint: str,
    *,
    offline: bool = False,
    scored: Scored | None = None,
    crash_layers: bool = False,
    cache: RenderCache | None = None,
    jobs: int = 1,
) -> tuple[str, dict[str, str], dict[str, str]]:
    """The maps a site export publishes: every destination together, or the
    only one; then each destination in ``files`` that has runs, by id; then
    the credit of each crash layer the maps draw, by its name.

    The crash layers come from crash records, so the maps leave them out
    unless ``crash_layers`` says the study's author allows them; then each map
    draws those the run has and credits them.

    ``files`` names each destination's page and ``joint`` the joint map's, all
    in one folder: the pages' Destination menus link to each other by them.
    ``jobs`` destinations' page data are worked out at once.
    """
    got = _inputs(out, scored)
    crashes = (
        _saved(cache, "crash", lambda: _crash_layers(out, got)) if crash_layers else NO_CRASH_LAYERS
    )
    credits = crash_credits(crashes)
    manifest = _crediting(got.manifest, credits)
    run_ids = set(got.summary.destination_id.astype(str))
    shown = {d: name for d, name in files.items() if d in run_ids}
    data = _saved(cache, "combined", lambda: combined_page_data(
        out, got.summary, got.links, got.destinations, got.listed, got.outlines, got.scored,
        exposure_factors.wording(got.manifest),
    ))  # fmt: skip
    menu = _menu(got, joint if data is not None else None, shown)
    if data is not None:
        data = {**data, "name": _joint_name(got)}
    each = _each_destination_data(out, got, list(shown), cache, jobs)
    own = {
        d: page(
            {
                **each[d],
                **crashes,
                "pages": _pages(menu, d),
            },  # fmt: skip
            manifest,
            offline=offline,
        )
        for d in shown
    }
    if data is None:
        first = str(got.summary.destination_id.iloc[0])
        if first in own:
            return own[first], own, credits
        data = _saved(cache, f"destination-{first}", lambda: _destination_data(out, got, first))
    together = {**data, **crashes, "pages": _pages(menu, ALL_DESTINATIONS)}
    return page(together, manifest, offline=offline), own, credits


# A page's crash layers when it draws none.
NO_CRASH_LAYERS: dict[str, Any] = {"crash": [], "crashYears": None, "crashes": [], "unusual": []}


def _crash_layers(out: Path, got: _Inputs) -> dict[str, Any]:
    """The crash layers a run's maps draw, as page data: empty where it has none."""
    return {
        "crash": crash_points(out, got.listed, got.to_degrees),
        "crashYears": forecast_years(out, got.listed),
        "crashes": recorded_points(out, got.listed, got.to_degrees),
        "unusual": unusual_points(out, got.listed, got.to_degrees),
    }


def crash_credits(layers: Mapping[str, Any]) -> dict[str, str]:
    """The credit of each crash layer a page with these layers draws, by its name."""
    drawn = {
        "forecast": layers["crash"],
        "recorded": layers["crashes"],
        "unusual": layers["unusual"],
    }
    return {name: text.CRASH_CREDITS[name] for name, rows in drawn.items() if rows}


def crash_credit_lines(credits: Mapping[str, str]) -> list[str]:
    """The credit lines of a page drawing these crash layers: each layer's, then
    whose records they are made from; none for a page that draws no crash layer."""
    return [*credits.values(), *text.CRASH_RECORD_CREDITS] if credits else []


def _crediting(manifest: dict[str, Any], credits: Mapping[str, str]) -> dict[str, Any]:
    """The manifest with the crash layers' credits after its own sources."""
    if not credits:
        return manifest
    return {**manifest, "sources": [*manifest["sources"], *crash_credit_lines(credits)]}


def _menu(got: _Inputs, joint: str | None, own: Mapping[str, str]) -> list[tuple[str, str, str]]:
    """The pages a reader can switch between, as (id, name, address from any
    other of them): the all-destinations map first, when there is one (``joint``
    is its address), then each destination in ``own``, in the run's order."""
    destinations = got.destinations
    names = dict(
        zip(
            destinations.destination_id.astype(str),
            destinations.get("name", destinations.destination_id).astype(str),
            strict=True,
        )
    )
    menu = [] if joint is None else [(ALL_DESTINATIONS, _joint_name(got), joint)]
    for destination_id in dict.fromkeys(got.summary.destination_id.astype(str)):
        if destination_id in own:
            menu.append(
                (destination_id, names.get(destination_id, destination_id), own[destination_id])
            )
    return menu


def _joint_name(got: _Inputs) -> str:
    """The combined map's name, from the kinds of destination the study gives."""
    listed = got.manifest.get("settings", {}).get("destinations") or []
    return text.joint_name(d.get("category") for d in listed)


def _pages(menu: list[tuple[str, str, str]], current: str) -> list[dict[str, str | None]]:
    """The Destination menu of the page ``current``: each page's id, name and
    address, with no address for the page itself.  Empty when there is nowhere
    else to go, or when the page is not one of them."""
    if len(menu) < 2 or not any(page_id == current for page_id, _, _ in menu):
        return []
    return [
        {"id": page_id, "name": name, "href": None if page_id == current else href}
        for page_id, name, href in menu
    ]


def build_maps(
    out: Path,
    *,
    offline: bool = False,
    scored: Scored | None = None,
    cache: RenderCache | None = None,
    jobs: int = 1,
) -> list[Path]:
    """Write ``map.html`` for each destination in a run folder; return the paths.

    ``scored`` is the run's :func:`~walkbike_routes.report.scoring.score`, when
    the caller has it already.  ``jobs`` destinations' page data are worked out
    at once.
    """
    got = _inputs(out, scored)
    summary, listed = got.summary, got.listed
    crashes_too = _saved(cache, "crash", lambda: _crash_layers(out, got))
    # A map that draws a crash layer credits it.
    manifest = _crediting(got.manifest, crash_credits(crashes_too))
    together = _saved(cache, "combined", lambda: combined_page_data(
        out, summary, got.links, got.destinations, listed, got.outlines, got.scored,
        exposure_factors.wording(got.manifest),
    ))  # fmt: skip
    # Each page is map.html in its own folder beside the others.
    ids = list(dict.fromkeys(summary.destination_id.astype(str)))
    menu = _menu(
        got,
        None if together is None else f"../{ALL_DESTINATIONS}/map.html",
        {d: f"../{d}/map.html" for d in ids},
    )
    written = []
    each = _each_destination_data(out, got, ids, cache, jobs)
    for destination_id, data in each.items():
        path = out / destination_id / "map.html"
        path.write_text(
            page(
                {**data, **crashes_too, "pages": _pages(menu, destination_id)},
                manifest,
                offline=offline,
            )
        )
        written.append(path)
    if together is not None:
        together = {**together, "name": _joint_name(got)}
        path = out / ALL_DESTINATIONS / "map.html"
        path.parent.mkdir(exist_ok=True)  # the run writes nothing there
        path.write_text(
            page(
                {**together, **crashes_too, "pages": _pages(menu, ALL_DESTINATIONS)},
                manifest,
                offline=offline,
            )
        )
        written.append(path)
    return written


def crash_points(out: Path, listed: set[Path], to_degrees: Transformer) -> list[list[Any]]:
    """The run's forecast crash corners for the map: latitude, longitude, the
    forecast's rank, expected and recorded bike crashes, and the streets."""
    path = out / "crash_forecast.parquet"
    if path not in listed:
        return []
    read = gpd.read_parquet(path)
    lons, lats = to_degrees.transform(read.geometry.x.to_numpy(), read.geometry.y.to_numpy())
    return [
        [round(float(lat), 6), round(float(lon), 6), _finite(rank, 0), _finite(expected, 3),
         _finite(observed, 0), str(streets)]
        for lat, lon, rank, expected, observed, streets in zip(
            lats, lons, read["rank"], read.expected_bike_crashes, read.observed_bike_crashes,
            read.streets, strict=True,
        )
    ]  # fmt: skip


def unusual_points(out: Path, listed: set[Path], to_degrees: Transformer) -> list[list[Any]]:
    """The run's corners with unusually many bike crashes for the map, the most
    extra crashes first: latitude, longitude, the bike crashes recorded, what a
    corner like it would usually have, and the streets.

    They are the forecast's corners its author marked; a forecast without the
    mark, or a run from before the mark was read, has none.
    """
    path = out / "crash_forecast.parquet"
    if path not in listed:
        return []
    read = gpd.read_parquet(path)
    if "unusual" not in read or "background_bike_crashes" not in read:
        return []
    read = read[read.unusual.astype(bool)]
    extra = (read.expected_bike_crashes - read.background_bike_crashes).fillna(0.0)
    read = read.assign(extra=extra).sort_values("extra", ascending=False, kind="stable")
    lons, lats = to_degrees.transform(read.geometry.x.to_numpy(), read.geometry.y.to_numpy())
    return [
        # The usual figure is not rounded: the page says "fewer than 0.1" below 0.05,
        # and a figure rounded up to 0.05 here would be on the wrong side of that.
        [round(float(lat), 6), round(float(lon), 6), _finite(observed, 0), _unrounded(usual),
         _finite(more, 3), str(streets)]
        for lat, lon, observed, usual, more, streets in zip(
            lats, lons, read.observed_bike_crashes, read.background_bike_crashes, read.extra,
            read.streets, strict=True,
        )
    ]  # fmt: skip


def forecast_years(out: Path, listed: set[Path]) -> list[int] | None:
    """The years the forecast's expected crashes cover, [first, last], if known."""
    path = out / "crash_forecast.parquet"
    if path not in listed:
        return None
    read = pd.read_parquet(path, columns=None)
    if read.empty or "first_year" not in read or read.first_year.isna().all():
        return None  # a forecast from before the years were recorded, or none given
    return [int(read.first_year.iloc[0]), int(read.last_year.iloc[0])]


def recorded_points(out: Path, listed: set[Path], to_degrees: Transformer) -> list[list[Any]]:
    """The run's police-recorded bike crashes for the map, one row per place:
    latitude, longitude and its crashes (year, severity, the rider's age
    group), worst first.  Many crashes share a point, often a corner's
    centre; one dot each would hide all but the top one.  The places with
    the worst crashes come last, to be drawn on top."""
    path = out / "recorded_crashes.parquet"
    if path not in listed:
        return []
    read = gpd.read_parquet(path)  # worst last
    lons, lats = to_degrees.transform(read.geometry.x.to_numpy(), read.geometry.y.to_numpy())
    places: dict[tuple[float, float], list[list[Any]]] = {}
    worst: dict[tuple[float, float], int] = {}
    for order, (lat, lon, year, severity, rider) in enumerate(
        zip(lats, lons, read.year, read.severity, read.rider, strict=True)
    ):
        key = (round(float(lat), 6), round(float(lon), 6))
        crash = [int(year) if pd.notna(year) else None, str(severity), str(rider)]
        places.setdefault(key, []).insert(0, crash)
        worst[key] = order
    return [[lat, lon, places[(lat, lon)]] for lat, lon in sorted(places, key=worst.__getitem__)]


def in_order(summary: pd.DataFrame) -> pd.DataFrame:
    """The summary with each destination's modes as walking, cycling, driving.

    Destinations keep their order, and so do a mode's presets: its first is its main one.
    """
    place = {d: i for i, d in enumerate(dict.fromkeys(summary.destination_id))}
    keyed = summary.assign(
        _place=summary.destination_id.map(place), _mode=summary["mode"].map(text.mode_rank)
    )
    return keyed.sort_values(["_place", "_mode"], kind="stable").drop(columns=["_place", "_mode"])


def _flow_words(unit: object, curve: object) -> dict[str, Any]:
    """Who a run's flows count, as the page's headings and sentences say it."""
    words, is_decayed = text.unit_words(unit), text.decayed(curve)
    return {
        "unit": words,
        "flow_heading": text.flow_heading(words, is_decayed),
        "flow_words": text.flow_words(words, is_decayed),
    }


def combined_page_data(
    out: Path,
    summary: pd.DataFrame,
    links: gpd.GeoDataFrame,
    destinations: gpd.GeoDataFrame,
    listed: set[Path],
    outlines: gpd.GeoDataFrame | None = None,
    scored: Scored | None = None,
    said: exposure_factors.Wording = exposure_factors.PLAIN,
) -> dict[str, Any] | None:
    """The page for every destination together, or None when the run has no such lists.

    Each mode's line widths are the destinations' main-run flows added up; the
    places are the all-destinations exposure lists, each saying how many of
    its people come from each destination.
    """
    scored = scored or {}
    folder = out / ALL_DESTINATIONS
    lists = set(scored)
    folders = sorted(
        {p.parent for p in lists if p.parent.parent == folder},
        key=lambda run: (text.mode_rank(run.name.partition("-")[0]), run.name),
    )
    # A destination of that name holds its own runs there, and no lists are made.
    if not folders or summary.destination_id.astype(str).eq(ALL_DESTINATIONS).any():
        return None
    to_degrees = Transformer.from_crs(links.crs, WGS84, always_xy=True)
    ids = list(dict.fromkeys(summary.destination_id.astype(str)))
    names = destinations.get("name", destinations.destination_id).astype(str)
    labels = dict(zip(destinations.destination_id.astype(str), names, strict=True))
    shapes: dict[str, BaseGeometry] = {}
    totals: dict[str, dict[str, float]] = {}
    # Each run, then its views at shorter limits: (id, run folder, limit, lists folder).
    views: list[tuple[str, Path, float | None, Path]] = []
    for run in folders:
        views.append((run.name, run, None, run))
        for sub in limit_folders(run, lists):
            minutes = float(sub.name.removeprefix("limit-"))
            views.append((f"{run.name}{_at(minutes)}", run, minutes, sub))
    for name, run, limit, _ in views:
        total: dict[str, float] = defaultdict(float)
        for destination_id in ids:
            path = out / destination_id / run.name
            path = (path if limit is None else path / f"limit-{limit:g}") / "flows.parquet"
            if path not in listed:
                continue
            frame = gpd.read_parquet(path)
            used = frame[frame.potential_flow.gt(0)]
            for edge_id, flow, line in zip(used.physical_edge_id.astype(str),
                                           used.potential_flow, used.geometry, strict=True):  # fmt: skip
                total[edge_id] += float(flow)
                shapes.setdefault(edge_id, line)
        totals[name] = total
    order = sorted(shapes)
    position = {edge_id: i for i, edge_id in enumerate(order)}
    street_names = dict(
        zip(links.link_id.astype(str), links.name.fillna("").astype(str), strict=True)
    )
    run_data = []
    for name, run, limit, where in views:
        mode, _, preset = run.name.partition("-")
        rows = summary[summary["mode"].astype(str).eq(mode) & summary.preset.astype(str).eq(preset)]
        units = set(rows.weight_unit.astype(str)) if "weight_unit" in rows else set()
        curves = rows.get("decay_curve", pd.Series(dtype=str))
        every_decayed = bool(len(curves)) and bool(curves.map(text.decayed).all())
        words = _flow_words(units.pop() if len(units) == 1 else "", "all" if every_decayed else "")
        title, source, short = _preset(mode, preset)
        # A full view's cap is the destinations' own, as each destination's page has
        # it, so a shorter view showing its barriers can say which limit they are from.
        caps = pd.to_numeric(rows.get("time_cap_min", pd.Series(dtype=float)), errors="coerce")
        cap = limit if limit is not None else (float(caps.max()) if caps.notna().any() else None)
        run_data.append(
            {
                "id": name, "mode": mode, "preset": preset, "label": short, "main": True, "title": title,
                "source": source, "doc": text.model_doc(mode, preset), "limit": limit, "agree": f"{mode}{_at(limit)}",
                "summary": {"weight_unit": words["unit"], "time_cap_min": cap}, **words,
                "flow": [[position[e], flow_figure(f)] for e, f in sorted(totals[name].items())],
                "cells": [],
                # Each destination's barriers at this limit, added up.
                "screen": _combined_screen(
                    out, run.name, ids, listed, to_degrees, labels, limit
                ),
                "screened": any(p in listed for p in _screen_paths(out, run.name, ids, limit)),
                **_exposure(where, to_degrees, scored, labels, said),
            }
        )  # fmt: skip
    shown = destinations[destinations.destination_id.astype(str).isin(ids)]
    places = unary_union(list(shown.geometry))
    drawn = gpd.GeoSeries([shapes[e] for e in order], crs=links.crs) if order else links.geometry
    first = totals[folders[0].name]
    flow = gpd.GeoDataFrame(
        {"potential_flow": [first.get(e, 0.0) for e in order]},
        geometry=[shapes[e] for e in order], crs=links.crs,
    )  # fmt: skip
    west, south, east, north = opening_view(flow, None, links.iloc[:0], places, drawn)
    box_ = box(*(drawn.total_bounds + np.array([-MARGIN_M, -MARGIN_M, MARGIN_M, MARGIN_M])))
    lines, street_labels = basemap(
        links[links.intersects(box_)], to_degrees, drawn if order else None
    )
    w, s_ = to_degrees.transform(west, south)
    e, n = to_degrees.transform(east, north)
    kept = (
        outlines[outlines.destination_id.astype(str).isin(ids)].drop_duplicates("name")
        if outlines is not None
        else None
    )
    return {
        "id": ALL_DESTINATIONS,
        "name": text.ALL_DESTINATIONS,
        "combined": [labels.get(d, d) for d in ids],
        # Their ids, in the same order: names may be shared, ids are not.
        "combined_ids": ids,
        "outline": _outline(shown.geometry.iloc[0], to_degrees),
        # Each shape with its own name, whatever order the two tables list them in.
        "places": [
            {**_outline(shape, to_degrees), "id": d, "name": labels.get(d, d)}
            for d, shape in zip(shown.destination_id.astype(str), shown.geometry, strict=True)
        ],
        "outlines": [
            _outline_entry(name, served, shape, to_degrees)
            for name, served, shape in (
                [] if kept is None else zip(kept.name, kept.served, kept.geometry, strict=True)
            )
        ],
        "entrances": _entrances(
            sorted({out / d / r.name for d in ids for r in folders}),
            to_degrees,
            lambda path: path in listed,
        ),  # fmt: skip
        "edges": {
            "g": [_line(shapes[e], to_degrees) for e in order],
            "n": [street_names.get(e, "") for e in order],
        },
        "runs": run_data,
        "glossary": text.GLOSSARY,
        "repo": text.REPO,
        "docs": text.MAP_DOCS,
        "agreement": {},
        "overlap": {},
        "cells": [],
        "bounds": [[round(s_, 5), round(w, 5)], [round(n, 5), round(e, 5)]],
        "streets": lines,
        "labels": street_labels,
    }


def page_data(
    destination_id: str,
    runs: list[Run],
    links: gpd.GeoDataFrame,
    homes: gpd.GeoDataFrame,
    target: gpd.GeoDataFrame,
    folder: Path,
    listed: set[Path] | None = None,
    shown: gpd.GeoDataFrame | None = None,
    *,
    scored: Scored | None = None,
    said: exposure_factors.Wording = exposure_factors.PLAIN,
) -> dict[str, Any]:
    """Everything the page draws, in latitude and longitude.

    ``shown`` holds the destination's outlines, such as its attendance area,
    and ``scored`` the run's risk lists and overlap.
    """
    scored = scored or {}
    to_degrees = Transformer.from_crs(links.crs, WGS84, always_xy=True)

    def found(path: Path) -> bool:
        return path in listed if listed is not None else path.exists()

    flows = {run.id: gpd.read_parquet(run.folder / "flows.parquet") for run in runs}
    # The overlap at the full limit (key "") and at each shorter one the runs show.
    overlaps: dict[str, gpd.GeoDataFrame] = {}
    for key, where in [("", folder)] + [
        (f"{m:g}", folder / f"limit-{m:g}")
        for m in sorted({r.limit for r in runs if r.limit is not None})
    ]:
        if where / "overlap.parquet" in scored:
            overlaps[key] = scored[where / "overlap.parquet"]

    # Streets drawn: any with flow in a run, or in an overlap tier.  Each is stored
    # once and runs refer to it by position.
    shapes: dict[str, BaseGeometry] = {}
    for frame in flows.values():
        used = frame[frame.potential_flow.gt(0)]
        for edge_id, line in zip(used.physical_edge_id.astype(str), used.geometry, strict=True):
            shapes.setdefault(edge_id, line)
    # Each mode's view shows its own overlap: walking from walking trips, cycling
    # from cycling trips, driving the combined one.
    tiers: dict[str, dict[str, dict[str, str]]] = {}
    for mode in dict.fromkeys(run.mode for run in runs):
        for key, overlap in overlaps.items():
            tier = mode_tiers(overlap, mode)
            tiered = overlap[tier.ne("")]
            found_here = tiers.setdefault(mode, {}).setdefault(key, {})
            for edge_id, line, label in zip(
                tiered.physical_edge_id.astype(str), tiered.geometry, tier[tier.ne("")], strict=True
            ):
                shapes.setdefault(edge_id, line)
                found_here[edge_id] = str(label)
    order = sorted(shapes)
    position = {edge_id: i for i, edge_id in enumerate(order)}
    names = dict(zip(links.link_id.astype(str), links.name.fillna("").astype(str), strict=True))
    edges = {
        "g": [_line(shapes[e], to_degrees) for e in order],
        "n": [names.get(e, "") for e in order],
    }

    read: dict[Path, pd.DataFrame] = {}
    for run in runs:
        where = run.routes_folder or run.folder
        if where not in read:
            read[where] = pd.read_parquet(where / "routes.parquet")
    routes = {run.id: read[run.routes_folder or run.folder] for run in runs}
    routed = set().union(*(set(r.origin_id.astype(str)) for r in routes.values()))
    homes = homes[homes.home_id.astype(str).isin(routed)]
    cells, cell_index = _cells(homes, to_degrees)
    run_data = []
    for run in runs:
        frame = flows[run.id]
        used = frame[frame.potential_flow.gt(0)]
        preset = _preset(run.mode, run.preset)
        run_data.append(
            {
                "id": run.id,
                "mode": run.mode,
                "preset": run.preset,
                "label": preset[2],
                "main": run.main,
                "limit": run.limit,
                "agree": run.agreement_key,
                "title": preset[0],
                "source": preset[1],
                "doc": text.model_doc(run.mode, run.preset),
                "summary": run.summary,
                **_flow_words(run.summary.get("weight_unit"), run.summary.get("decay_curve")),
                "flow": [
                    [position[str(e)], flow_figure(float(f))]
                    for e, f in zip(used.physical_edge_id, used.potential_flow, strict=True)
                ],
                "cells": catchment(routes[run.id], cell_index),
                "screen": _screen(
                    folder.parent, run.folder / "screen.parquet", to_degrees, found, flows[run.id]
                ),
                # Whether the run worked barriers out for this view (it may have found none).
                "screened": found(run.folder / "screen.parquet"),
                **_exposure(run.folder, to_degrees, scored, said=said),
            }
        )
    agreement = {
        key: {tier: [position[e] for e in sorted(ids)] for tier, ids in found.items()}
        for key, found in busy_agreement(
            {run.id: (run.agreement_key, flows[run.id]) for run in runs}
        ).items()
    }
    shape = target.geometry.iloc[0]
    entrances = _entrances([run.folder for run in runs if run.limit is None], to_degrees, found)
    drawn = gpd.GeoSeries([shapes[e] for e in order], crs=links.crs) if order else links.geometry
    west, south, east, north = opening_view(
        flows[runs[0].id] if runs else None,
        routes[runs[0].id] if runs else None,
        homes,
        shape,
        drawn,
    )
    # The background streets: those near what is drawn, flows or homes.
    reach = [drawn.total_bounds] + ([homes.total_bounds] if not homes.empty else [])
    box_ = box(
        min(b[0] for b in reach) - MARGIN_M, min(b[1] for b in reach) - MARGIN_M,
        max(b[2] for b in reach) + MARGIN_M, max(b[3] for b in reach) + MARGIN_M,
    )  # fmt: skip
    w, s_ = to_degrees.transform(west, south)
    e, n = to_degrees.transform(east, north)
    lines, labels = basemap(links[links.intersects(box_)], to_degrees, drawn if order else None)
    return {
        "id": destination_id,
        "name": str(target.name.iloc[0]) if "name" in target else destination_id,
        "outline": _outline(shape, to_degrees),
        "outlines": [
            _outline_entry(name, served, shape, to_degrees)
            for name, served, shape in (
                []
                if shown is None
                else zip(shown.name, shown.served, shown.geometry, strict=True)  # in the run's CRS
            )
        ],
        "entrances": entrances,
        "edges": edges,
        "runs": run_data,
        "glossary": text.GLOSSARY,
        "repo": text.REPO,
        "docs": text.MAP_DOCS,
        "agreement": agreement,
        # Keyed by mode, then time limit: "" for the full one, else its minutes
        # as the page writes them.
        "overlap": {
            mode: {
                key: [[position[e], t] for e, t in sorted(found.items())]
                for key, found in by_limit.items()
            }
            for mode, by_limit in tiers.items()
        },
        "cells": cells,
        "bounds": [[round(s_, 5), round(w, 5)], [round(n, 5), round(e, 5)]],
        "streets": lines,
        "labels": labels,
    }


def opening_view(
    flow: gpd.GeoDataFrame | None,
    routes: pd.DataFrame | None,
    homes: gpd.GeoDataFrame,
    destination: BaseGeometry,
    drawn: gpd.GeoSeries,
) -> tuple[float, float, float, float]:
    """Where the page opens, for the run shown first: west, south, east, north.

    It frames the destination, the homes within the time limit (the shaded
    squares) and the streets carrying at least a twentieth of the busiest
    street's flow.  Faint flows from far-off homes are left outside, or
    the shaded area would open as a speck.  With none of those, every
    street drawn is framed.
    """
    parts: list[BaseGeometry] = [destination]
    if flow is not None and not flow.empty and float(flow.potential_flow.max()) > 0:
        top = float(flow.potential_flow.max())
        parts.extend(flow.geometry[flow.potential_flow.ge(top * OPENING_FLOW_SHARE)])
    if routes is not None and "within_time_limit" in routes:
        # Car runs hold both directions; the squares shade the trip there, so this does too.
        if "direction" in routes and routes.direction.eq("to_destination").any():
            routes = routes[routes.direction.eq("to_destination")]
        within = routes.within_time_limit.fillna(False).astype(bool)
        near = set(routes.origin_id[within].astype(str))
        parts.extend(homes.geometry[homes.home_id.astype(str).isin(near)])
    framed = gpd.GeoSeries(parts, crs=drawn.crs)
    width, height = (framed.total_bounds[2:] - framed.total_bounds[:2]).tolist()
    if len(parts) == 1 or (width < 1 and height < 1):
        framed = drawn
    west, south, east, north = (float(v) for v in framed.total_bounds)
    return west, south, east, north


def busy_agreement(runs: dict[str, tuple[str, pd.DataFrame]]) -> dict[str, dict[str, set[str]]]:
    """For each mode run under two or more presets, its busy streets by agreement.

    Runs are grouped by the key given with each, the mode or the mode at a limit.

    A street is busy in a run when its flow is in the top ``TOP_SHARE`` of the
    streets with any flow there.  ``every`` holds the streets busy in every
    run of the mode, ``some`` those busy in at least one but not all.
    """
    by_mode: dict[str, list[set[str]]] = {}
    for mode, frame in runs.values():
        flow = frame.set_index(frame.physical_edge_id.astype(str)).potential_flow
        flow = flow[flow.gt(0)]
        busy: set[str] = set()
        if not flow.empty:
            threshold = float(np.quantile(flow.to_numpy(), 1 - TOP_SHARE))
            busy = set(flow.index[flow.ge(threshold)])
        by_mode.setdefault(mode, []).append(busy)
    result = {}
    for mode, sets in by_mode.items():
        if len(sets) < 2:
            continue
        every = set.intersection(*sets)
        result[mode] = {"every": every, "some": set.union(*sets) - every}
    return result


def catchment(routes: pd.DataFrame, cell_index: pd.Series) -> list[list[Any]]:
    """Each grid square's weight and weighted median travel time, in minutes.

    ``cell_index`` maps a home to its square.  Car runs count the trip to the
    destination.  A home with no route counts as never arriving, so a square
    whose median home cannot get there has ``None``.  Squares with no weight
    are left out.  Rows are ``[square, minutes or None, weight]``.
    """
    if "direction" in routes and routes.direction.eq("to_destination").any():
        routes = routes[routes.direction.eq("to_destination")]
    minutes = (routes.total_travel_time_s / 60.0).where(routes.route_reachable.astype(bool))
    frame = pd.DataFrame(
        {
            "cell": routes.origin_id.astype(str).map(cell_index),
            "minutes": minutes.fillna(math.inf).to_numpy(),
            "weight": routes.demand_weight.fillna(0).to_numpy(dtype=float),
        }
    ).dropna(subset=["cell"])
    rows = []
    for cell, group in frame[frame.weight.gt(0)].groupby("cell", sort=True):
        group = group.sort_values("minutes", kind="stable")
        total = float(group.weight.sum())
        middle = float(group.minutes.iloc[int(np.searchsorted(group.weight.cumsum(), total / 2))])
        rows.append(
            [int(str(cell)), round(middle, 3) if math.isfinite(middle) else None, round(total, 1)]
        )
    return rows


def basemap(
    links: gpd.GeoDataFrame, to_degrees: Transformer, trips: gpd.GeoSeries | None = None
) -> tuple[dict[str, list[Any]], list[list[Any]]]:
    """Street lines by class and street-name labels, in latitude and longitude.

    With ``trips``, the streets carrying modelled trips, a street farther than
    ``REACH_M`` from all of them is beyond any trip's reach: its line goes under
    its class's key in lower case (the page fades it) and its label ends in 1.
    Labels come most important first: by class, then the longest line.
    """
    highway = links.highway.fillna("").astype(str)
    kind = pd.Series("P", index=links.index)
    for key, classes in reversed(list(STREET_CLASSES.items())):
        kind[highway.isin(classes)] = key
    near = np.ones(len(links), dtype=bool)
    if trips is not None and not trips.empty and not links.empty:
        hit = trips.sindex.query(links.geometry, predicate="dwithin", distance=REACH_M)[0]
        near[:] = False
        near[hit] = True
    lines: dict[str, list[Any]] = {key: [] for key in "MTLSPmtlsp"}
    # Each square's label: the most important class first, then the longest line in it.
    rank = {key: i for i, key in enumerate(STREET_CLASSES)}
    labels: dict[tuple[str, int, int], tuple[tuple[int, float], list[Any]]] = {}
    names = links.name.fillna("").astype(str)
    for line, name, key, close in zip(links.geometry, names, kind, near, strict=True):
        lines[key if close else key.lower()].append(_line(line, to_degrees))
        if not (name and key != "P" and line.length > 40):
            continue
        middle = line.interpolate(0.5, normalized=True)
        cell = (name, int(middle.x // 300), int(middle.y // 300))
        priority = (rank[key], -line.length)
        if cell in labels and priority >= labels[cell][0]:
            continue
        a, b = line.interpolate(0.4, normalized=True), line.interpolate(0.6, normalized=True)
        angle = float(np.degrees(np.arctan2(b.x - a.x, b.y - a.y))) % 180 - 90
        lon, lat = to_degrees.transform(middle.x, middle.y)
        entry = [name, round(lat, 5), round(lon, 5), round(angle, 1), key, 0 if close else 1]
        labels[cell] = (priority, entry)
    ordered = sorted(labels.values(), key=lambda kept: kept[0])
    return lines, [entry for _, entry in ordered]


def _start(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """The view the map opens on, from the study's ``map`` setting; empty if unset."""
    start = (manifest.get("settings") or {}).get("map") or {}
    return {"mode": start.get("mode"), "limit": start.get("limit_min")}


def _curves(data: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Each distance-decay curve the runs use: its title and median trip, for the
    weighted-trips explanation. A curve that is not shipped is left out."""
    found: dict[str, dict[str, Any]] = {}
    for run in data.get("runs", []):
        name = (run.get("summary") or {}).get("decay_curve")
        if not isinstance(name, str) or name in ("", text.NO_DECAY) or name in found:
            continue
        try:
            curve = decay.load(name)
        except decay.DecayError:
            continue
        found[name] = {"title": curve.title, "median_miles": curve.median_miles}
    return found


def page(data: dict[str, Any], manifest: dict[str, Any], *, offline: bool = False) -> str:
    """Fill the page template with one destination's data."""
    template = resources.files("walkbike_routes.report").joinpath("map.html").read_text()
    credits = text.credits(manifest)
    warn = " ".join([SYNTHETIC, DRAFT] if manifest.get("synthetic") else [DRAFT])
    rules = run_rules(manifest)
    fills = {
        "/*TITLE*/": html.escape(_title(str(data["name"]), str(manifest.get("study", "")))),
        "/*MODES*/": compact(text.MAP_MODE_NAMES),
        "/*WARN*/": html.escape(warn),
        "/*NOTCOUNTS*/": html.escape(NOT_COUNTS),
        "/*CREDITS*/": html.escape("; ".join(credits)),
        "/*DATA*/": compact(
            {
                **data,
                "exposure_note": text.exposure_note(rules),
                # With the plain rule a priority place's people and points are its whole reason.
                "plain_rule": text.standard_reason(rules.fix_first),
                "start": _start(manifest),
                "curves": _curves(data),
            }
        ),
        "/*CREDITLIST*/": compact(credits),
        "/*CREDITLINE*/": compact(credit_line(credits)),
        "/*TILES*/": NO_TILES if offline else TILES,
    }
    # One pass, so a mark inside a street name is not filled in turn.
    filled = re.sub("|".join(map(re.escape, fills)), lambda m: fills[m.group(0)], template)
    return inline_leaflet(filled) if offline else filled


def credit_line(credits: list[str]) -> str:
    """The short credit the map shows on one line, from its full credit lines."""
    named = [OSM_CREDIT] if any("OpenStreetMap" in line for line in credits) else []
    for line in credits:
        found = [short for mark, short in SHORT_CREDITS if mark in line]
        if not found and "OpenStreetMap" not in line:
            found = [LOCAL_CREDIT]
        named += [short for short in found if short not in named]
    # Local data last, after the named sources.
    named.sort(key=lambda short: short == LOCAL_CREDIT)
    return ", ".join(named)


def compact(value: Any) -> str:
    """JSON for inside a <script> block: no text can close it or open a comment."""
    text = json.dumps(value, separators=(",", ":"), allow_nan=False)
    for mark, safe in SCRIPT_SAFE.items():
        text = text.replace(mark, safe)
    return text


def inline_leaflet(html_text: str) -> str:
    """Replace the page's links to Leaflet with the copy in ``report/vendor``."""
    vendor = resources.files("walkbike_routes.report").joinpath("vendor")
    css = vendor.joinpath("leaflet.css").read_text()
    js = vendor.joinpath("leaflet.js").read_text()
    for tag in (LEAFLET_CSS, LEAFLET_JS):
        if html_text.count(tag) != 1:
            raise ValueError(f"the map template does not link Leaflet as expected: {tag}")
    if "</style" in css.lower() or "</script" in js.lower():
        raise ValueError("the vendored Leaflet would close its own block")
    html_text = html_text.replace(LEAFLET_CSS, f"<style>{css}</style>", 1)
    return html_text.replace(LEAFLET_JS, f"<script>{js}</script>", 1)


def _cells(homes: gpd.GeoDataFrame, to_degrees: Transformer) -> tuple[list[list[float]], pd.Series]:
    """Grid squares holding homes, as [south, west, north, east], and each home's square."""
    x = np.floor(homes.geometry.x.to_numpy() / CELL_M).astype(np.int64)
    y = np.floor(homes.geometry.y.to_numpy() / CELL_M).astype(np.int64)
    keys = sorted(set(zip(x.tolist(), y.tolist(), strict=True)))
    number = {key: i for i, key in enumerate(keys)}
    squares = []
    for cx, cy in keys:
        west, south = to_degrees.transform(cx * CELL_M, cy * CELL_M)
        east, north = to_degrees.transform((cx + 1) * CELL_M, (cy + 1) * CELL_M)
        squares.append([round(south, 6), round(west, 6), round(north, 6), round(east, 6)])
    index = pd.Series(
        [number[key] for key in zip(x.tolist(), y.tolist(), strict=True)],
        index=homes.home_id.astype(str).to_numpy(),
    )
    return squares, index


def _line(line: BaseGeometry, to_degrees: Transformer) -> list[list[float]]:
    xy = np.asarray(line.simplify(1.5).coords)
    lon, lat = to_degrees.transform(xy[:, 0], xy[:, 1])
    return [[round(float(a), 5), round(float(b), 5)] for a, b in zip(lat, lon, strict=True)]


def _outline(shape: BaseGeometry, to_degrees: Transformer) -> dict[str, Any]:
    if shape.geom_type == "Point":
        point = cast(Point, shape)
        lon, lat = to_degrees.transform(point.x, point.y)
        return {"point": [round(lat, 5), round(lon, 5)]}
    parts = getattr(shape, "geoms", [shape])
    rings = [_line(part.exterior, to_degrees) for part in parts if hasattr(part, "exterior")]
    return {"rings": rings}


def _outline_entry(
    name: object, served: object, shape: BaseGeometry, to_degrees: Transformer
) -> dict[str, Any]:
    """A drawn outline: its name, whether only homes inside count, its rings, and
    ``at``, a point well inside its largest part where the page writes its name."""
    entry: dict[str, Any] = {
        "name": str(name), "served": bool(served), "rings": _rings(shape, to_degrees),
    }  # fmt: skip
    parts = [part for part in getattr(shape, "geoms", [shape]) if part.geom_type == "Polygon"]
    if parts:
        largest = max(parts, key=lambda part: part.area)
        inside = polylabel(largest, tolerance=max(1.0, math.sqrt(largest.area) / 50))
        lon, lat = to_degrees.transform(inside.x, inside.y)
        entry["at"] = [round(lat, 5), round(lon, 5)]
    return entry


def _rings(shape: BaseGeometry, to_degrees: Transformer) -> list[list[list[float]]]:
    """Every boundary of a drawn outline, holes included: an enclave left out shows."""
    rings = []
    for part in getattr(shape, "geoms", [shape]):
        if hasattr(part, "exterior"):
            rings.append(_line(part.exterior, to_degrees))
            rings.extend(_line(hole, to_degrees) for hole in part.interiors)
    return rings


def _entrances(
    folders: list[Path], to_degrees: Transformer, found: Callable[[Path], bool]
) -> list[list[float]]:
    points: set[tuple[float, float]] = set()
    for folder in folders:
        path = folder / "entrances.parquet"
        if not found(path):
            continue
        for point in cast(list[Point], list(gpd.read_parquet(path).geometry)):
            lon, lat = to_degrees.transform(point.x, point.y)
            points.add((round(lat, 5), round(lon, 5)))
    return [list(p) for p in sorted(points)]


def busiest_today(row: Mapping[Any, Any], flows: gpd.GeoDataFrame) -> float | None:
    """The most flow today on any street of a ranked place, before the change.

    A street section lists its own streets. A junction (``J:<node>``) has no
    street of its own, so it takes the busiest street meeting at its point.
    """
    flow = flows.set_index(flows.physical_edge_id.astype(str)).potential_flow.astype(float)
    ids = [i for i in str(row.get("physical_edge_ids") or "").split(";") if i]
    known = [flow[i] for i in ids if i in flow.index]
    geometry = row.get("geometry")
    points = [
        g
        for g in getattr(geometry, "geoms", [geometry])
        if g is not None and g.geom_type == "Point"
    ]
    for point in points if any(i.startswith("J:") for i in ids) else []:
        near = flows.geometry.distance(point) <= JUNCTION_REACH_M
        known.extend(flows.potential_flow[near].astype(float))
    return max(known) if known else None


def _screen(
    out: Path,
    path: Path,
    to_degrees: Transformer,
    found: Callable[[Path], bool],
    flows: gpd.GeoDataFrame | None = None,
) -> list[dict[str, Any]]:
    if not found(path):
        return []
    return _screen_rows(read_screen(out, path), to_degrees, flows)


def _screen_paths(out: Path, run: str, ids: list[str], limit: float | None) -> list[Path]:
    """Where each destination's barriers for ``run`` are, at ``limit`` or the full one."""
    folders = [out / d / run for d in ids]
    return [
        (folder if limit is None else limit_folder(folder, limit)) / "screen.parquet"
        for folder in folders
    ]


def _combined_screen(
    out: Path, run: str, ids: list[str], listed: set[Path], to_degrees: Transformer,
    labels: Mapping[str, str], limit: float | None = None,
) -> list[dict[str, Any]]:  # fmt: skip
    """The barriers of every destination's ``run`` as one list, at ``limit`` or
    the full one: each limit's list counts only the homes within it."""
    paths = dict(zip(ids, _screen_paths(out, run, ids, limit), strict=True))
    frames = {d: read_screen(out, p) for d, p in paths.items() if p in listed}
    return _screen_rows(screens.combined(frames), to_degrees, None, labels)


def _screen_rows(
    read: pd.DataFrame,
    to_degrees: Transformer,
    flows: gpd.GeoDataFrame | None = None,
    labels: Mapping[str, str] | None = None,
) -> list[dict[str, Any]]:
    """A screen's listed places for the page; with ``labels``, a combined screen's
    rows also say how many minutes each destination saves."""
    if read.empty:
        return []
    top = priorities(read)
    rows = []
    for row in top.to_dict("records"):
        geometry = row["geometry"]
        parts = list(getattr(geometry, "geoms", [geometry]))
        points = [p for p in parts if p.geom_type == "Point"]
        helped = screens.helped(row)
        rows.append(
            {
                "rank": int(row["rank"]),
                # Which section or junction this is: a place listed for two kinds of
                # change has one, whatever its name (two crossings may share a name).
                "id": str(row.get("section_id") or ""),
                # The street alone: its miles say how long, not how many sections.
                "label": text.place_name(screens.label({**row, "section_count": 0})),
                "miles": _finite(row.get("miles"), 2),
                "per_mile": _finite(row.get("minutes_per_mile"), 0),
                "treatment": screens.treatment_label(row["treatment"]),
                "key": str(row["treatment"]),  # for its colour, whatever its words
                # Unrounded: the list is in this order, across kinds and within a place.
                "minutes": _unrounded(row["weighted_generalized_minutes_saved"]),
                "helped": _finite(helped, 1),
                "counted": _finite(row["analyzed_weight"], 1),
                # As the report prints them: part of one person is not "0".
                "helped_text": text.people(_finite(helped, 12)),
                "counted_text": text.people(_finite(row["analyzed_weight"], 12)),
                "share": _share(helped, row["analyzed_weight"]),
                "part": _part_note(row),
                "today_text": _today(row, flows),
                "from": _from_each(row, labels),
                # The destinations it helps, most first.
                "helps": [(labels or {}).get(d, d) for d, _ in _by_destination(row, labels)],
                "lines": [_line(p, to_degrees) for p in parts if p.geom_type != "Point"],
                "points": [_line(p, to_degrees)[0] for p in points],
            }
        )
    return rows


def _from_each(row: Mapping[Any, Any], labels: Mapping[str, str] | None) -> str:
    """Each destination's minutes saved, most first, for a combined screen's row."""
    names = labels or {}
    pairs = _by_destination(row, labels)
    return ", ".join(f"{names.get(d, d)} {m:,.1f} min" for d, m in pairs)


def _by_destination(
    row: Mapping[Any, Any], labels: Mapping[str, str] | None
) -> list[tuple[str, float]]:
    """Each destination and its minutes saved, for a combined screen's row; else empty."""
    pairs = row.get("by_destination") if labels is not None else None
    return pairs if isinstance(pairs, list) else []


def _today(row: Mapping[Any, Any], flows: gpd.GeoDataFrame | None) -> str | None:
    busiest = busiest_today(row, flows) if flows is not None else None
    return text.people(busiest) if busiest is not None else None


def _exposure(
    folder: Path,
    to_degrees: Transformer,
    scored: Scored,
    labels: Mapping[str, str] | None = None,
    said: exposure_factors.Wording = exposure_factors.PLAIN,
) -> dict[str, Any]:
    """A run's streets and crossings for the page, and how many are priority.

    Every priority place is drawn, as the report lists every one, and the
    rest of each list's top places.  With ``labels`` (destination names),
    each place also says how many of its people come from each destination.
    Figures are formatted here, so the page and the report print the same.
    """
    rows: list[dict[str, Any]] = []
    first = {"street": 0, "crossing": 0}
    # Whether the lists were made for this run at all: they are only for some route
    # models and modes, and the page must not read one never made as none found.
    judged = any(folder / f"exposure_{kind}s.parquet" in scored for kind in first)
    for kind in ("street", "crossing"):
        path = folder / f"exposure_{kind}s.parquet"
        if path not in scored:
            continue
        read = scored[path].sort_values("rank")
        is_first = read.tier.astype(str).eq(text.FIX_FIRST)
        first[kind] = int(is_first.sum())
        for row in read.to_dict("records"):
            if not text.on_map(row):
                continue
            geometry = row["geometry"]
            parts = list(getattr(geometry, "geoms", [geometry]))
            rows.append(
                {
                    "kind": kind,
                    "rank": int(row["rank"]),
                    "tag": text.tag(kind, int(row["rank"])),
                    "label": text.place_name(str(row["label"])),
                    "people": text.people(_finite(row["people"], 12)),
                    # The same people as a number: the map draws a place by it.
                    "count": float(_finite(row["people"], 12) or 0),
                    # Unrounded, to order the first places as site.json's ``priority`` does.
                    "score": _unrounded(row.get("exposure")),
                    "points": text.points(_significant(row["risk_points"])),
                    "length": text.length(float(geometry.length)) if kind == "street" else "",
                    "factors": exposure_factors.reasons(row, said),
                    "tier": str(row["tier"]),
                    "reason": str(row["tier_reason"]),
                    "from": from_each(row.get("people_by_destination"), labels or {}),
                    "lines": [_line(p, to_degrees) for p in parts if p.geom_type != "Point"],
                    "spots": [_line(p, to_degrees)[0] for p in parts if p.geom_type == "Point"],
                }
            )
    return {"exposure": rows, "fix_first": first, "judged": judged}


def _significant(value: object) -> float | None:
    """Traffic danger points to 12 significant figures, as the report prints; None if missing."""
    number = float(str(value)) if value is not None else math.nan
    return float(f"{number:.12g}") if math.isfinite(number) else None


def _finite(value: object, digits: int) -> float | None:
    """A number rounded for the page, or None when it is missing or not finite."""
    number = float(str(value)) if value is not None else math.nan
    return round(number, digits) if math.isfinite(number) else None


def _unrounded(value: object) -> float | None:
    """A number as it was given, or None when it is missing or not finite."""
    number = float(str(value)) if value is not None else math.nan
    return number if math.isfinite(number) else None


def _share(helped: object, counted: object) -> float | None:
    """Helped as a percentage of counted, from the unrounded weights; None if undefined."""
    h, c = _finite(helped, 12), _finite(counted, 12)
    if h is None or c is None or c <= 0:
        return None
    pct = 100 * h / c
    return round(pct, 1) if pct < 10 else round(pct)


def _part_note(row: Mapping[Any, Any]) -> str:
    """The best of a whole street's busiest sections, as a note; "" if none."""
    part, saved = screens.best_part_label(row), row.get("best_part_minutes_saved")
    if not part or saved is None or pd.isna(saved):
        return ""
    return text.biggest_section(part, float(saved))


def _preset(mode: str, name: str) -> tuple[str, str, str]:
    """A route model's long title, its source and its short name for readers."""
    try:
        preset = presets.load(mode, name)
    except presets.PresetError:
        return name, "", name
    return preset.title, " ".join(preset.source.split()), preset.short_name


_title = text.title


def _clean(row: dict[str, Any]) -> dict[str, Any]:
    """A summary row with missing numbers as None, for JSON."""
    clean: dict[str, Any] = {}
    for key, value in row.items():
        if isinstance(value, float):
            clean[str(key)] = round(value, 2) if math.isfinite(value) else None
        else:
            clean[str(key)] = None if pd.isna(value) else value
    return clean
