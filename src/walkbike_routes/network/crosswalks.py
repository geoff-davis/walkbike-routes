"""Where a junction's crosswalk is mapped: on crossings beside it, not on its node.

OpenStreetMap puts a crosswalk on its own node, or on a crossing way, a few
metres along a leg; it seldom tags the junction's centre node (#178, #180).
:class:`NearbyCrosswalks` reads the paint where a road is crossed at a
junction from every crossing of that road within :data:`CROSSWALK_NEAR_M`:

- a crossing counts only where it meets a piece of the road within reach of
  the junction, and a crossing way only where its road class is that piece's
  class, so a side street's crossing beside the road does not count;
- a crossing way is marked unless tagged unmarked, as where a route uses it;
- a node at an end of a crossing way that counts is read through the way,
  whose marking ingestion already settled (``osm_streets.crossing_attributes``);
  any other node's own paint counts, the junction node's too;
- any marked crossing marks the junction; otherwise an unmarked one leaves it
  unmarked; with none it is unknown ("").

The ranked crossings (``analysis.exposure_crossings``) and the walking route
model (``network.broach_walk``) both read it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

import geopandas as gpd
from shapely import STRtree
from shapely.geometry import Point

CROSSWALK_NEAR_M = 20.0  # a crossing of the road within this of the node marks the junction
ON_ROAD_M = 1.0  # a mapped crossing within this of a road's line crosses it

PAINTS = frozenset({"marked", "unmarked"})


def _text(value: Any) -> str:
    if value is None or (isinstance(value, float) and value != value):
        return ""
    return str(value).strip()


def way_unmarked(record: Mapping[Any, Any]) -> bool:
    """Whether a mapped crossing way is tagged as having no marked crosswalk."""
    return _text(record.get("crossing_marking")).lower() == "unmarked" or _text(
        record.get("crossing")
    ).lower() in {"unmarked", "no"}


def crossed_class(record: Mapping[Any, Any]) -> str:
    """The road class a crossing way crosses, lower case; "" for any other way."""
    crossed = _text(record.get("crossed_road"))
    if crossed:
        return crossed.lower()
    if _text(record.get("movement_type")) == "across":
        return _text(record.get("crossing_road")).lower()
    return ""


def paint_of(found: Iterable[str]) -> str:
    """ "marked" if any is, else "unmarked" if any is, else ""."""
    seen = set(found)
    return "marked" if "marked" in seen else "unmarked" if "unmarked" in seen else ""


class NearbyCrosswalks:
    """The paint where a road is crossed at a junction, from the crossings mapped beside it.

    Built from a network's edges (``physical_edge_id``, ``u``, ``v``,
    ``highway``, geometry in metres) and nodes (``node_id``, optional
    ``crossing_marking``).  The index is built on first use.
    """

    def __init__(self, edges: gpd.GeoDataFrame, nodes: gpd.GeoDataFrame) -> None:
        self.lines: dict[str, Any] = {}
        self.highway: dict[str, str] = {}
        self.ends: dict[str, tuple[str, str]] = {}
        self.crossing: dict[str, tuple[str, str]] = {}  # way -> (road class, paint)
        for record, line in zip(
            edges.drop(columns="geometry").to_dict("records"), edges.geometry, strict=True
        ):
            pid = str(record["physical_edge_id"])
            self.lines[pid] = line
            self.highway[pid] = _text(record.get("highway")).lower()
            self.ends[pid] = (str(record.get("u")), str(record.get("v")))
            road = crossed_class(record)
            if road:
                self.crossing[pid] = (road, "unmarked" if way_unmarked(record) else "marked")
        ids = nodes.node_id.astype(str)
        self.points: dict[str, Point] = {
            k: Point(g.coords[0]) for k, g in zip(ids, nodes.geometry, strict=True)
        }
        marking = nodes["crossing_marking"] if "crossing_marking" in nodes else None
        self.marking: dict[str, str] = (
            {k: _text(m) for k, m in zip(ids, marking, strict=True) if _text(m) in PAINTS}
            if marking is not None
            else {}
        )
        self._tree: tuple[STRtree, list[Any], list[str], list[str], list[str]] | None = None

    def paint(self, node: str, pieces: Iterable[str]) -> str:
        """ "marked", "unmarked" or "" where the road of ``pieces`` is crossed at ``node``.

        ``pieces`` are the road's edges; those beyond reach of the node are skipped.
        """
        own = self.marking.get(node, "")
        here = self.points.get(node)
        if here is None:
            return paint_of({own})
        road = [
            (self.lines[p], self.highway[p])
            for p in pieces
            if p in self.lines and self.lines[p].distance(here) <= CROSSWALK_NEAR_M
        ]
        tree, shapes, paints, classes, ids = self._index()
        found: set[str] = set()
        node_paint = {node: own}  # each node's own paint, the junction's too
        settled: set[str] = set()  # the ends of crossing ways that count for this road
        for i in (int(i) for i in tree.query(here.buffer(CROSSWALK_NEAR_M))):
            shape, road_class, ident = shapes[i], classes[i], ids[i]
            if not road_class:  # a node
                if any(_meets_near(shape, line, here) for line, _ in road):
                    node_paint[ident] = paints[i]
            elif any(_meets_near(shape, line, here) for line, h in road if h == road_class):
                found.add(paints[i])
                settled |= set(self.ends[ident])
        found |= {p for n, p in node_paint.items() if n not in settled}
        return paint_of(found)

    def _index(self) -> tuple[STRtree, list[Any], list[str], list[str], list[str]]:
        if self._tree is None:
            shapes: list[Any] = []
            paints: list[str] = []
            classes: list[str] = []  # a crossing way's road class; "" for a node
            ids: list[str] = []
            for pid, (road, paint) in self.crossing.items():
                shapes.append(self.lines[pid])
                paints.append(paint)
                classes.append(road)
                ids.append(pid)
            for node, paint in self.marking.items():
                if node in self.points:
                    shapes.append(self.points[node])
                    paints.append(paint)
                    classes.append("")
                    ids.append(node)
            self._tree = (STRtree(shapes), shapes, paints, classes, ids)
        return self._tree


def _meets_near(shape: Any, line: Any, here: Point) -> bool:
    """Whether a mapped crossing meets this piece of road within reach of the junction.

    The contact itself must lie within CROSSWALK_NEAR_M of ``here``, not just some
    part of the crossing.
    """
    if shape.distance(line) > ON_ROAD_M:
        return False
    contact = shape.intersection(line.buffer(ON_ROAD_M))
    return not contact.is_empty and contact.distance(here) <= CROSSWALK_NEAR_M
