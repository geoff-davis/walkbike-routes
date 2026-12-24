"""Improvement screens: which street sections, if fixed, would save the most.

Each treatment is screened on its own.  It is applied to the prepared streets
(or, at junctions, to the preset's movement costs) and the mode's links are
rebuilt with the same preset, so the improved cost comes from the same model
as the baseline:

- protected bike lane (cycling): a street at traffic stress 3 or 4 rides
  like stress 1.  Streets with 10,000 or more vehicles a day and no protected
  lane get one too, whatever their stress level: Broach's model charges for
  that traffic even where a 25 mph limit makes the street LTS 2;
- sidewalk (walking): a street link with missing or poor pedestrian evidence
  counts as supported.  Links the preset leaves out today (for example a busy
  road with no sidewalk) can be opened;
- marked crosswalk (walking): a mapped crossing gets paint, and so does a
  junction where the walking model charges an unmarked crossing of a
  collector street;
- signal or crossing beacon (walking and cycling): an unsignalised crossing
  of a busy road gets a signal.  The crossing penalty goes, and for cycling
  the model's signal term comes in.  The walking model has no such term: a
  signal's wait adds to walking time, not to route cost.

Streets a street treatment would improve are grouped into same-street
sections; crossing treatments are tried at each crossing and junction.
Everyone is routed once with every section treated; the places carrying the
most of that flow are then each tried alone, and the screen reports the time
saved by the people whose best route improves.  A whole street and its own
sections overlap, so the ranking lists each place once: a candidate sharing
links with a better one is folded into it, and the best of a whole street's
busiest sections is given beside it.  Savings are route-cost minutes
(generalized cost: time plus the preset's stress and crossing costs), not
clock minutes.
This is a screen for where to look, not a design or cost estimate.

The table ``run`` saves holds data, not words: each place's kind and the
street names that identify it, the treatment's key, and the same for each
row's best part.  :func:`label`, :func:`best_part_label` and
:func:`treatment_label` word them when the report is drawn, so rewording
needs no new run.
"""

from __future__ import annotations

import copy
import itertools
import math
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, cast

import geopandas as gpd
import networkx as nx
import pandas as pd
from shapely import wkb
from shapely.geometry import LineString, Point
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from walkbike_routes.analysis.barriers import barrier_sections
from walkbike_routes.analysis.exposure_rules import tidy
from walkbike_routes.analysis.interventions import generalized_cost_reduction_screen
from walkbike_routes.analysis.places import (
    JUNCTION,
    Places,
    crossing_label,
    crossing_ways,
    edge_names,
    junction_groups,
    junction_label,
    section_label,
    span_label,
    street_label,
    way_of,
)
from walkbike_routes.models import Mode
from walkbike_routes.network.base import routable_links_to_graph
from walkbike_routes.network.broach import BroachMovements, facility_kind, traffic_band
from walkbike_routes.network.broach_walk import (
    BUSY_HIGHWAYS,
    WalkBroachMovements,
    signalised_crossing,
)
from walkbike_routes.network.road_sides import LEFT, RIGHT
from walkbike_routes.network.traffic import _bearing
from walkbike_routes.routing import local
from walkbike_routes.routing.cost_search import least_costs
from walkbike_routes.routing.links import Links, cheapest, links_of, number_or_nan, route_links
from walkbike_routes.routing.turns import (
    SINK,
    STATE,
    Transition,
    arrival,
    join,
    sink,
    state,
    turn_graph,
)


@dataclass(frozen=True)
class Treatment:
    """One change the screen tries: its key, its mode, and where it goes."""

    key: str
    mode: Mode
    at_crossings: bool  # tried at crossings and junctions, not along street sections


BIKE_LANE = Treatment("bike_lane", Mode.BICYCLE, False)
BIKE_SIGNAL = Treatment("signal", Mode.BICYCLE, True)
SIDEWALK = Treatment("sidewalk", Mode.PEDESTRIAN, False)
CROSSWALK = Treatment("crosswalk", Mode.PEDESTRIAN, True)
WALK_SIGNAL = Treatment("signal", Mode.PEDESTRIAN, True)
# Each treatment in words, as reports name it; the saved screen holds the key.
TREATMENT_WORDS = {
    "bike_lane": "protected bike lane",
    "signal": "signal or crossing beacon",
    "sidewalk": "sidewalk",
    "crosswalk": "marked crosswalk",
}
TREATMENTS: dict[Mode, tuple[Treatment, ...]] = {
    Mode.BICYCLE: (BIKE_LANE, BIKE_SIGNAL),
    Mode.PEDESTRIAN: (SIDEWALK, CROSSWALK, WALK_SIGNAL),
}
# A junction treatment's cost for movement u-v-w, or None where it does not apply.
JunctionCost = Callable[[str, str, str], float | None]
STRESSFUL_LTS = 3
ORDER, ASCENDING = ["treated_flow", "length_m", "section_id"], [False, True, True]
# What a place is, as data: its kind (one of PLACE_KINDS), the street names
# that identify it (a section's street then its cross streets; a whole
# street's name; the streets a crossing crosses or that meet at a junction),
# the street near it ("" if none or not needed), and a whole street's
# number of sections (0 for any other kind).  :func:`place_label` words it.
SECTION, STREET, CROSSING, JUNCTION_PLACE = "section", "street", "crossing", "junction"
PLACE_KINDS = (SECTION, STREET, CROSSING, JUNCTION_PLACE)
PLACE_COLUMNS = ["place_kind", "place_streets", "place_near", "section_count"]
PART_COLUMNS = ["best_part_" + c.removeprefix("place_") for c in PLACE_COLUMNS]
NO_PART: tuple[Any, ...] = ("", [], "", 0)
SECTION_COLUMNS = [
    "section_id", "name", *PLACE_COLUMNS, "physical_edge_ids", "edge_count", "length_m"
]  # fmt: skip
PARTS_PER_STREET = 3  # a whole street's busiest sections, scored to name its best part
BUSY_BAND = 2  # Broach's traffic bands: 2 is 10,000-20,000 vehicles a day
# Places saving less than this (0.0 to one decimal) are not listed.
MIN_MINUTES_SAVED = 0.05
# Reports list, for each kind of change, at most this many places, and only
# those saving at least this share of the best of that kind.
PRIORITY_ROWS = 5
PRIORITY_SHARE = 0.10
# Signals, crosswalks, sidewalks and bike lanes must help at least this many people.
PRIORITY_PEOPLE = 10.0
PEOPLE_KINDS = frozenset({"signal", "crosswalk", "sidewalk", "bike_lane"})
# Sidewalks and bike lanes are ordered by minutes saved per mile, since a longer one
# saves more only by being longer; anything shorter counts as this long.
PER_MILE_KINDS = frozenset({"sidewalk", "bike_lane"})
MIN_MILES = 0.25
METRES_PER_MILE = 1609.344
DIVIDED_M = 30.0  # the other side of a divided road is within this
DIVIDED_DEG = 20.0
PIECE_M = 20.0  # streets are measured in pieces about this long
ONE_WAY = frozenset({"yes", "-1", "true", "1"})  # each side of a divided road is one of these
SHARE_TOLERANCE = 1e-9  # relative

# People helped are those whose route gets at least this many route-cost minutes
# cheaper; a smaller gain counts in the minutes saved, not in the people.  A signal
# and a marked crosswalk have a lower bar, since each removes one crossing's penalty,
# which is a fixed number of seconds.  In the adult models a signal saves a rider crossing
# a road of 10,000-20,000 vehicles a day at most 23 seconds, and marking the crossing of
# one tertiary street saves a walker 21, so neither could reach half a minute there.
# A bike lane saves so much per mile, so a short one has the same trouble.
HELPED_MINUTES = 0.5
HELPED_MINUTES_BY_KIND = {"signal": 0.25, "crosswalk": 0.25, "bike_lane": 0.25}
# The screen saves the people helped by each of these, so a run can be listed again
# with another of them without the search.
SAVED_MINUTES = (0.25, 0.5)
HELPED_COLUMNS = {m: f"helped_{m:g}_min".replace(".", "p") for m in SAVED_MINUTES}

SCREEN_COLUMNS = [
    "rank", "section_id", *PLACE_COLUMNS, "treatment", "length_m", "treated_flow",
    "benefiting_weight", *HELPED_COLUMNS.values(), "weighted_generalized_minutes_saved",
    "mean_generalized_minutes_saved_benefiting", "maximum_generalized_minutes_saved",
    "analyzed_weight", "best_part_id", *PART_COLUMNS, "best_part_minutes_saved",
    "physical_edge_ids", "oneway_streets", "geometry",
]  # fmt: skip


def busy_without_protection(edges: gpd.GeoDataFrame) -> pd.Series:
    """Streets with 10,000+ vehicles a day and no protected lane or path.

    Broach's model charges riders for that traffic however the street rates
    by level of traffic stress, so a street at 25 mph that rates LTS 2 can
    still be costly to ride; a protected lane removes the charge.
    """
    column = edges.get("traffic_aadt", pd.Series(None, index=edges.index, dtype=object))
    highway = edges.get("highway", pd.Series(None, index=edges.index, dtype=object))
    lanes = edges.get("lanes", pd.Series(None, index=edges.index, dtype=object))
    facility = edges.get("bike_facility", pd.Series(None, index=edges.index, dtype=object))
    return pd.Series(
        [
            traffic_band(h, n, c) >= BUSY_BAND and facility_kind(f) in {"none", "boulevard", "lane"}
            for h, n, c, f in zip(highway, lanes, column, facility, strict=True)
        ],
        index=edges.index,
    )


def treatments(mode: Mode) -> tuple[Treatment, ...]:
    """The treatments screened for ``mode``."""
    if mode not in TREATMENTS:
        raise ValueError(f"no improvement treatment for {mode.value}")
    return TREATMENTS[mode]


def treat_edges(edges: gpd.GeoDataFrame, treatment: Treatment) -> gpd.GeoDataFrame:
    """The prepared streets with ``treatment`` applied everywhere it could help."""
    treated = edges.copy()
    if treatment is BIKE_LANE:
        lts = pd.to_numeric(
            treated.get("lts_best", pd.Series(math.nan, index=treated.index)), errors="coerce"
        )
        allowed = treated.get("bike_allowed", pd.Series(True, index=treated.index))
        allowed = allowed.fillna(True).astype(bool)
        busy = busy_without_protection(treated)
        mask = (lts.ge(STRESSFUL_LTS) | busy) & allowed
        treated.loc[mask, "lts_best"] = 1
        if "lts_furth" in treated:  # bike/furth reads Furth's levels
            furth = pd.to_numeric(treated.lts_furth, errors="coerce")
            treated.loc[(furth.ge(STRESSFUL_LTS) | busy) & allowed, "lts_furth"] = 1
        # The facility that makes a street low stress, for presets that read
        # facilities rather than LTS (bike/broach-2011).
        treated.loc[mask, "bike_facility"] = "track"
        return treated
    if treatment is BIKE_SIGNAL:
        return treated  # junctions only: see junction_cost
    if treatment.mode is not Mode.PEDESTRIAN:
        raise ValueError(f"unknown treatment {treatment.key!r}")
    status = treated.get("pedestrian_status", pd.Series("unknown", index=treated.index))
    status = status.fillna("unknown").astype(str)
    allowed = treated.get("ped_allowed", pd.Series(True, index=treated.index))
    allowed = allowed.fillna(True).astype(bool)
    crossing = crossing_ways(treated)
    if treatment is SIDEWALK:
        treated.loc[status.ne("supported") & allowed & ~crossing, "pedestrian_status"] = "supported"
        return treated
    signalled = pd.Series(
        [
            signalised_crossing({str(k): v for k, v in row.items()})
            for row in treated.drop(columns="geometry").to_dict("records")
        ],
        index=treated.index,
        dtype=bool,
    )
    marking = treated.get("crossing_marking", pd.Series("", index=treated.index))
    marking = marking.fillna("").astype(str)
    if treatment is CROSSWALK:
        mask = crossing & allowed & ~signalled & (marking.ne("marked") | status.ne("supported"))
    elif treatment is WALK_SIGNAL:
        road = treated.get("crossed_road", pd.Series("", index=treated.index))
        mask = crossing & allowed & ~signalled & road.fillna("").astype(str).isin(BUSY_HIGHWAYS)
        treated["crossing"] = treated.get("crossing", pd.Series("", index=treated.index))
        treated.loc[mask, "crossing"] = "traffic_signals"
    else:
        raise ValueError(f"unknown treatment {treatment.key!r}")
    treated["crossing_marking"] = marking
    treated.loc[mask, "crossing_marking"] = "marked"
    treated.loc[mask, "pedestrian_status"] = "supported"
    return treated


def add_signal_wait(
    links: gpd.GeoDataFrame,
    baseline: gpd.GeoDataFrame,
    treated: gpd.GeoDataFrame,
    wait_s: float,
    in_cost: bool = True,
) -> gpd.GeoDataFrame:
    """Charge a new crossing signal's wait on the crossing links it was put on.

    A signal added to a crossing way is found from the treated streets'
    ``crossing`` tag; its wait (split over the crossing's pieces by
    ``crossing_share``) goes on travel time and generalized cost.  A link
    with ``movement_type`` "across" already pays the wait when the links are
    rebuilt (the signal wait inventory reads the tag), so it is left alone.
    With ``in_cost`` False (a preset that keeps waits out of its cost, as
    ``walk/broach-2016`` does), the wait goes on travel time only.
    """
    before = dict(
        zip(
            baseline.physical_edge_id.astype(str),
            baseline.get("crossing", pd.Series("", index=baseline.index)).fillna("").astype(str),
            strict=True,
        )
    )
    share = dict(zip(treated.physical_edge_id.astype(str), pd.to_numeric(treated.get(
        "crossing_share", pd.Series(1.0, index=treated.index)), errors="coerce").fillna(1.0),
        strict=True))  # fmt: skip
    movement = treated.get("movement_type", pd.Series("", index=treated.index)).astype(str)
    added = {
        str(pid) for pid, tag, move in zip(
            treated.physical_edge_id, treated.crossing, movement, strict=True)
        if tag == "traffic_signals" and before.get(str(pid)) != "traffic_signals"
        and move != "across"
    } if "crossing" in treated else set()  # fmt: skip
    out = links.copy()
    hit = out.physical_edge_id.astype(str).isin(added)
    extra = out.physical_edge_id.astype(str).map(share).fillna(1.0) * wait_s
    for column in ("travel_time_s", "generalized_cost_s") if in_cost else ("travel_time_s",):
        out.loc[hit, column] = out.loc[hit, column].astype(float) + extra[hit]
    return out


class _Everywhere(set[str]):
    """A set holding every node: a treatment put on all junctions at once."""

    def __contains__(self, _item: object) -> bool:
        return True


def junction_cost(movements: Transition | None, treatment: Treatment) -> JunctionCost | None:
    """The preset's movement cost at a junction given ``treatment``, if it applies there.

    The returned function gives the treated cost of movement u-v-w at
    ``v``, or None where the treatment would not lower it.
    """
    if isinstance(movements, BroachMovements) and treatment is BIKE_SIGNAL:
        bike = movements
        signalled = copy.copy(bike)
        signalled.signalised = _Everywhere()
        # The model's signal term; its wait is part of it (see build_broach_links).
        term = bike.profile.ratio("signals_per_mi") * bike.mile_s

        def bike_signal(u: str, v: str, w: str) -> float | None:
            if v in bike.signalised or not bike.junctions.junction(v):
                return None
            new = signalled(u, v, w).generalized_cost_s + term
            return new if new < bike(u, v, w).generalized_cost_s - 1e-9 else None

        return bike_signal
    if isinstance(movements, WalkBroachMovements) and treatment in (CROSSWALK, WALK_SIGNAL):
        walk = movements
        changed = copy.copy(walk)
        if treatment is CROSSWALK:
            changed.marked = _Everywhere()
        else:
            changed.signalised = _Everywhere()

        return _WalkCrossing(walk, changed)
    return None


class _WalkCrossing:
    """The treated costs of walking movements where a crossing is improved."""

    def __init__(self, walk: WalkBroachMovements, changed: WalkBroachMovements) -> None:
        self.walk, self.changed = walk, changed
        self._seen: dict[tuple[str, str, str, str], tuple[bool, set[str], set[str], bool, str]] = {}

    def __call__(self, u: str, v: str, w: str) -> float | None:
        found = self.step("", u, v, w)
        return found[0] if found else None

    def could_use(self, walk: Iterable[tuple[str, str, str]]) -> set[str]:
        """The junctions where the treatment, alone, would free a crossing ``walk`` makes today.

        A road walked along is crossed when the walk leaves it on the other side, and
        could be crossed at any junction passed since the walk joined it.  ``walk`` is
        its movements in order.
        """
        found: set[str] = set()
        passed: set[str] = set()  # treatable, on the road being walked along
        side = ""
        for movement in walk:
            crossed, leaving, onward, carries, side = self._today(side, *movement)
            if crossed:
                found |= passed | leaving
            passed = passed | onward if carries else onward
        return found

    def _today(
        self, side: str, u: str, v: str, w: str
    ) -> tuple[bool, set[str], set[str], bool, str]:
        """For u-v-w from ``side``: whether the road walked along is crossed on leaving it;
        v's key, if treating v frees that; v's key, if treating v frees the road walked
        along next; whether the walk goes on along on the same side; the side after."""
        key = (side, u, v, w)
        if key not in self._seen:
            costs, after = self.walk.step(side, u, v, w)
            new, freed = self.changed.step(side, u, v, w)
            now = costs.generalized_cost_s
            crossed = bool(side) and now > self.walk(u, v, w).generalized_cost_s + 1e-9
            carries = all(self.walk.step(s, u, v, w)[1] == s for s in (LEFT, RIGHT))
            here = {JUNCTION + v}
            leaving = here if new.generalized_cost_s < now - 1e-9 else set()
            onward = here if after and not freed else set()
            self._seen[key] = crossed, leaving, onward, carries, after
        return self._seen[key]

    def step(self, side: str, u: str, v: str, w: str) -> tuple[float, str] | None:
        """The treated cost of u-v-w from ``side``, and the side after it.

        None where the treatment changes neither.  A walker along the road can change
        sides at the new crossing, so they are then on either side of it.
        """
        if not self.walk.junctions.junction(v):
            return None
        costs, after = self.walk.step(side, u, v, w)
        # The model has no signal-delay term: a new signal's wait is not in the cost.
        new, treated_after = self.changed.step(side, u, v, w)
        now, then = costs.generalized_cost_s, new.generalized_cost_s
        if then < now - 1e-9 or (treated_after != after and then <= now + 1e-9):
            return then, treated_after
        return None


def screen_graph(
    baseline: gpd.GeoDataFrame, treated: gpd.GeoDataFrame, *, preferred_cost: str
) -> tuple[nx.DiGraph[str], frozenset[str]]:
    """The routing graph for a screen, and the ids of the links the treatment improves.

    Every graph edge gets ``treated_cost_s`` (its cost once treated) and
    ``baseline_available`` (false for links that exist only when treated).
    Links only the treatment opens are added in the directions they run,
    wherever no baseline link already joins the same two nodes that way.
    Like the rest of the routing, the graph keeps one link per ordered node
    pair, so of two parallel baseline links only the cheaper is screened.
    """
    cost = dict(zip(treated.routable_link_id.astype(str), treated.generalized_cost_s, strict=True))
    base = baseline.copy()
    ids = base.routable_link_id.astype(str)
    base["baseline_available"] = True
    base["treated_cost_s"] = [
        min(float(c), float(cost.get(i, c)))
        for i, c in zip(ids, base.generalized_cost_s, strict=True)
    ]
    extra = treated[~treated.routable_link_id.astype(str).isin(set(ids))].copy()
    extra["baseline_available"] = False
    extra["treated_cost_s"] = extra.generalized_cost_s.astype(float)
    graph = cast(
        "nx.DiGraph[str]",
        routable_links_to_graph(base, directed=True, preferred_cost=preferred_cost),
    )
    opened = routable_links_to_graph(extra, directed=True, preferred_cost=preferred_cost)
    for u, v, attrs in opened.edges(data=True):
        if not graph.has_edge(u, v):
            graph.add_edge(u, v, **attrs)
    improved = {
        str(attrs["routable_link_id"])
        for _, _, attrs in graph.edges(data=True)
        if not attrs["baseline_available"]
        or float(attrs["treated_cost_s"]) < float(attrs["generalized_cost_s"]) - 1e-9
    }
    return graph, frozenset(improved)


def movement_screen_graph(
    graph: nx.DiGraph[str], transition: Transition, junction: JunctionCost | None = None
) -> nx.DiGraph[str]:
    """A :func:`screen_graph` expanded into movements, so turn and crossing costs count.

    Each movement adds ``transition``'s cost to both the baseline and the
    treated cost.  With ``junction``, a movement whose cost the treatment
    lowers takes the treated movement cost instead, and is keyed to its
    junction (``intervention_key`` ``J:<node>``) so it can be tried alone;
    a movement onto a treated link stays with the link.  Where the treatment
    also changes which side of a road the walker is on, the treated movement is
    an edge of its own that today's routes cannot use.  The virtual links
    joining states to their sinks are always available.
    """
    expanded = turn_graph(graph, transition, also=("treated_cost_s",))
    step = getattr(junction, "step", None)
    # turn_graph gives links alike in every way one dictionary, so a link's is replaced
    # by another here, never changed.  Those alike before and after share one again.
    before = list(expanded.edges(data=True))  # keeps each alive, so its id stays its own
    made: dict[tuple[object, ...], dict[str, Any]] = {}

    def put(a: str, b: str, attrs: dict[str, Any], **changes: Any) -> None:
        key = (id(attrs), *changes.items())
        if key not in made:
            made[key] = {**attrs, **changes}
        join(expanded, a, b, made[key])

    for a, b, attrs in before:
        if attrs.get("virtual"):
            put(a, b, attrs, baseline_available=True)
            continue
        if junction is None or a.startswith(SINK) or a.count(STATE) != 1 or b.count(STATE) != 1:
            continue  # a start node, or a state that is no plain arrival u-v
        u, v, side = arrival(a)
        _, w, after = arrival(b)
        treated_after = after
        if step is not None:
            treated = step(side, u, v, w)
            if treated is None:
                continue
            new, treated_after = treated
            movement = transition.step(side, u, v, w)[0].generalized_cost_s  # type: ignore[attr-defined]
        else:
            cost = junction(u, v, w)
            if cost is None:
                continue
            new, movement = cost, transition(u, v, w).generalized_cost_s
        link, link_treated = (
            float(attrs["generalized_cost_s"]) - movement,
            float(attrs["treated_cost_s"]) - movement,
        )
        if link_treated < link - 1e-9:
            continue
        if treated_after != after:
            put(
                a, state(v, w, treated_after), attrs, treated_cost_s=link + new,
                intervention_key=JUNCTION + v, baseline_available=False,
            )  # fmt: skip
            continue
        put(a, b, attrs, treated_cost_s=link + new, intervention_key=JUNCTION + v)
    return expanded


class NotExact(Exception):
    """A screen near the destination might differ from the whole network's."""

    def __init__(self, radius_m: float) -> None:
        super().__init__(f"needs a radius of {radius_m:.0f} m")
        self.radius_m = radius_m


def screen_cost_per_metre(graph: nx.DiGraph[str], xy: Mapping[str, tuple[float, float]]) -> float:
    """The least cost per metre of straight line of any link in a screen graph, today or treated.

    Turn and crossing costs only add to a link's (they may not be negative),
    so this bounds the movement graph too.
    """
    least = math.inf
    for u, v, attrs in graph.edges(data=True):
        cost = min(float(attrs["generalized_cost_s"]), float(attrs["treated_cost_s"]))
        a, b = xy.get(str(u)), xy.get(str(v))
        if not cost >= 0 or a is None or b is None:
            return math.nan
        metres = math.hypot(a[0] - b[0], a[1] - b[1])
        if metres > 0:
            least = min(least, cost / metres)
    return least


def _refusing(links: Links, field: str) -> Callable[[int], float]:
    """Raises the error of a link's cost that is no number, once a search tries the link."""
    return lambda link: float(links.attributes[links.kind[link]][field])


def _check_near(
    near: local.Near,
    search: nx.DiGraph[str],
    targets: list[str],
    origins: pd.DataFrame,
    reachable: set[str] | None,
) -> None:
    """Raise :class:`NotExact` unless every origin's cost today is below its bound."""
    present = [t for t in targets if t in search]
    costs: Mapping[str, float] = {}
    if present:
        links = links_of(search, backward=True)
        today = links.values(
            lambda a: (
                number_or_nan(a["generalized_cost_s"])
                if a.get("baseline_available", True)
                else math.inf
            )
        )
        least = least_costs(links, present, today, _refusing(links, "generalized_cost_s")).tolist()
        costs = {n: least[i] for n, i in links.position.items() if math.isfinite(least[i])}
    ok, needed = local.exact_homes(near, costs, origins.node_id.astype(str), reachable)
    if not ok:
        raise NotExact(needed)


def _movements(path: Iterable[str]) -> Iterable[tuple[str, str, str]]:
    """The movements u-v-w of a path of a movement graph, in order."""
    for a, b in itertools.pairwise(path):
        if a.count(STATE) == 1 and b.count(STATE) == 1 and not a.startswith(SINK):
            u, v, _ = arrival(a)
            yield u, v, arrival(b)[1]


def _walked(links: Links, path: list[int], home: str) -> list[str]:
    """The nodes of a route found from its destination, as walked from ``home``."""
    return [home, *(links.names[links.tails[number]] for number in reversed(path))]


def _treated_cost(attrs: Mapping[str, Any]) -> float:
    """A link's treated cost as NetworkX reads a weight: 1 without one, closed if ``None``."""
    cost = attrs.get("treated_cost_s", 1.0)
    return math.inf if cost is None else number_or_nan(cost)


def treated_flows(
    graph: nx.DiGraph[str],
    destination_nodes: Iterable[str],
    origins: pd.DataFrame,
    junction: JunctionCost | None = None,
) -> dict[str, float]:
    """Weight on each physical edge, and junction key, when everyone takes their
    best fully treated route.

    A walk that crosses a road while walking along it could do so at any junction it
    passes there, so its weight counts at each (``_WalkCrossing.could_use``).
    """
    destinations = [str(n) for n in destination_nodes if str(n) in graph]
    if not destinations:
        return {}
    links = links_of(graph, backward=True)
    treated = links.values(_treated_cost)
    tree = cheapest(links, destinations, treated, _refusing(links, "treated_cost_s"))
    reached = {links.names[i] for i in tree.order.tolist()}
    totals: defaultdict[str, float] = defaultdict(float)
    could_use = getattr(junction, "could_use", None)
    # Only what the movement graph can try: a bend or a split of a road is no junction.
    can_try = {attrs.get("intervention_key") for attrs in links.attributes}
    weights = origins.groupby(origins.node_id.astype(str)).weight.sum()
    for node, weight in weights.items():
        if str(node) not in reached:
            continue
        path = route_links(links, tree, str(node))
        steps = [links.attributes[links.kind[number]] for number in path]
        keys = set()
        for attrs in steps:
            if edge := attrs.get("physical_edge_id"):  # not a movement graph's virtual link
                totals[str(edge)] += float(weight)
            # A junction treatment's movement; one that only changes sides is counted below.
            key = attrs.get("intervention_key")
            if key and float(attrs["treated_cost_s"]) < float(attrs["generalized_cost_s"]) - 1e-9:
                totals[str(key)] += float(weight)
                keys.add(str(key))
        if could_use is not None:
            for other in (could_use(_movements(_walked(links, path, str(node)))) & can_try) - keys:
                totals[other] += float(weight)
    return dict(totals)


def whole_streets(sections: pd.DataFrame) -> pd.DataFrame:
    """One candidate per named street with several of ``sections``: all at once.

    A single block of a protected lane or sidewalk often changes nobody's
    route; treating the street can.  Pass only the sections people would use
    once treated, so the candidate is the useful stretch, not the whole street.
    """
    rows = []
    named = sections[~sections.name.astype(str).str.match(r"^(unnamed\b|$)")]
    for name, group in named.groupby("name", sort=True):
        if len(group) < 2:
            continue
        ids = sorted({p for value in group.physical_edge_ids for p in str(value).split(";")})
        rows.append(
            {
                "section_id": "W" + "+".join(group.section_id.astype(str)),
                "name": name,
                "place_kind": STREET,
                "place_streets": [name],
                "place_near": "",
                "section_count": len(group),
                "physical_edge_ids": ";".join(ids),
                "edge_count": len(ids),
                "length_m": float(group.length_m.sum()),
            }
        )
    return pd.DataFrame(rows, columns=list(sections.columns))


def fold_overlaps(table: pd.DataFrame) -> pd.DataFrame:
    """Keep each candidate that shares no link with a better one; fold the rest in.

    ``table`` is in order, best first.  A folded candidate (a section of a
    whole street listed above it) is dropped, and the best one folded into
    each kept row that saves anything is given in ``best_part_id`` and the
    ``best_part_`` place columns, with its ``best_part_minutes_saved``.
    """
    kept: list[Any] = []
    links: list[set[str]] = []
    part: dict[Any, Any] = {}
    for index, ids, saved in zip(
        table.index, table.physical_edge_ids, table.weighted_generalized_minutes_saved,
        strict=True,
    ):  # fmt: skip
        own = set(str(ids).split(";"))
        owner = next((k for k, taken in zip(kept, links, strict=True) if own & taken), None)
        if owner is None:
            kept.append(index)
            links.append(own)
        elif owner not in part and float(saved) > 0:  # the first folded in is the best
            part[owner] = index
    folded = table.loc[kept].copy()
    folded["best_part_id"] = [str(table.section_id[part[k]]) if k in part else "" for k in kept]
    for column, place in zip(PART_COLUMNS, PLACE_COLUMNS, strict=True):
        folded[column] = [table[place][part[k]] if k in part else _no_part(column) for k in kept]
    folded["best_part_minutes_saved"] = [
        float(table.weighted_generalized_minutes_saved[part[k]]) if k in part else math.nan
        for k in kept
    ]
    return folded


def _no_part(column: str) -> Any:
    """The value of a ``best_part_`` place column for a row with no best part."""
    value = NO_PART[PART_COLUMNS.index(column)]
    return list(value) if isinstance(value, list) else value


def _street_places(
    graph: nx.DiGraph[str],
    improved: frozenset[str],
    names: Mapping[str, str],
    flow: Mapping[str, float],
    candidates: int,
) -> pd.DataFrame:
    """Street candidates: whole streets and sections not on one, plus each
    chosen street's busiest sections, scored to name its best part."""

    def is_barrier(attrs: Mapping[str, Any]) -> bool:
        return str(attrs.get("routable_link_id")) in improved

    _, found = barrier_sections(graph, is_barrier, name_of=lambda pid, _a: names.get(pid, ""))
    if found.empty:
        return pd.DataFrame(columns=SECTION_COLUMNS)
    names_of = [[n, *c] for n, c in zip(found.name, found.cross_streets, strict=True)]
    sections = found.assign(place_kind=SECTION, place_near="", section_count=0)
    sections["place_streets"] = pd.Series(names_of, index=found.index, dtype=object)
    sections = sections[SECTION_COLUMNS]
    sections["treated_flow"] = [
        max(flow.get(p, 0.0) for p in ids.split(";")) for ids in sections.physical_edge_ids
    ]
    used = sections[sections.treated_flow.gt(0)]
    streets = whole_streets(used)
    streets["treated_flow"] = [
        max(flow.get(p, 0.0) for p in ids.split(";")) for ids in streets.physical_edge_ids
    ]
    on_street = used.name.isin(set(streets.name))
    places = pd.concat([used[~on_street], streets], ignore_index=True)
    places = places.sort_values(ORDER, ascending=ASCENDING).head(candidates)
    parts = used[on_street & used.name.isin(set(places.name))]
    parts = (
        parts.sort_values(ORDER, ascending=ASCENDING)
        .groupby("name", sort=False)
        .head(PARTS_PER_STREET)
    )
    return pd.concat([places, parts], ignore_index=True)


def _crossing_places(
    graph: nx.DiGraph[str],
    improved: frozenset[str],
    places: Places,
    flow: Mapping[str, float],
    candidates: int,
) -> pd.DataFrame:
    """Crossing candidates: each treated crossing way, and each treated junction."""
    pieces: defaultdict[str, set[str]] = defaultdict(set)
    for _, _, attrs in graph.edges(data=True):
        if str(attrs.get("routable_link_id")) in improved:
            pid = str(attrs.get("physical_edge_id"))
            pieces[places.crossing_of.get(pid, way_of(pid))].add(pid)
    rows = [
        {
            "section_id": f"X:{way}",
            "name": "",
            "place_kind": CROSSING,
            "place_streets": crossed,
            "place_near": near,
            "section_count": 0,
            "physical_edge_ids": ";".join(sorted(ids)),
            "edge_count": len(ids),
            "length_m": places.length(ids),
            "treated_flow": max(flow.get(p, 0.0) for p in ids),
        }
        for way, ids in pieces.items()
        for crossed, near in [places.crossing_names(ids)]
    ]
    rows += [
        {
            "section_id": keys[0], "name": "", "place_kind": JUNCTION_PLACE,
            "place_streets": streets, "place_near": near, "section_count": 0,
            "physical_edge_ids": ";".join(keys), "edge_count": len(keys), "length_m": 0.0,
            "treated_flow": max(flow[k] for k in keys),
        }
        for _, keys in junction_groups(places, flow)
        # Named from the node it is listed by, as junction_groups labels it.
        for streets, near in [places.junction_names(keys[0][len(JUNCTION) :])]
    ]  # fmt: skip
    table = pd.DataFrame(rows, columns=[*SECTION_COLUMNS, "treated_flow"])
    table = table[table.treated_flow.gt(0)]
    return table.sort_values(ORDER, ascending=ASCENDING).head(candidates)


def improvement_screen(
    graph: nx.DiGraph[str],
    destination_nodes: Iterable[str],
    origins: pd.DataFrame,
    *,
    improved: frozenset[str],
    edges: gpd.GeoDataFrame,
    mode: Mode,
    candidates: int,
    time_limit_min: float | None,
    movements: Transition | None = None,
    treatment: Treatment | None = None,
    junction: JunctionCost | None = None,
    near: local.Near | None = None,
    reachable: set[str] | None = None,
    searched: nx.DiGraph[str] | None = None,
) -> gpd.GeoDataFrame:
    """Rank the places where ``treatment`` saves the most route-cost minutes (generalized cost).

    Places that save less than :data:`MIN_MINUTES_SAVED` weighted minutes
    (0.0 to one decimal) are left out, so fewer than ``candidates`` may be
    listed; so is a whole street's best section when it saves that little.

    ``treatment`` defaults to the mode's street treatment.  For a street
    treatment, ``candidates`` places are tried: whole streets and sections not
    on one, by their flow once everything is treated, and each whole street's
    busiest sections are tried as well and folded into it (see
    :func:`fold_overlaps`).  For a crossing treatment, the candidates are
    crossing ways and, with ``junction`` (from :func:`junction_cost`), the
    junctions where it lowers the movement cost.

    ``graph`` comes from :func:`screen_graph`; ``origins`` needs ``node_id``,
    ``weight`` and ``snap_travel_time_s``.  Only people who can reach the
    destination today are counted; with ``time_limit_min`` only those whose
    best route today fits the limit.  An optional ``within_limit`` column marks
    them, so candidates are found from the same people's routes: a place only
    people beyond the limit would use saves nothing.  With ``movements`` (a
    preset's turn and crossing costs), sections are found on ``graph`` but
    routes are found on its movement graph, so those costs count in the
    minutes saved.

    With ``near`` (from :func:`walkbike_routes.routing.local.near`, its
    ``per_m`` from :func:`screen_cost_per_metre`), routes are found only on
    the streets in its circle; candidates are still drawn from ``graph``, and
    each holds a street some route uses, so it is in the circle.  A treatment only lowers costs, so when every
    origin's cost today is below its bound, every candidate's is too, and the
    result is the whole network's; otherwise :class:`NotExact` is raised with
    the radius asked for.  ``reachable`` (street nodes that reach the
    destination on the whole network, by :func:`~walkbike_routes.routing.local.reaches`)
    lets an origin that reaches nothing anywhere pass.

    ``searched`` is the movement graph of ``near``'s streets (of ``graph`` without
    it), from :func:`movement_screen_graph` with the same ``movements`` and
    ``junction``.  It is only read, so screens that differ just in whose routes
    count (as at each time limit) can share one; it is built here when not given.
    """
    treatment = treatment or treatments(mode)[0]
    destinations = [str(n) for n in destination_nodes]  # read once; it may be an iterator
    # Routes are found near the destination; places are drawn from the whole
    # network, so a street's sections and their names are the same either way.
    routed = graph if near is None else cast("nx.DiGraph[str]", near.graph)
    search, targets = routed, [n for n in destinations if n in routed]
    if movements is not None:
        search = (
            searched if searched is not None else movement_screen_graph(routed, movements, junction)
        )
        targets = [sink(n) for n in destinations if n in routed]
    if near is not None:
        _check_near(near, search, targets, origins, reachable)
    empty = gpd.GeoDataFrame(columns=SCREEN_COLUMNS, geometry="geometry", crs=edges.crs)
    if candidates <= 0 or not (improved or (junction is not None and movements is not None)):
        return empty
    cohort = origins
    if time_limit_min and "within_limit" in origins:
        cohort = origins[origins.within_limit.astype(bool)]
    flow = treated_flows(search, targets, cohort, junction)
    places = Places(edges)
    if treatment.at_crossings:
        top = _crossing_places(graph, improved, places, flow, candidates)
    else:
        top = _street_places(graph, improved, edge_names(edges), flow, candidates)
    if top.empty:
        return empty
    result = generalized_cost_reduction_screen(
        search,
        targets,
        origins,
        {
            str(section): str(ids).split(";")
            for section, ids in zip(top.section_id, top.physical_edge_ids, strict=True)
        },
        lambda attrs: float(attrs["treated_cost_s"]),
        cost_field="generalized_cost_s",
        cost_units_per_minute=60.0,
        physical_time_field="travel_time_s",
        origin_access_time_field="snap_travel_time_s",
        physical_time_limits_minutes=(time_limit_min,) if time_limit_min else (),
        baseline_available_field="baseline_available",
        minute_thresholds=SAVED_MINUTES,
    ).rename(
        columns={
            f"weight_saving_at_least_{str(m).replace('.', 'p')}_minutes": column
            for m, column in HELPED_COLUMNS.items()
        }
    )
    table = top.merge(result, left_on="section_id", right_on="intervention_id")
    # On a tie the bigger place goes first, so a whole street saving no more
    # than its best section is listed as the street, with that section as its part.
    table = table.sort_values(
        ["weighted_generalized_minutes_saved", "edge_count", "section_id"],
        ascending=[False, False, True],
    )
    table = fold_overlaps(table)
    # A place that saves nothing is not listed: the list may be shorter than
    # ``candidates`` rather than padded with places that do not help.
    saved = table.weighted_generalized_minutes_saved.astype(float)
    table = table[saved >= MIN_MINUTES_SAVED].reset_index(drop=True)
    if table.empty:
        return empty
    # Nor is a best section that saves nothing on its own.
    weak = table.best_part_minutes_saved.astype(float) < MIN_MINUTES_SAVED
    table["best_part_id"] = table.best_part_id.where(~weak, "")
    for column in PART_COLUMNS:
        table[column] = [
            _no_part(column) if w else v for v, w in zip(table[column], weak, strict=True)
        ]
    table.loc[weak, "best_part_minutes_saved"] = math.nan
    table["rank"] = range(1, len(table) + 1)
    table["treatment"] = treatment.key
    table["geometry"] = gpd.GeoSeries(
        [
            unary_union(
                [
                    places.point(p) if p.startswith(JUNCTION) else places.lines[p]
                    for p in str(ids).split(";")
                ]
            )
            for ids in table.physical_edge_ids
        ],
        index=table.index,
        crs=edges.crs,
    )
    oneway = edges.get("oneway", pd.Series("", index=edges.index)).astype(str).str.lower()
    one_way = set(edges.physical_edge_id[oneway.isin(ONE_WAY)].astype(str))
    table["oneway_streets"] = [
        unary_union([places.lines[p] for p in str(ids).split(";") if p in one_way]).wkb
        for ids in table.physical_edge_ids
    ]
    return gpd.GeoDataFrame(table[SCREEN_COLUMNS], geometry="geometry", crs=edges.crs)


def priorities(
    screen: pd.DataFrame, rows: int = PRIORITY_ROWS, share: float = PRIORITY_SHARE
) -> pd.DataFrame:
    """The places worth listing: for each kind of change, in the order the run wrote
    them, at most ``rows``, numbered from 1.

    Signals, crosswalks, sidewalks and bike lanes must help :data:`PRIORITY_PEOPLE`
    people.
    Sidewalks and bike lanes are ordered by minutes saved per mile of street
    (``minutes_per_mile``, with ``miles`` the length of the street), the rest by
    minutes saved.  Places under ``share`` of the best of their kind, by the
    figure they are ordered by, are left out.

    Kinds are cut separately, not ranked against each other: the screen knows what
    each change saves, not what it costs, and a signal costs far less than a long
    sidewalk.
    """
    if screen.empty:
        return screen
    kept = []
    for _, kind in screen.groupby(screen.treatment.astype(str), sort=False):
        name = str(kind.treatment.iloc[0])
        ranked = kind.sort_values("rank").assign(miles=math.nan, minutes_per_mile=math.nan)
        if name in PEOPLE_KINDS:
            ranked = ranked[people_helped(ranked).map(tidy) >= PRIORITY_PEOPLE]
        saved = ranked.weighted_generalized_minutes_saved.astype(float)
        if name in PER_MILE_KINDS and len(ranked):
            sides = ranked.get("oneway_streets", pd.Series(None, index=ranked.index, dtype=object))
            ranked["miles"] = [
                street_miles(g, _shape(s)) for g, s in zip(ranked.geometry, sides, strict=True)
            ]
            saved = saved / ranked.miles.clip(lower=MIN_MILES)
            ranked["minutes_per_mile"] = saved
            ranked = ranked.sort_values("minutes_per_mile", ascending=False, kind="stable")
            saved = saved[ranked.index]
        # A place saving exactly the share is kept despite float roundoff
        # (0.1 * 3.0 is 0.30000000000000004).
        floor = share * saved.max() * (1 - SHARE_TOLERANCE)
        best = ranked[saved >= floor].head(rows) if len(ranked) else ranked
        kept.append(best.assign(rank=range(1, len(best) + 1)))
    return pd.concat(kept)


def _shape(saved: object) -> BaseGeometry | None:
    """A saved ``oneway_streets`` value's shape; None for a run saved without it."""
    return wkb.loads(saved) if isinstance(saved, bytes) else None


def people_helped(screen: pd.DataFrame) -> pd.Series:
    """The people each saved place helps by its kind's :data:`HELPED_MINUTES` or more.

    A run saved without those columns has only the people helped at all.
    """
    found = screen.benefiting_weight.astype(float).copy()
    bars = screen.treatment.astype(str).map(HELPED_MINUTES_BY_KIND).fillna(HELPED_MINUTES)
    for minutes, column in HELPED_COLUMNS.items():
        if column in screen:
            saved = screen[column].astype(float)
            found = found.where(bars.ne(minutes) | saved.isna(), saved)
    return found


def helped(row: Mapping[Any, Any]) -> float:
    """:func:`people_helped` for one row."""
    return float(people_helped(pd.DataFrame([dict(row)])).iloc[0])


def street_miles(geometry: BaseGeometry, oneway: BaseGeometry | None = None) -> float:
    """The length of a street in miles, each side of a divided road counting half.

    ``oneway`` is the part of it on one-way streets: each side of a divided road is
    mapped as one, so a two-way street that turns back beside itself counts in full.
    Without it (a run saved before it was) any two lines side by side are two sides.
    """
    sides = geometry if oneway is None else oneway
    lines = [
        p for p in getattr(sides, "geoms", [sides]) if p.geom_type == "LineString" and p.length
    ]
    metres = float(geometry.length)
    for i, line in enumerate(lines):
        pieces = max(1, math.ceil(line.length / PIECE_M))
        for k in range(pieces):
            along = (k + 0.5) * line.length / pieces
            at = line.interpolate(along)
            beside = sum(
                _runs_beside(other, at, _bearing(line, along, 10.0))
                for j, other in enumerate(lines)
                if j != i
            )
            metres -= line.length / pieces * beside / (1 + beside)
    return metres / METRES_PER_MILE


def _runs_beside(line: LineString, at: Point, bearing: float) -> bool:
    """Whether ``line`` runs the same way next to a point, rather than on from it."""
    if line.distance(at) > DIVIDED_M:
        return False
    along = line.project(at)
    if not 0.0 < along < line.length:
        return False
    difference = abs(_bearing(line, along, 10.0) - bearing)
    return min(difference, 180.0 - difference) <= DIVIDED_DEG


def length_words(row: Mapping[Any, Any]) -> str:
    """A listed sidewalk's or bike lane's length and minutes saved per mile; "" for others."""
    miles, rate = row.get("miles"), row.get("minutes_per_mile")
    if miles is None or rate is None or pd.isna(miles) or pd.isna(rate):
        return ""
    return f"{miles:.2f} mi, {rate:,.0f} min saved per mile"


def _place_keys(rows: pd.DataFrame) -> pd.Series:
    """What makes rows of several destinations' screens one place: the street's name for
    a whole street and any section of it, within a treatment, else the ``section_id``."""
    ids = rows.section_id.astype(str)
    if "place_kind" not in rows:
        return ids
    names = [
        str(streets[0]) if kind in (STREET, SECTION) and len(streets) else ""
        for kind, streets in zip(rows.place_kind, rows.place_streets, strict=True)
    ]
    whole = {
        (t, n) for t, k, n in zip(rows.treatment, rows.place_kind, names, strict=True)
        if k == STREET
    }  # fmt: skip
    return pd.Series(
        [
            f"street {n}" if n and (t, n) in whole else i
            for t, n, i in zip(rows.treatment, names, ids, strict=True)
        ],
        index=rows.index,
    )


def _whole_street(group: pd.DataFrame) -> dict[str, Any]:
    """One street's place, covering every stretch of it that ``group``'s rows hold."""
    street = group[group.place_kind.eq(STREET)].iloc[0]
    sections = sorted({s for i in group.section_id for s in str(i).removeprefix("W").split("+")})
    out: dict[str, Any] = {
        "section_id": "W" + "+".join(sections),
        "section_count": len(sections),
        "place_kind": STREET,
        "place_streets": street.place_streets,
        "place_near": "",
    }
    if "physical_edge_ids" in group:
        edges = {e for ids in group.physical_edge_ids for e in str(ids).split(";")}
        out["physical_edge_ids"] = ";".join(sorted(edges))
    if "geometry" in group:
        out["geometry"] = unary_union(list(group.geometry))
        out["length_m"] = float(out["geometry"].length)
    if "oneway_streets" in group:
        sides = [_shape(s) for s in group.oneway_streets]
        out["oneway_streets"] = None if None in sides else unary_union(sides).wkb
    return out


def combined(screens_by_destination: Mapping[str, pd.DataFrame]) -> pd.DataFrame:
    """Several destinations' saved screens as one: each change at each place once.

    A change (``treatment``) at a place (``section_id``) listed for several
    destinations gets their minutes saved and people helped added up, so a
    crossing that helps three schools ranks on all three.  A whole street is
    one place by its name, though each destination's stretch of it (and so its
    ``section_id``) differs; a lone section of it listed for another destination
    joins it, and the row covers all their stretches.  A destination that lists
    two pieces of one street counts only the better one.  ``by_destination``
    holds ``(destination, minutes)`` pairs, most first.  Any other
    place's words and shape are those of its first listing.  There is no single "counted" total
    or best part across destinations, so those are left empty.  Ranks run
    within each treatment, most minutes first.

    Each destination's screen holds only its own top places, so a change that
    one destination ranked too low to save adds nothing from that destination:
    the sums are at least what is shown, never more.
    """
    frames = [
        frame.assign(_destination=str(name))
        for name, frame in screens_by_destination.items()
        if not frame.empty
    ]
    if not frames:
        return pd.DataFrame()
    every = pd.concat(frames, ignore_index=True)
    rows = []
    keys = [every.treatment.astype(str), _place_keys(every)]
    for _, group in every.groupby(keys, sort=False):
        first = group.iloc[0].to_dict()
        # A destination can list two pieces of one street; the same people may gain from
        # both, so only its better piece counts, and the sum stays a lower bound.
        counted = group.sort_values(
            "weighted_generalized_minutes_saved", ascending=False, kind="stable"
        ).drop_duplicates("_destination")
        saved = counted.weighted_generalized_minutes_saved.astype(float)
        pairs = sorted(zip(counted._destination, saved, strict=True), key=lambda p: (-p[1], p[0]))
        first.update(
            weighted_generalized_minutes_saved=float(saved.sum()),
            benefiting_weight=float(counted.benefiting_weight.astype(float).sum()),
            **{
                c: float(
                    counted[c].astype(float).fillna(counted.benefiting_weight.astype(float)).sum()
                )
                for c in HELPED_COLUMNS.values()
                if c in counted
            },
            analyzed_weight=float("nan"),
            best_part_minutes_saved=float("nan"),
            by_destination=pairs,
        )
        for column, empty in zip(PART_COLUMNS, NO_PART, strict=True):
            first[column] = empty
        if first.get("place_kind") == STREET or group.section_id.nunique() > 1:
            first.update(_whole_street(group))
        first["best_part_id"] = ""  # review BC-2: no destination's best part is the sum's
        rows.append(first)
    out = pd.DataFrame(rows).drop(columns="_destination")
    out = out.sort_values(
        ["treatment", "weighted_generalized_minutes_saved", "section_id"],
        ascending=[True, False, True],
        kind="stable",
    )
    out["rank"] = out.groupby("treatment").cumcount() + 1
    if "geometry" in out:
        crs = next((f.crs for f in frames if isinstance(f, gpd.GeoDataFrame)), None)
        out = gpd.GeoDataFrame(out, geometry="geometry", crs=crs)
    return out.reset_index(drop=True)


def place_label(kind: str, streets: Iterable[str], near: str, sections: int) -> str:
    """A place in words, from its saved data (see :data:`PLACE_COLUMNS`)."""
    names = [str(s) for s in streets]
    if kind == SECTION:
        return section_label(names[0], names[1:])
    if kind == STREET:
        return street_label(names[0], int(sections))
    if kind == CROSSING:
        return crossing_label(names, str(near))
    if kind == JUNCTION_PLACE:
        return junction_label(names, str(near))
    raise ValueError(f"unknown kind of place {kind!r}")


def label(row: Mapping[Any, Any] | pd.Series) -> str:
    """A saved screen row's place in words."""
    return place_label(*(row[c] for c in PLACE_COLUMNS))


def best_part_label(row: Mapping[Any, Any] | pd.Series) -> str:
    """A saved screen row's best part in words, as part of the row's place; "" when it has none.

    A section between two cross streets is given by them alone ("1st to 2nd"),
    since its street is the row's.
    """
    kind, streets, near, sections = (row.get(c) for c in PART_COLUMNS)
    if not isinstance(kind, str) or not kind:
        return ""
    names = [str(s) for s in streets] if streets is not None else []
    if kind == SECTION and len(names) >= 3:
        return span_label(names[1], names[2])
    return place_label(kind, names, str(near), int(sections or 0))


def treatment_label(key: object) -> str:
    """A saved screen row's treatment in words."""
    return TREATMENT_WORDS[str(key)]
