"""Run a study's routing: catchments, route shares and flows.

For every destination, mode and preset in the study this

1. builds the mode's network from the town's streets with the preset's costs;
2. attaches each home to its nearest node on that network;
3. finds the destination's entrances (configured gates, the nearest node to
   a point, or where links cross into an area);
4. walks and bikes: finds each home's best route within the time cap,
   weights the home by a distance-decay curve at its route length (unless the
   study turns decay off), then splits its trips across near-best routes with
   a path-size logit;
   cars: finds the fastest turn-aware route there and back, with no cap;
5. adds the trips on each street into a flow.

Walking and cycling flows count each home at its decay share: the share of
trips for that purpose, nationally, that are at least as long as the home's
route.  With decay off, every person within the time cap counts in full.
Car flows always count everyone.  Either way flows show where trips would go,
not how many happen.
Where routes meet risk, and where car flow meets walking or cycling flow, are
worked out from these files when the report is drawn
(:mod:`walkbike_routes.report.scoring`).
"""

from __future__ import annotations

import logging
import multiprocessing
import time
from collections.abc import Callable
from dataclasses import replace
from functools import partial
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry.base import BaseGeometry

from walkbike_routes import config as settings
from walkbike_routes import layers
from walkbike_routes.adapters import canonical_origins
from walkbike_routes.costs import presets
from walkbike_routes.demo import Town
from walkbike_routes.network import (
    build_signal_wait_inventory,
    cars,
    prepare,
)
from walkbike_routes.network.motor import MotorPenaltyProfile
from walkbike_routes.progress import eta
from walkbike_routes.study_active import active_run
from walkbike_routes.study_car import car_network, car_run
from walkbike_routes.study_context import SNAP_M, Context
from walkbike_routes.study_nearest import nearest_origins
from walkbike_routes.study_networks import ModeNetwork, mode_network

log = logging.getLogger(__name__)


def weight_column(demand: settings.Demand) -> tuple[str, str]:
    """The homes column holding the demand weight, and its unit."""
    if demand.weight == "households":
        return "households", "households"
    if demand.min_age is None and demand.max_age is None:
        return "residents", "residents"
    low = demand.min_age or 0
    high = "plus" if demand.max_age is None else str(demand.max_age)
    unit = f"residents aged {low}+" if demand.max_age is None else f"residents aged {low}-{high}"
    return f"residents_{low}_{high}", unit


def served_area(destination: settings.Destination, crs: str) -> BaseGeometry | None:
    """The area whose homes alone make trips to ``destination``, in ``crs``:
    its limiting outline or its serves area, as read from the file now.
    None when every home within reach counts.

    This is the one thing the routes are worked out from that is read from a
    file while they are worked out, not from the layers.  A run that keeps an
    earlier run's routes compares it (``__main__._areas``).
    """
    if destination.outline is not None and destination.outline.limits:
        return layers.outline_shape(destination, crs)
    if destination.serves is not None:
        return layers.outline(destination.serves, crs)
    return None


def origins_for(
    study: settings.Study, destination: settings.Destination, homes: gpd.GeoDataFrame
) -> gpd.GeoDataFrame:
    """The homes that make trips to ``destination``, weighted by its ages, within its area."""
    column, unit = weight_column(settings.demand_for(study, destination))
    if column not in homes:
        names = [str(c) for c in homes.columns]
        counted = ", ".join(sorted(c for c in names if c.startswith(("residents", "households"))))
        raise settings.ConfigError(
            f"{destination.id}: the homes have no count of {unit} (they have: {counted})"
            + ("; the demo town counts only ages 5 to 11" if study.area.source == "demo" else "")
        )
    area = served_area(destination, str(homes.crs))
    if area is not None:
        what = "its outline" if destination.serves is None else "its serves area"
        homes = homes[homes.geometry.covered_by(area)]
        if homes.empty:
            raise settings.ConfigError(
                f"{destination.id}: no homes lie inside {what}; "
                "check the outline file and its coordinate system"
            )
        log.info("%s: %d homes inside %s", destination.id, len(homes), what)
    return canonical_origins(homes, weight_field=column, weight_unit=unit)


def analyze(study: settings.Study, town: Town, out: Path, *, workers: int = 1) -> list[Path]:
    """Run every destination, mode and preset; return the files written.

    With ``workers`` above 1, each preset's network is built once and its
    destinations are routed in that many forked processes, which share it.
    The results are the same as with one.

    Each run is logged as it finishes, with how many of the study's runs are
    done and, while some are left, the clock time all should be done by at the
    pace so far ("ETA 14:05").
    """
    homes = town.homes.rename(columns={"home_id": "origin_id"})
    edges = prepare.physical_edges(town.links, town.nodes)
    shared = Context(
        study=study,
        edges=edges,
        nodes=prepare.nodes(town.nodes),
        origins=homes.iloc[:0],
        destinations=town.destinations,
        gates=town.access_points,
        out=out,
    )
    shared = replace(shared, signals=build_signal_wait_inventory(shared.nodes, shared.edges))
    origins = nearest_origins(
        shared, study.destinations, [origins_for(study, d, homes) for d in study.destinations]
    )
    contexts = [replace(shared, origins=o) for o in origins]
    # Each preset's network is built once and used for every destination, then let go
    # before the next is built, so only one is held at a time.
    ran: dict[tuple[str, str, str], Ran] = {}
    total = len(study.destinations) * sum(len(study.presets[mode]) for mode in study.modes)
    started, done = time.monotonic(), 0

    def finished(destination: settings.Destination, mode: str, name: str) -> None:
        nonlocal done
        done += 1
        log.info(
            "%s: %s by %s (%s) done (%d of %d done%s)",
            study.study, destination.id, mode, name, done, total, eta(started, done, total),
        )  # fmt: skip

    for mode in study.modes:
        for index, name in enumerate(study.presets[mode]):
            network: Network | None = None
            # The first preset is the mode's main case: it gets the screen, and the report's lists.
            first, rest = _order(list(zip(contexts, study.destinations, strict=True)))
            for context, destination in first:
                files, rows, network = _run(
                    context, destination, mode, name, network, main=index == 0
                )
                ran[destination.id, mode, name] = (files, rows)
                finished(destination, mode, name)
            results = _each(
                rest, mode, name, network, index == 0, workers,
                partial(finished, mode=mode, name=name),
            )  # fmt: skip
            for (_, destination), result in zip(rest, results, strict=True):
                ran[destination.id, mode, name] = result
    written: list[Path] = []
    summary: list[dict[str, object]] = []
    for destination in study.destinations:
        for mode in study.modes:
            for name in study.presets[mode]:
                files, rows = ran[destination.id, mode, name]
                written.extend(files)
                summary.extend(rows)
    path = out / "summary.csv"
    pd.DataFrame(summary).to_csv(path, index=False)
    written.append(path)
    return written


type Network = ModeNetwork | cars.CarNetwork
type Ran = tuple[list[Path], list[dict[str, object]]]  # a run's files and summary rows
type Pair = tuple[Context, settings.Destination]


def _order(pairs: list[Pair]) -> tuple[list[Pair], list[Pair]]:
    """The destination that builds a preset's network, and the rest, in running order.

    The first is routed alone while the network is built, so it is the one with
    fewest homes; the rest start with the most homes, so a long one is not left
    running by itself at the end.  Ties keep the study's order.
    """
    if not pairs:
        return [], []
    smallest = min(range(len(pairs)), key=lambda i: len(pairs[i][0].origins))
    rest = [p for i, p in enumerate(pairs) if i != smallest]
    rest.sort(key=lambda p: len(p[0].origins), reverse=True)
    return [pairs[smallest]], rest


# What forked workers read: set just before the pool starts, so they inherit it.
_SHARED: tuple[list[tuple[Context, settings.Destination]], settings.Mode, str, Network | None,
               bool] | None = None  # fmt: skip


def _each(
    pairs: list[tuple[Context, settings.Destination]],
    mode: settings.Mode,
    name: str,
    network: Network | None,
    main: bool,
    workers: int,
    finished: Callable[[settings.Destination], None] = lambda destination: None,
) -> list[Ran]:
    """Each destination's run on one network, in order: in ``workers`` forked processes if > 1.

    ``finished(destination)`` is called here as each destination's run finishes.
    """
    global _SHARED
    if workers <= 1 or not pairs:
        results = []
        for c, d in pairs:
            results.append(_run(c, d, mode, name, network, main=main)[:2])
            finished(d)
        return results
    _SHARED = (pairs, mode, name, network, main)
    found: dict[int, Ran] = {}
    error: Exception | None = None
    try:
        with multiprocessing.get_context("fork").Pool(min(workers, len(pairs))) as pool:
            runs = pool.imap_unordered(_shared_run, range(len(pairs)), chunksize=1)
            # A run's error is raised only once every other run has finished, as
            # pool.map did: leaving the pool early would kill a worker mid-write.
            for _ in pairs:
                try:
                    i, result = next(runs)
                except Exception as e:  # noqa: BLE001 - raised below, after the rest
                    error = error or e
                    continue
                found[i] = result
                finished(pairs[i][1])
    finally:
        _SHARED = None
    if error is not None:
        raise error
    return [found[i] for i in range(len(pairs))]


def _shared_run(i: int) -> tuple[int, Ran]:
    assert _SHARED is not None
    pairs, mode, name, network, main = _SHARED
    context, destination = pairs[i]
    files, rows, _ = _run(context, destination, mode, name, network, main=main)
    return i, (files, rows)


def _run(
    context: Context,
    destination: settings.Destination,
    mode: settings.Mode,
    name: str,
    network: Network | None = None,
    *,
    main: bool,
) -> tuple[list[Path], list[dict[str, object]], Network]:
    """One run's files and summary rows, and the network it used: pass that back in
    for the next destination."""
    preset = presets.load(mode, name)
    folder = context.out / destination.id / f"{mode}-{name}"
    folder.mkdir(parents=True, exist_ok=True)
    log.info("%s: %s by %s (%s)", context.study.study, destination.id, mode, name)
    if mode == "car":
        profile = preset.profile()
        assert isinstance(profile, MotorPenaltyProfile)
        assert network is None or isinstance(network, cars.CarNetwork)
        roads = network or car_network(context, profile)
        files, rows, _ = car_run(context, destination, name, profile, folder, roads)
        return files, rows, roads
    assert network is None or isinstance(network, ModeNetwork)
    built = mode_network(context, mode, preset, like=network)
    files, rows, _ = active_run(
        context, destination, mode, preset, folder, screen=main, network=built
    )
    return files, rows, built


__all__ = [
    "SNAP_M", "Context", "ModeNetwork", "active_run", "analyze", "mode_network", "origins_for",
    "weight_column",
]  # fmt: skip
