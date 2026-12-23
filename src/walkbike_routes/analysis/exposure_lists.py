"""What the two exposure lists share: their columns, reading street records, and ranking."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from typing import Any

import geopandas as gpd
import pandas as pd

# The words for factors are in exposure_factors; these stay importable from here.
from walkbike_routes.analysis.exposure_factors import TRAFFIC_WORDS as TRAFFIC_WORDS
from walkbike_routes.analysis.exposure_factors import traffic_words as traffic_words
from walkbike_routes.analysis.exposure_rules import (
    FixFirst,
    busiest_edge,
    tidy,
    tier_of,
    tier_reason,
)

# Folder, beside each destination's, of the lists for all destinations added up.
ALL_DESTINATIONS = "all-destinations"


STREET_COLUMNS = [
    "rank", "place_id", "label", "people", "person_km", "risk_points", "risk_factors",
    "factors", "exposure", "tier", "tier_rank", "tier_reason", "people_by_destination", "physical_edge_ids", "geometry",
]  # fmt: skip


CROSSING_COLUMNS = [
    "rank", "place_id", "label", "people", "risk_points", "risk_factors",
    "factors", "exposure", "tier", "tier_rank", "tier_reason", "signal_helps", "people_by_destination", "physical_edge_ids", "geometry",
]  # fmt: skip


def has_count(aadt: object) -> bool:
    """Whether a traffic count is usable, as ``traffic_band`` decides."""
    count = number_of(aadt)
    return math.isfinite(count) and count >= 0


def text_of(value: object) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return str(value).strip()


def number_of(value: object) -> float:
    try:
        number = float(str(value)) if value is not None else math.nan
    except ValueError:
        return math.nan
    return number


def ranked(
    table: pd.DataFrame,
    columns: list[str],
    crs: Any,
    counted: float,
    rule: FixFirst,
    flow: str = "people",
    helped: Mapping[str, float] | None = None,
    busiest: float | None = None,
) -> gpd.GeoDataFrame:
    """Places with points and people, each with its tier and why, ranked: priority
    places first, then the rest, each by exposure, so priority places are numbered
    1, 2, 3 ... without gaps.  ``helped`` is the people a signal would help, by
    crossing or junction id: a place counts the most any of its ids has, and one
    nobody uses now is listed only when that makes it a priority.  ``busiest`` is
    the edge of the busiest share, when the caller has worked it out already."""
    table = table[table.risk_points.gt(0)].reset_index(drop=True)
    # Compared at the precision of the bars: route weights 0.1 + 0.7 are 0.8 people.
    scored = [(tidy(p), tidy(n)) for p, n in zip(table.risk_points, table.people, strict=True)]
    if busiest is None:
        busiest = busiest_edge((n for _, n in scored if n > 0), rule.busiest_share)
    by_id = helped or {}
    aid = [
        tidy(max((by_id.get(i, 0.0) for i in str(ids).split(";")), default=0.0))
        for ids in table.get("physical_edge_ids", pd.Series("", index=table.index))
    ]
    table["signal_helps"] = aid
    judged = list(zip(scored, aid, strict=True))
    table["tier"] = [tier_of(p, n, counted, rule, busiest, h) for (p, n), h in judged]
    table["tier_reason"] = [
        tier_reason(p, n, counted, rule, busiest, flow, h) for (p, n), h in judged
    ]
    table = table[table.people.gt(0) | table.tier.astype(str).eq("priority")].reset_index(drop=True)
    table["_later"] = ~table.tier.astype(str).eq("priority")
    table = table.sort_values(["_later", "exposure", "place_id"], ascending=[True, False, True])
    table = table.reset_index(drop=True)
    table["rank"] = range(1, len(table) + 1)
    table["tier_rank"] = table.groupby("_later").cumcount() + 1  # 1, 2 ... within its tier
    return gpd.GeoDataFrame(table.reindex(columns=columns), geometry="geometry", crs=crs)


def shares_text(people: Mapping[str, float]) -> str:
    """Each destination's people at a place, busiest first, as JSON; "" for one destination."""
    shown = sorted(((d, v) for d, v in people.items() if v > 0), key=lambda dv: (-dv[1], dv[0]))
    return json.dumps(dict(shown)) if shown else ""


def by_source(events: pd.DataFrame) -> str:
    if "source" not in events:
        return ""
    return shares_text({str(d): float(w) for d, w in events.groupby("source").weight.sum().items()})


def by_edge(flow: pd.Series) -> pd.Series:
    """A flow keyed by edge id as text, so edge 1 and edge "1" add up."""
    flow = flow.astype(float)
    return flow.groupby(flow.index.astype(str)).sum()


def counted_weight(shares: pd.DataFrame) -> float:
    """The people the lists' shares are of: the run's assigned weight."""
    return float(shares.assigned_weight.astype(float).sum()) if len(shares) else 0.0
