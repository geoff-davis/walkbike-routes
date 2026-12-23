"""Exposure along streets: each link's risk points, and the same-street runs that carry flow."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import replace
from typing import Any

import geopandas as gpd
import pandas as pd
from shapely.ops import unary_union

from walkbike_routes.analysis.exposure_factors import (
    BIKE_LTS,
    DROP_OFF,
    FAST,
    NO_SIDEWALK,
    Factor,
    factor,
    factors_json,
    factors_text,
    scored,
)
from walkbike_routes.analysis.exposure_lists import (
    STREET_COLUMNS,
    by_edge,
    has_count,
    number_of,
    ranked,
    shares_text,
    text_of,
)
from walkbike_routes.analysis.exposure_rules import (
    FixFirst,
    RiskPoints,
    busiest_edge,
    tidy,
    tier_of,
)
from walkbike_routes.analysis.places import (
    FAR_M,
    Places,
    UnionFind,
    crossing_ways,
    edge_names,
    section_label,
    tell_apart,
)
from walkbike_routes.network.broach import traffic_band

NEAR_STRETCH_M = 804.672  # half a mile: priority stretches of one street this near are one entry


def street_risk(
    edges: gpd.GeoDataFrame,
    mode: str,
    car_flow: pd.Series | None = None,
    points: RiskPoints | None = None,
    lts_column: str = "lts_best",
) -> pd.DataFrame:
    """Risk points and their factors for travelling along each link.

    Each link's ``factors`` are :class:`Factor` data; ``risk_factors`` is their words.

    ``mode`` is ``walk`` or ``bike``; ``edges`` are the prepared streets
    (``network.prepare``), with ``pedestrian_status`` and the stress levels
    the run's preset reads (``lts_column``).
    """
    if mode not in {"walk", "bike"}:
        raise ValueError(f"no exposure points for {mode}")
    points = points or RiskPoints()
    ids = edges.physical_edge_id.astype(str)
    drop_off = pd.Series(False, index=edges.index)
    if car_flow is not None:
        flow = ids.map(by_edge(car_flow)).fillna(0.0).astype(float)
        # The busiest share by count, ties at the edge included, as for the busiest places.
        positive = flow[flow.gt(0)]
        edge = busiest_edge(positive, points.drop_off_share or None)
        drop_off = flow.ge(edge) & flow.gt(0)
    key = (mode, repr(points), lts_column, drop_off.to_numpy().tobytes())
    held = (
        _RISKS[2]
        if _RISKS is not None and _RISKS[0] is edges and _RISKS[1] == _shape(edges)
        else None
    )
    if held is not None and mode in held and held[mode][0] == key:
        return held[mode][1].copy()
    found = _risk_rows(edges, mode, drop_off, points, lts_column)
    if held is None:
        held = {}
        globals()["_RISKS"] = (edges, _shape(edges), held)
    held[mode] = (key, found)  # the latest only: one table per mode, however many runs
    return found.copy()


# The last network's latest risk table for each mode (the network held, so the identity
# check cannot match a new table at a reused address), with the points, stress column and
# drop-off streets it was worked out for.  A study without car flows asks for the same
# table for every destination and limit; with them, for each destination's limits.
_Held = dict[str, tuple[tuple[object, ...], pd.DataFrame]]
_RISKS: tuple[gpd.GeoDataFrame, tuple[object, ...], _Held] | None = None


def _shape(edges: gpd.GeoDataFrame) -> tuple[object, ...]:
    return (len(edges), tuple(edges.columns))


def _risk_rows(
    edges: gpd.GeoDataFrame,
    mode: str,
    drop_off: pd.Series,
    points: RiskPoints,
    lts_column: str,
) -> pd.DataFrame:
    """:func:`street_risk`'s table, worked out."""
    ids = edges.physical_edge_id.astype(str)
    across = crossing_ways(edges)
    rows = []
    for record, is_across, dropping in zip(
        edges.drop(columns="geometry").to_dict("records"), across, drop_off, strict=True
    ):
        parts: list[Factor] = []
        car = bool(record.get("car_allowed", False))
        if not is_across and car:
            band = max(traffic_band(record.get("highway"), record.get("lanes"),
                                    record.get("traffic_aadt")), 0)  # fmt: skip
            if mode == "bike":
                level = number_of(record.get(lts_column))
                lts = int(level) if math.isfinite(level) and level >= 1 else 1
                parts.append(factor(BIKE_LTS, points.bike_lts.get(lts, 0.0), level=lts))
            elif text_of(record.get("pedestrian_status")) != "supported":
                parts.append(factor(NO_SIDEWALK, points.walk_no_sidewalk[min(band, 4)],
                                    band=min(band, 4),
                                    counted=has_count(record.get("traffic_aadt"))))  # fmt: skip
                if number_of(record.get("speed_mph")) >= points.fast_mph:
                    parts.append(factor(FAST, points.fast, mph=points.fast_mph))
            if dropping and sum(p.points for p in parts) > 0:
                parts.append(factor(DROP_OFF, points.drop_off, share=points.drop_off_share))
        total, kept = scored(parts)
        rows.append({"risk_points": total, "risk_factors": factors_text(kept), "factors": kept})
    return pd.DataFrame(rows, index=ids.to_numpy())


def exposed_streets(
    edges: gpd.GeoDataFrame,
    flow: pd.Series,
    risk: pd.DataFrame,
    counted: float,
    by_source: Mapping[str, pd.Series] | None = None,
    rule: FixFirst | None = None,
    flow_noun: str = "people",
) -> gpd.GeoDataFrame:
    """Same-street runs of risky links that carry flow, ranked by flow × points.

    Neighbouring links join when they share a name and their points.  When
    ``flow`` adds up several destinations' flows, ``by_source`` holds each
    one's, and each place says how many of its people come from each, at
    the place's busiest link.
    """
    sources = {d: {str(k): float(v) for k, v in f.items()} for d, f in (by_source or {}).items()}
    names = edge_names(edges)
    lines = dict(zip(edges.physical_edge_id.astype(str), edges.geometry, strict=True))
    lengths = dict(zip(edges.physical_edge_id.astype(str), edges.length_m.astype(float),
                       strict=True))  # fmt: skip
    ends = dict(zip(edges.physical_edge_id.astype(str),
                    zip(edges.u.astype(str), edges.v.astype(str), strict=True), strict=True))  # fmt: skip
    flows = {str(k): float(v) for k, v in flow.items() if float(v) > 0}
    used = [p for p in flows if p in risk.index and float(risk.risk_points[p]) > 0]
    # Joined links read as one place, so they must say the same thing.
    # The key is the name and the factors as data, not their words, so rewording a
    # factor cannot change which links join.
    risky = [p for p in ends if p in risk.index and float(risk.risk_points[p]) > 0]
    key = {p: (names[p], float(risk.risk_points[p]), tuple(risk.factors[p])) for p in risky}
    groups = _joined(used, ends, key)
    # A place is named by the ends of its whole run, the links it joins with
    # whether or not they carry flow, so every list names it alike (bsc#222).
    runs = _joined(risky, ends, key)
    run_of = {p: root for root, run in runs.items() for p in run}  # not a copy each (PN-4)
    places = Places(edges)
    named_at: defaultdict[str, set[str]] = defaultdict(set)
    for pid, (u, v) in ends.items():
        if names[pid] and not names[pid].startswith("unnamed"):
            named_at[u].add(names[pid])
            named_at[v].add(names[pid])
    rows = []
    ends_of: dict[str, list[str]] = {}  # each run's end names, worked out once (review PN-6)

    def run_ends(run: str, name: str) -> list[str]:
        if run not in ends_of:
            degree: defaultdict[str, int] = defaultdict(int)
            for pid in runs[run]:
                for node in set(ends[pid]):
                    degree[node] += 1
            cross: list[str] = []
            for node in sorted(n for n, d in degree.items() if d == 1):
                # An end with no street meeting it is named by the street nearest it.
                other = sorted(named_at[node] - {name})
                end = other[0] if other else places.street_near(node, {name})
                if end and end not in cross:
                    cross.append(end)
            if not cross:
                # No street near either end: the nearest one further off, to an end
                # or, for a run with none (a loop), to its middle (bsc#219).
                far = [places.street_near(n, {name}, FAR_M)
                       for n in sorted(n for n, d in degree.items() if d == 1)]  # fmt: skip
                if not far:
                    middle = unary_union([places.lines[p] for p in runs[run]]).centroid
                    far = [places.street_near_point(middle, {name}, FAR_M)]
                cross = list(dict.fromkeys(f for f in far if f))
            ends_of[run] = cross
        return ends_of[run]

    for root, pids in groups.items():
        name, points, factors = key[pids[0]]
        cross = run_ends(run_of[pids[0]], name)
        person_km = sum(flows[p] * lengths[p] for p in pids) / 1000.0
        busiest = max(sorted(pids), key=lambda p: flows[p])
        people = flows[busiest]
        rows.append(
            {
                "street": name, "place_id": "E" + root, "label": section_label(name, cross), "people": people,
                "person_km": person_km, "risk_points": points,
                "risk_factors": str(risk.risk_factors[pids[0]]), "factors": factors_json(factors),
                "exposure": people * points,  # length is shown, not ranked on
                "people_by_destination": shares_text(
                    {d: f.get(busiest, 0.0) for d, f in sources.items()}
                ),
                "physical_edge_ids": ";".join(sorted(pids)),
                "geometry": unary_union([lines[p] for p in pids]),
            }
        )  # fmt: skip
    # Fewer points are enough at a busy crossing, not along a street.
    rule = replace(rule or FixFirst(), busy_people=None)
    # Judged before stretches are joined, so that joining some moves no others.
    scored = [(float(str(r["risk_points"])), float(str(r["people"]))) for r in rows]
    edge = busiest_edge((tidy(n) for p, n in scored if p > 0 and n > 0), rule.busiest_share)
    rows = _near_stretches(rows, counted, rule, edge)
    tell_apart(rows)
    return ranked(pd.DataFrame(rows, columns=STREET_COLUMNS[1:]), STREET_COLUMNS, edges.crs,
                   counted, rule, flow_noun, busiest=edge)  # fmt: skip


def _near_stretches(
    rows: list[dict[str, Any]], counted: float, rule: FixFirst, busiest: float
) -> list[dict[str, Any]]:
    """The rows with one street's priority stretches near each other as one entry.

    Priority stretches of a named street within ``NEAR_STRETCH_M`` of each other,
    directly or through another, are one entry.  It keeps the people, points and
    reasons of its highest-ranked stretch and covers the ground of them all.
    """
    kept: list[dict[str, Any]] = []
    entries: defaultdict[str, list[list[dict[str, Any]]]] = defaultdict(list)
    for row in sorted(rows, key=lambda r: (-r["exposure"], r["place_id"])):
        name = str(row["street"])
        tier = tier_of(tidy(row["risk_points"]), tidy(row["people"]), counted, rule, busiest)
        if tier != "priority" or not name or name.startswith("unnamed"):
            kept.append(row)
            continue
        near = [
            e
            for e in entries[name]
            if any(row["geometry"].distance(o["geometry"]) <= NEAR_STRETCH_M for o in e)
        ]
        joined = [r for e in near for r in e] + [row]
        entries[name] = [e for e in entries[name] if not any(e is n for n in near)] + [joined]
    for entry in (e for found in entries.values() for e in found):
        entry.sort(key=lambda r: (-r["exposure"], r["place_id"]))
        first, more = dict(entry[0]), len(entry) - 1
        if more:
            first["label"] += f" (and {more} more stretch{'es' if more > 1 else ''} nearby)"
            first["person_km"] = sum(r["person_km"] for r in entry)
            ids = {i for r in entry for i in r["physical_edge_ids"].split(";")}
            first["physical_edge_ids"] = ";".join(sorted(ids))
            first["geometry"] = unary_union([r["geometry"] for r in entry])
        kept.append(first)
    return kept


def _joined(
    pids: Iterable[str], ends: Mapping[str, tuple[str, str]], key: Mapping[str, object]
) -> dict[str, list[str]]:
    """``pids`` in groups: links meeting at a node join when their ``key`` is equal."""
    pids = list(pids)
    by_node: defaultdict[str, list[str]] = defaultdict(list)
    for pid in pids:
        for node in set(ends[pid]):
            by_node[node].append(pid)
    union = UnionFind()
    for pid in pids:
        union.add(pid)
    for at in by_node.values():
        for i, a in enumerate(at):
            for b in at[i + 1 :]:
                if key[a] == key[b]:
                    union.union(a, b)
    groups: defaultdict[str, list[str]] = defaultdict(list)
    for pid in pids:
        groups[union.find(pid)].append(pid)
    return dict(groups)
