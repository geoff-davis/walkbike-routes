"""Homes shared by a nearest group: each goes only to the group's nearest destination.

A destination's ``nearest`` names its group (see
:class:`walkbike_routes.config_models.Destination`).  "Nearest" is the shortest
walk along streets and paths, under the shipped ``walk/shortest`` preset, so
every mode and route model sees the same split.  A home with no street route
to any of the group goes to the destination nearest in a straight line.

Each member's homes are already cut to its own area (``serves`` or a limiting
outline, such as a school district).  A home is shared only among the members
whose area holds it, so it is never handed to a member that does not count it.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import replace

import geopandas as gpd
import pandas as pd

from walkbike_routes import config as settings
from walkbike_routes.analysis import calculate_accessibility
from walkbike_routes.costs import presets
from walkbike_routes.models import TravelDirection
from walkbike_routes.routing.turns import sink
from walkbike_routes.study_context import CORE_MODES, MPS_PER_MPH, Context
from walkbike_routes.study_entrances import access_points
from walkbike_routes.study_networks import ModeNetwork, mode_network

log = logging.getLogger(__name__)

NEAREST_PRESET = "shortest"


def nearest_origins(
    context: Context,
    destinations: Sequence[settings.Destination],
    origins: Sequence[gpd.GeoDataFrame],
) -> list[gpd.GeoDataFrame]:
    """Each destination's origins, with a nearest group's homes split among its members."""
    groups: dict[str, list[int]] = defaultdict(list)
    for i, destination in enumerate(destinations):
        if destination.nearest is not None:
            groups[destination.nearest].append(i)
    if not groups:
        return list(origins)
    preset = presets.load("walk", NEAREST_PRESET)
    result = list(origins)
    empty: list[str] = []
    for group, members in groups.items():
        every = pd.concat([origins[i] for i in members]).drop_duplicates("origin_id")
        shared = replace(context, origins=gpd.GeoDataFrame(every, crs=origins[members[0]].crs))
        built = mode_network(shared, "walk", preset)
        lengths = {i: _street_lengths(shared, destinations[i], built, preset) for i in members}
        table = pd.DataFrame(lengths, index=every.origin_id.astype(str))
        straight = pd.DataFrame(
            {i: _straight_lengths(context, destinations[i], every) for i in members},
            index=every.origin_id.astype(str),
        )
        ids = every.origin_id.astype(str)
        allowed = pd.DataFrame(
            {i: ids.isin(set(origins[i].origin_id.astype(str))).to_numpy() for i in members},
            index=ids,
        )
        choice = choose_nearest(table, straight, allowed)
        by_street = table.where(allowed).notna().any(axis=1)
        log.info(
            "nearest group %s: %d homes split by street distance, %d by straight line",
            group, int(by_street.sum()), int((~by_street).sum()),
        )  # fmt: skip
        for i in members:
            mine = set(choice.index[choice.eq(i)])
            result[i] = origins[i][origins[i].origin_id.astype(str).isin(mine)]
            log.info(
                "%s: %d homes nearest it in group %s", destinations[i].id, len(result[i]), group
            )
        names = {i: destinations[i].id for i in members}
        eligible = {i: set(origins[i].origin_id.astype(str)) for i in members}
        empty += members_without_homes(group, names, eligible, choice)
    if empty:
        raise settings.ConfigError(
            "; ".join(empty) + ". A nearest group splits homes by distance, so it cannot split "
            "them between destinations at one place, such as two schools on one campus: "
            "give each its own area instead of a shared nearest group"
        )
    return result


def members_without_homes(
    group: str, names: dict[int, str], eligible: dict[int, set[str]], choice: pd.Series
) -> list[str]:
    """A line for each member of ``group`` that ``choice`` left with no homes.

    ``eligible`` holds each member's homes before the split (those its area
    holds); ``choice`` gives each home's member.  Each line names the members
    that took the homes that member could have had.  Members at one place
    (two schools on one campus, say) are the same distance from every home,
    so one of them gets them all.
    """
    lines = []
    for i, name in names.items():
        if choice.eq(i).any():
            continue
        took = choice[choice.index.isin(eligible[i])].unique()
        went = ", ".join(names[j] for j in names if j in set(took))
        lines.append(
            f"{name} has no homes nearest it in nearest group '{group}'"
            + (f" (they all went to {went})" if went else "")
        )
    return lines


def _street_lengths(
    context: Context, destination: settings.Destination, built: ModeNetwork, preset: presets.Preset
) -> pd.Series:
    """Each origin's shortest street distance to ``destination``, in metres (absent if none)."""
    search = built.search
    access = access_points(context, destination, built.nodes, built.links, CORE_MODES["walk"])
    if search is not built.graph:
        access = access.assign(node_id=access.node_id.astype(str).map(sink))
    result = calculate_accessibility(
        search, context.origins, built.attachments, access,
        study_id=context.study.study, destination_id=destination.id, profile_id=preset.name,
        scenario_id=f"nearest:{preset.name}", mode=CORE_MODES["walk"],
        direction=TravelDirection.TO_DESTINATION, route_weight=preset.objective,
        thresholds_min=(60.0,), time_limit_min=None,
        snap_speed_mps=float(preset.parameters["speed_mph"]) * MPS_PER_MPH,
    )  # fmt: skip
    return route_lengths(result.routes)


def route_lengths(routes: pd.DataFrame) -> pd.Series:
    """Each origin's shortest whole route, in metres: the network plus the walk onto it.

    ``snap_distance_m`` is the part from the home to the node the route starts
    at (along its street, and out to it), which ``physical_length_m`` leaves out.
    """
    reached = routes[routes.route_reachable.astype(bool)]
    whole = reached.physical_length_m.astype(float) + reached.snap_distance_m.astype(float)
    return whole.groupby(reached.origin_id.astype(str).to_numpy()).min()


def choose_nearest(
    street: pd.DataFrame, straight: pd.DataFrame, allowed: pd.DataFrame | None = None
) -> pd.Series:
    """Each origin's nearest member: by street where any is known, else in a straight line.

    Both tables have a row per origin and a column per member; ``street`` has
    NaN where a member cannot be reached.  ``allowed``, of the same shape, is
    true where the member's area holds the origin; only those are chosen from.
    """
    if allowed is not None:
        street, straight = street.where(allowed), straight.where(allowed)
    by_street = street.notna().any(axis=1)
    choice = straight.idxmin(axis=1)
    if by_street.any():
        choice[by_street] = street[by_street].idxmin(axis=1)
    return choice


def _straight_lengths(
    context: Context, destination: settings.Destination, homes: pd.DataFrame
) -> pd.Series:
    """Each home's straight-line distance to ``destination``, in the study's units."""
    place = context.destinations[context.destinations.destination_id.eq(destination.id)]
    shape = place.to_crs(homes.crs).geometry.union_all()
    return pd.Series(
        gpd.GeoSeries(homes.geometry, crs=homes.crs).distance(shape).to_numpy(),
        index=homes.origin_id.astype(str).to_numpy(),
    )
