"""Names and shapes of places on the street network, shared by the screens and the exposure lists.

A junction drawn as several nodes is one place; a mapped crossing made of
several pieces is one place; a run of links is named by its street and the
streets it meets.
"""

from __future__ import annotations

import itertools
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

import geopandas as gpd
import networkx as nx
import pandas as pd
from shapely.geometry import Point
from shapely.ops import unary_union

JUNCTION = "J:"  # the intervention key of a junction treatment: J:<node>


NEAR_M = 80.0  # a street this close names a place near it
FAR_M = 300.0  # how far a stretch with no street near either end looks (bsc#219)
JUNCTION_JOIN_M = 60.0  # nodes of one junction (a divided road's two carriageways)


def crossing_ways(edges: gpd.GeoDataFrame) -> pd.Series:
    """Mapped crossings: links that cross a road rather than run along one."""
    blank = pd.Series("", index=edges.index)
    crossed = edges.get("crossed_road", blank).fillna("").astype(str).str.strip().ne("")
    across = edges.get("movement_type", blank).fillna("").astype(str).eq("across")
    return crossed | across


def edge_names(edges: gpd.GeoDataFrame) -> dict[str, str]:
    """Street names by physical edge, or the road type for unnamed ones."""
    blank = pd.Series("", index=edges.index)
    names = edges.get("name", blank).fillna("").astype(str).str.strip()
    kinds = edges.get("highway", blank).fillna("").astype(str).str.replace("_", " ")
    labels = [
        name or (f"unnamed {kind}" if kind else "unnamed link")
        for name, kind in zip(names, kinds, strict=True)
    ]
    return dict(zip(edges.physical_edge_id.astype(str), labels, strict=True))


def way_of(physical_edge_id: str) -> str:
    """The mapped way a physical edge is a piece of (``w123-0`` is a piece of ``w123``)."""
    return re.sub(r"-\d+$", "", physical_edge_id)


def same_junction(places: Places, a: str, b: str) -> bool:
    """Whether nodes ``a`` and ``b`` are one junction drawn as several nodes.

    They are within JUNCTION_JOIN_M, and either share two street names, or
    share one (a divided road) and are joined by a link of another name or
    none: the gap between its carriageways.  Two side streets a few metres
    apart along one road are joined by that road, so they stay two junctions.
    """
    pa, pb = places.points.get(a), places.points.get(b)
    if a == b or pa is None or pb is None or pa.distance(pb) > JUNCTION_JOIN_M:
        return a == b
    shared = places.streets_at.get(a, set()) & places.streets_at.get(b, set())
    if len(shared) >= 2:
        return True
    between = places.links.get(frozenset((a, b)), set())
    return bool(shared) and any(name not in shared for name in between)


def junction_groups(places: Places, flow: Mapping[str, float]) -> list[tuple[str, list[str]]]:
    """Junction keys with flow; the nodes of one junction (:func:`same_junction`) are one.

    Groups are connected components, so the order nodes come in does not matter.
    Each group is listed with its keys busiest first, the busiest groups first,
    and is named from its busiest key, the node it is listed by, and what is
    near that node (:meth:`Places.place_nodes`).
    """
    keys = sorted(
        (k for k, value in flow.items() if k.startswith(JUNCTION) and value > 0),
        key=lambda k: (-flow[k], k),
    )
    # Joined by each node's own streets, as before the whole junction named
    # them (review PN-1): that name would join nodes same_junction keeps apart.
    label = {k: junction_label(*places.node_names(k[len(JUNCTION) :])) for k in keys}
    point = {k: places.points.get(k[len(JUNCTION) :]) for k in keys}
    joined: nx.Graph[str] = nx.Graph()
    joined.add_nodes_from(keys)
    for n, a in enumerate(keys):
        for b in keys[n + 1 :]:
            pa, pb = point[a], point[b]
            if pa is None or pb is None or pa.distance(pb) > JUNCTION_JOIN_M:
                continue
            if label[a] == label[b] or same_junction(
                places, a[len(JUNCTION) :], b[len(JUNCTION) :]
            ):
                joined.add_edge(a, b)
    rank = {k: n for n, k in enumerate(keys)}
    groups = [sorted(c, key=rank.__getitem__) for c in nx.connected_components(joined)]
    groups.sort(key=lambda g: rank[g[0]])
    return [(places.junction(g[0][len(JUNCTION) :]), g) for g in groups]


class Places:
    """Names and shapes for crossing and junction candidates."""

    def __init__(self, edges: gpd.GeoDataFrame) -> None:
        crossing = crossing_ways(edges)
        named = edges.get("name", pd.Series("", index=edges.index)).fillna("").astype(str)
        blank = pd.Series("", index=edges.index)
        ends_u = edges.get("u", blank).astype(str)  # a made-up network may lack node ids
        ends_v = edges.get("v", blank).astype(str)
        self.lines = dict(zip(edges.physical_edge_id.astype(str), edges.geometry, strict=True))
        # Which crossing each piece belongs to: pieces of one way, or meeting on the
        # road crossed, share one crossing (``crossing_group``) and split its cost.
        group = edges.get("crossing_group", blank).fillna("").astype(str)
        self.crossing_of = {
            pid: g or way_of(pid)
            for pid, g in zip(edges.physical_edge_id.astype(str), group, strict=True)
        }
        self.ends: dict[str, tuple[str, str]] = dict(
            zip(edges.physical_edge_id.astype(str), zip(ends_u, ends_v, strict=True), strict=True)
        )  # fmt: skip
        self.streets_at: defaultdict[str, set[str]] = defaultdict(set)
        self.links: defaultdict[frozenset[str], set[str]] = defaultdict(set)  # names between
        self.points: dict[str, Point] = {}
        for u, v, name, across, line in zip(
            ends_u, ends_v, named.str.strip(), crossing,
            edges.geometry, strict=True,
        ):  # fmt: skip
            parts = list(getattr(line, "geoms", [line]))  # a multipart edge has no coords
            self.points.setdefault(u, Point(parts[0].coords[0]))
            self.points.setdefault(v, Point(parts[-1].coords[-1]))
            self.links[frozenset((u, v))].add(name)
            if name and not across:
                self.streets_at[u].add(name)
                self.streets_at[v].add(name)
        keep = (~crossing & named.str.strip().ne("")).to_numpy()
        self.streets = gpd.GeoDataFrame(
            {"name": named.str.strip().to_numpy()[keep]},
            geometry=edges.geometry.to_numpy()[keep],
            crs=edges.crs,
        )
        self._cells: dict[tuple[int, int], list[str]] | None = None
        self._junctions: dict[str, frozenset[str]] = {}
        self._node_names: dict[str, tuple[list[str], str]] = {}
        self._places: dict[frozenset[str], frozenset[str]] = {}

    def junction_nodes(self, node: str) -> frozenset[str]:
        """Every node of the junction at ``node``, whatever carries flow.

        Nodes join when :func:`same_junction` says so, followed from node to
        node, so a junction is the same place in every list it is in (bsc#222).
        """
        if node in self._junctions:
            return self._junctions[node]
        if self._cells is None:
            self._cells = defaultdict(list)
            for n, point in self.points.items():
                self._cells[_cell(point)].append(n)
        seen, todo = {node}, [node]
        while todo:
            here = todo.pop()
            if here not in self.points:
                continue
            i, j = _cell(self.points[here])
            for di, dj in itertools.product((-1, 0, 1), repeat=2):
                for other in self._cells.get((i + di, j + dj), ()):
                    if other not in seen and same_junction(self, here, other):
                        seen.add(other)
                        todo.append(other)
        found = frozenset(seen)
        for n in found:
            self._junctions[n] = found
        return found

    def place_nodes(self, node: str) -> frozenset[str]:
        """The nodes a junction place listed by ``node`` is named from.

        Its own junction (:meth:`junction_nodes`), and the junction of every
        node within JUNCTION_JOIN_M of one of its nodes with the same streets of
        its own as that node, which :func:`junction_groups` may list with it.
        One step from the junction only: followed further, a road's plain
        vertices, which share its name, would carry a junction's streets to one
        far along it (reviews PN-8, PN-10). It depends on the junction alone,
        not on which of its nodes is listed or which nodes carry flow, so the
        place has one name in every list (reviews PN-7, PN-11).
        """
        own = self.junction_nodes(node)
        if own in self._places:
            return self._places[own]
        assert self._cells is not None  # junction_nodes built the grid
        found = set(own)
        for centre in sorted(n for n in own if n in self.points):
            here, label = self.points[centre], junction_label(*self.node_names(centre))
            i, j = _cell(here)
            for di, dj in itertools.product((-1, 0, 1), repeat=2):
                for other in self._cells.get((i + di, j + dj), ()):
                    if (
                        other not in found
                        and here.distance(self.points[other]) <= JUNCTION_JOIN_M
                        and junction_label(*self.node_names(other)) == label
                    ):
                        found |= self.junction_nodes(other)
        self._places[own] = frozenset(found)
        return self._places[own]

    def junction(self, *nodes: str) -> str:
        return junction_label(*self.junction_names(*nodes))

    def junction_names(self, *nodes: str) -> tuple[list[str], str]:
        """The streets meeting at the places of ``nodes`` (:meth:`place_nodes`),
        and the street nearest them when that says more."""
        every = frozenset[str]().union(*(self.place_nodes(n) for n in nodes))
        found = sorted(set().union(*(self.streets_at.get(n, set()) for n in every)))
        if len(found) > 1:
            return found, ""
        # No street, or one meeting itself here: say which cross street is near the
        # junction's middle, the same whichever of its nodes a list uses (review PN-2).
        points = [self.points[n] for n in sorted(every) if n in self.points]
        if not points:
            return found, ""
        middle = Point(
            sum(q.x for q in points) / len(points), sum(q.y for q in points) / len(points)
        )
        return found, self._nearest(middle, set(found))

    def node_names(self, node: str) -> tuple[list[str], str]:
        """The streets meeting at ``node`` alone, and the street nearest it when that says more."""
        if node in self._node_names:
            return self._node_names[node]
        self._node_names[node] = self._own_names(node)
        return self._node_names[node]

    def _own_names(self, node: str) -> tuple[list[str], str]:
        found = sorted(self.streets_at.get(node, set()))
        if len(found) > 1:
            return found, ""
        return found, self._nearest(self.points[node], set(found)) if node in self.points else ""

    def crossing(self, ids: Iterable[str]) -> str:
        return crossing_label(*self.crossing_names(ids))

    def crossing_names(self, ids: Iterable[str]) -> tuple[list[str], str]:
        """The streets a crossing crosses, and the street nearest it."""
        ids = list(ids)
        nodes = {n for p in ids for n in self.ends.get(p, ())}
        crossed = sorted({s for n in nodes for s in self.streets_at.get(n, set())})
        line = unary_union([self.lines[p] for p in ids])
        return crossed, self._nearest(line.centroid, set(crossed))

    def length(self, ids: Iterable[str]) -> float:
        return float(sum(self.lines[p].length for p in ids))

    def street_near(self, node: str, besides: set[str], within_m: float = NEAR_M) -> str:
        """The named street nearest ``node``, other than ``besides``; "" if none is close."""
        return self._nearest(self.points[node], besides, within_m) if node in self.points else ""

    def street_near_point(self, point: Point, besides: set[str], within_m: float = NEAR_M) -> str:
        """The named street nearest ``point``, other than ``besides``; "" if none is close."""
        return self._nearest(point, besides, within_m)

    def _nearest(self, point: Point, besides: set[str], within_m: float = NEAR_M) -> str:
        others = self.streets[~self.streets.name.isin(besides)]
        if others.empty:
            return ""
        distance = others.distance(point).to_numpy(dtype=float)
        best = int(distance.argmin())
        return str(others.name.iloc[best]) if distance[best] <= within_m else ""

    def point(self, key: str) -> Point:
        return self.points[key[len(JUNCTION) :]]


def _cell(point: Point) -> tuple[int, int]:
    """The grid square of ``point``, JUNCTION_JOIN_M on a side, for finding near nodes."""
    return int(point.x // JUNCTION_JOIN_M), int(point.y // JUNCTION_JOIN_M)


SIDES = (("west", "east"), ("south", "north"))  # along x, along y


def _ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def tell_apart_lists(*frames: gpd.GeoDataFrame) -> None:
    """Give places that share a ``label`` across ``frames`` a side, as :func:`tell_apart`.

    One mode's streets and crossings are listed together on a site, so a street
    and a crossing must not read alike either (bsc#219). Each list has already
    told its own places apart; this changes only labels shared between lists.
    """
    rows = [
        {"label": label, "geometry": shape, "at": (n, i)}
        for n, frame in enumerate(frames)
        if "label" in frame and len(frame)
        for i, label, shape in zip(frame.index, frame["label"], frame.geometry, strict=True)
    ]
    seen: defaultdict[str, set[int]] = defaultdict(set)
    for row in rows:
        seen[str(row["label"])].add(row["at"][0])
    shared = [row for row in rows if len(seen[str(row["label"])]) > 1]
    if not shared:
        return
    before = [row["label"] for row in shared]
    tell_apart(shared, taken={str(row["label"]) for row in rows})
    for row, old in zip(shared, before, strict=True):
        if row["label"] != old:
            n, i = row["at"]
            frames[n].loc[i, "label"] = row["label"]


def tell_apart(rows: list[dict[str, Any]], taken: set[str] | None = None) -> None:
    """Give places of one list that share a ``label`` a side, so no two read alike (bsc#219).

    The side is along the direction they are most spread out: "(west)" and
    "(east)" for two, "(1st from the west)" and so on for more.  Each row's
    ``geometry`` gives where it is.
    """
    alike: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        alike[str(row["label"])].append(row)
    taken = set(alike) | (taken or set())
    for label, same in alike.items():
        if len(same) < 2:
            continue
        centres = [row["geometry"].centroid for row in same]
        xs, ys = [c.x for c in centres], [c.y for c in centres]
        axis = 0 if max(xs) - min(xs) >= max(ys) - min(ys) else 1
        low, high = SIDES[axis]
        order = sorted(range(len(same)), key=lambda k: ((xs, ys)[axis][k], k))
        for place, k in enumerate(order):
            side = (low, high)[place] if len(same) == 2 else f"{_ordinal(place + 1)} from the {low}"
            named, extra = f"{label} ({side})", 1
            while named in taken:  # a mapped name can look like a side (review PN-3)
                extra += 1
                named = f"{label} ({side}, {extra})"
            taken.add(named)
            same[k]["label"] = named


class UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def add(self, item: str) -> None:
        self.parent.setdefault(item, item)

    def find(self, item: str) -> str:
        root = item
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[item] != root:
            self.parent[item], item = root, self.parent[item]
        return root

    def union(self, left: str, right: str) -> None:
        left_root = self.find(left)
        right_root = self.find(right)
        if left_root != right_root:
            self.parent[max(left_root, right_root)] = min(left_root, right_root)


def section_label(name: str, cross_streets: list[str]) -> str:
    """Describe a section by its street and the comfortable streets it meets."""
    street = name or "Unnamed link"
    if len(cross_streets) >= 2:
        return f"{street}: {span_label(cross_streets[0], cross_streets[1])}"
    if cross_streets:
        return f"{street} near {cross_streets[0]}"
    return street


def span_label(start: str, end: str) -> str:
    """The stretch of a street between two cross streets."""
    return f"{start} to {end}"


def junction_label(streets: list[str], near: str) -> str:
    """Name a junction by the streets meeting there, or the one and the street near it."""
    if not streets:
        return f"Junction near {near}" if near else "Junction"
    if len(streets) == 1:
        return f"{streets[0]} near {near}" if near else streets[0]
    return ", ".join(streets[:-1]) + " and " + streets[-1]


def crossing_label(crossed: list[str], near: str) -> str:
    """Name a crossing by the streets it crosses and the street near it."""
    label = "Crossing of " + " and ".join(crossed) if crossed else "Crossing"
    return f"{label} near {near}" if near else label


def street_label(name: str, sections: int) -> str:
    """Name a whole street tried at once, by how many sections it joins; 0 leaves them out."""
    return f"{name} ({sections} sections)" if sections else name
