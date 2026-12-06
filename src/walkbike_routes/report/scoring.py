"""Risk lists and car overlap, worked out from a finished run each time it is drawn.

``run`` saves what routing found: the layers, and for each destination, mode
and preset its routes, route shares and flows.  The places where those
routes meet risk (each street and crossing with its points, tier and words)
and where car flow meets walking or cycling flow are not saved: :func:`score`
works them out from those files whenever ``report`` or ``site-export`` runs,
so a change to the wording, the risk points or the priority rule shows up
without routing again.

Each table is keyed by the path it would have in the run folder, such as
``<out>/school/walk-broach-2016/exposure_streets.parquet``, so the readers
find a run's lists where its other outputs are.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

from walkbike_routes.analysis import exposure
from walkbike_routes.analysis.exposure_rules import ExposureRules
from walkbike_routes.analysis.overlap import overlap
from walkbike_routes.config import parse_exposure
from walkbike_routes.costs import presets
from walkbike_routes.network import build_signal_wait_inventory, prepare
from walkbike_routes.report import text
from walkbike_routes.study_context import limit_folder

log = logging.getLogger(__name__)

# What a run folder holds; ``report`` and ``site-export`` read only this one.
# 2: no exposure or overlap tables, which are worked out when drawn.
# 3: the screen saves its places and treatments as data, and summary.csv no
# longer holds the homes-counted words; both are worded when drawn.
RUN_FORMAT = 3
OLD_RUN = "made by an older version; run it again once with `walkbike-routes run`"
STREETS, CROSSINGS, OVERLAP = (
    "exposure_streets.parquet", "exposure_crossings.parquet", "overlap.parquet",
)  # fmt: skip

type Scored = Mapping[Path, gpd.GeoDataFrame]


class OldRunError(ValueError):
    """A run folder written by an older version, which these readers do not read."""


def check_format(manifest: Mapping[str, Any]) -> None:
    """Refuse a run folder from before :data:`RUN_FORMAT`."""
    if manifest.get("run_format") != RUN_FORMAT:
        raise OldRunError(OLD_RUN)


def run_rules(manifest: Mapping[str, Any]) -> ExposureRules:
    """The exposure rules to draw a run with: today's defaults, with the study's own settings.

    Read as the config's are, so a setting the config would refuse is refused
    here too.  The manifest's ``exposure``, the rules the run itself worked
    out, is a record and is not read.
    """
    return parse_exposure(manifest["exposure_overrides"])


def lts_column(mode: str, preset: str) -> str:
    """The stress levels a mode's main preset reads, so the lists agree with its routes."""
    if mode != "bike":
        return "lts_best"
    return str(getattr(presets.load(mode, preset).profile(), "lts_field", "lts_best"))


def score(out: Path, manifest: Mapping[str, Any] | None = None) -> dict[Path, gpd.GeoDataFrame]:
    """Every exposure and overlap table of a run, keyed by its path in ``out``.

    For each destination: the streets and crossings of each walking and
    cycling main run (its first preset), at its time limit and each shorter
    one; the overlap of car flow with those flows, when the study drives too;
    and, with two or more destinations, the lists with their routes added up
    under ``all-destinations/``.  ``manifest`` is the run's, read if not given.
    """
    if manifest is None:
        manifest = json.loads((out / "manifest.json").read_text())
    check_format(manifest)
    study = manifest["settings"]
    rules = run_rules(manifest)
    modes = [str(m) for m in study["modes"]]
    main = {m: str(study["presets"][m][0]) for m in modes}
    shorter = [float(m) for m in study.get("shorter_limits_min") or ()]
    caps = {str(m): float(c) for m, c in (study.get("time_caps_min") or {}).items()}
    rows = _main_rows(out, main)
    # In the run's order, as its summary lists them.
    destinations = list(dict.fromkeys(d for d, _ in rows))
    found: dict[Path, gpd.GeoDataFrame] = {}
    if not destinations:
        return found
    links = gpd.read_parquet(out / "links.parquet")
    points = gpd.read_parquet(out / "nodes.parquet")
    edges = prepare.physical_edges(links, points)
    nodes = prepare.nodes(points)
    inventory = build_signal_wait_inventory(nodes, edges)
    legs, signals = frozenset(inventory.crossing_leg_edges), frozenset(inventory.cluster_by_node)
    # Keyed by mode and time limit (None for the run's own).
    together: dict[tuple[str, float | None], dict[str, exposure.RunFlows]] = defaultdict(dict)
    for number, destination in enumerate(destinations, 1):
        # Progress, for a study with many destinations: scoring is most of a rebuild.
        log.info("scoring %s (%d of %d)", destination, number, len(destinations))
        flows = {m: _flow(out / destination / f"{m}-{main[m]}") for m in modes}
        if "car" in flows and ({"walk", "bike"} & set(flows)):
            active = {m: f for m, f in flows.items() if m != "car"}
            found[out / destination / OVERLAP] = overlap(edges, flows["car"], active)
            # Again at each shorter limit, from the walking and cycling trips cut there.
            for minutes in shorter:
                cut = {
                    m: _flow(limit_folder(out / destination / f"{m}-{main[m]}", minutes))
                    for m in active
                }
                found[limit_folder(out / destination, minutes) / OVERLAP] = overlap(
                    edges, flows["car"], cut
                )
        for mode in ("walk", "bike"):
            if mode not in flows:
                continue
            folder = out / destination / f"{mode}-{main[mode]}"
            unit, curve = rows[destination, mode]
            noun = text.flow_noun(text.unit_words(unit), text.decayed(curve))
            limits: list[float | None] = [None, *(m for m in shorter if m < caps[mode])]
            for limit in limits:
                where = folder if limit is None else limit_folder(folder, limit)
                shares = pd.read_parquet(where / "route_shares.parquet")
                flow = flows[mode] if limit is None else _flow(where)
                streets, crossings = exposure.exposure(
                    edges, nodes, flow, shares, mode, flows.get("car"), legs, signals, rules,
                    lts_column(mode, main[mode]), noun,
                )  # fmt: skip
                found[where / STREETS], found[where / CROSSINGS] = streets, crossings
                together[mode, limit][destination] = exposure.RunFlows(
                    flow, shares, flows.get("car"), noun
                )
    if exposure.ALL_DESTINATIONS in destinations:
        log.warning("a destination is called %r: lists for all destinations not made",
                    exposure.ALL_DESTINATIONS)  # fmt: skip
        return found
    for (mode, limit), runs in together.items():
        if len(runs) < 2:
            continue
        log.info("adding up the %s lists of all %d destinations%s", mode, len(runs),
                 "" if limit is None else f" at {limit:g} minutes")  # fmt: skip
        folder = out / exposure.ALL_DESTINATIONS / f"{mode}-{main[mode]}"
        where = folder if limit is None else limit_folder(folder, limit)
        found[where / STREETS], found[where / CROSSINGS] = exposure.combined_exposure(
            edges, nodes, runs, mode, legs, signals, rules, lts_column(mode, main[mode])
        )
    return found


def _main_rows(out: Path, main: Mapping[str, str]) -> dict[tuple[str, str], tuple[str, str]]:
    """Each destination's main runs: what the flow counts, and its decay curve."""
    columns = ["destination_id", "mode", "preset", "weight_unit", "decay_curve"]
    try:
        summary = pd.read_csv(out / "summary.csv", dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError:
        return {}
    found: dict[tuple[str, str], tuple[str, str]] = {}
    for d, mode, preset, unit, curve in (
        summary.reindex(columns=columns).fillna("").itertuples(index=False)
    ):
        if main.get(mode) == preset:
            found.setdefault((d, mode), (unit, curve))
    return found


def _flow(folder: Path) -> pd.Series:
    """A run's flow on each physical edge."""
    return pd.read_parquet(folder / "flows.parquet").set_index("physical_edge_id").potential_flow
