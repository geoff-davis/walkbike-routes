"""A graph's links as arrays, for the compiled searches and for adding up along routes.

NetworkX graphs stay the way networks are built and read.  Searching one, or
adding up along a few hundred thousand routes, reads each link's attributes from
Python dictionaries over and over; here they are read once.  Links and nodes are
numbered in the graph's own order, which is what settles ties between equally
cheap routes, so the routes found are the ones NetworkX finds.

Many links of a movement graph share one attribute dictionary (see
:func:`~walkbike_routes.routing.turns.turn_graph`), so each distinct one is read
once, however many links have it.
"""

from __future__ import annotations

import math
import weakref
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import networkx as nx
import numpy as np

from walkbike_routes.routing import link_loops


class Links:
    """The links of a graph that no longer changes, by the node each leaves.

    ``backward`` turns every link round, to search from destinations to homes.
    """

    def __init__(self, graph: nx.Graph[str], *, backward: bool = False) -> None:
        if backward and isinstance(graph, nx.DiGraph):
            graph = graph.reverse(copy=False)
        self.names = [str(node) for node in graph]
        self.position = {name: i for i, name in enumerate(self.names)}
        starts, heads, kinds = [0], [], []
        number_of: dict[int, int] = {}  # by identity: the graph keeps each alive
        self.attributes: list[Mapping[str, Any]] = []
        for _, neighbors in graph.adjacency():
            for neighbor, attrs in neighbors.items():
                heads.append(self.position[str(neighbor)])
                kind = number_of.get(id(attrs))
                if kind is None:
                    kind = number_of[id(attrs)] = len(self.attributes)
                    self.attributes.append(attrs)
                kinds.append(kind)
            starts.append(len(heads))
        self.starts = np.array(starts, dtype=np.int64)
        self.heads = np.array(heads, dtype=np.int32)
        self.kind = np.array(kinds, dtype=np.int64)  # link -> its place in ``attributes``
        self.tails = np.repeat(np.arange(len(self.names), dtype=np.int32), np.diff(self.starts))

    def values(self, read: Callable[[Mapping[str, Any]], float]) -> np.ndarray:
        """``read`` of each link's attributes."""
        found = np.array([read(attrs) for attrs in self.attributes], dtype=np.float64)
        return found[self.kind]

    def at(self, nodes: Iterable[str]) -> np.ndarray:
        """The numbers of ``nodes``, all of them in the graph."""
        return np.array([self.position[node] for node in nodes], dtype=np.int32)

    def along(self, paths: Sequence[Sequence[str]]) -> tuple[np.ndarray, np.ndarray]:
        """The links of each path end to end, and where each path's begin and end."""
        nodes = self.at(node for path in paths for node in path)
        ends = np.cumsum([0, *map(len, paths)], dtype=np.int64)
        links, bounds = link_loops.links_along(self.starts, self.heads, nodes, ends)
        if len(links) and links.min() < 0:
            raise KeyError("a path uses a link the graph does not have")
        return links, bounds


_LINKS: weakref.WeakKeyDictionary[nx.Graph[str], dict[bool, Links]] = weakref.WeakKeyDictionary()


def links_of(graph: nx.Graph[str], *, backward: bool = False) -> Links:
    """The graph's :class:`Links`, made once: ask only once the graph is finished."""
    known = _LINKS.setdefault(graph, {})
    if backward not in known:
        known[backward] = Links(graph, backward=backward)
    return known[backward]


@dataclass(frozen=True)
class Tree:
    """The cheapest route to each node from any source."""

    cost: np.ndarray  # infinite where no source reaches
    link: np.ndarray  # the link each node is reached by; -1 at a source or where unreached
    order: np.ndarray  # the nodes reached, nearest first


type Refuse = Callable[[int], object]  # may raise a better error for a link's bad cost


def usable(costs: np.ndarray) -> np.ndarray:
    """``costs`` with the links whose cost is NaN or negative hidden, to search with.

    Then call :func:`refuse_tried`.
    """
    return np.where(costs >= 0, costs, math.inf)


def refuse_tried(links: Links, costs: np.ndarray, found: np.ndarray, refuse: Refuse | None) -> None:
    """Raise if a search that ``found`` these costs by node tried a link of no good cost.

    One it never tries doesn't matter, as in a search that asks for each cost as it goes.
    """
    tried = np.flatnonzero(~(costs >= 0) & np.isfinite(found[links.tails]))
    if len(tried):
        if refuse is not None:
            refuse(int(tried[np.argmin(found[links.tails[tried]])]))
        raise ValueError("link costs must be nonnegative numbers")


def cheapest(
    links: Links, sources: Iterable[str], costs: np.ndarray, refuse: Refuse | None = None
) -> Tree:
    """The routes ``networkx.multi_source_dijkstra`` finds, ties included.

    ``costs`` is by link; an infinite one hides it (see :func:`refuse_tried`).
    """
    first = links.at(dict.fromkeys(sources))
    tree = Tree(*link_loops.cheapest(links.starts, links.heads, usable(costs), first))
    refuse_tried(links, costs, tree.cost, refuse)
    return tree


def total_from_source(links: Links, tree: Tree, values: np.ndarray) -> np.ndarray:
    """``values`` by link added up along each node's route, source first (NaN where unreached)."""
    return np.asarray(link_loops.total(links.tails, tree.link, tree.order, values), dtype=float)


def route_links(links: Links, tree: Tree, node: str) -> list[int]:
    """The links of ``node``'s route, from the source outwards."""
    found = []
    link = int(tree.link[links.position[node]])
    while link >= 0:
        found.append(link)
        link = int(tree.link[links.tails[link]])
    found.reverse()
    return found


def add_along(route_links: np.ndarray, bounds: np.ndarray, values: np.ndarray) -> np.ndarray:
    """Each column of ``values`` (a row a link) added up along each route, in order."""
    return np.asarray(link_loops.add_along(route_links, bounds, values), dtype=float)


def number_or_nan(value: Any) -> float:
    """A cost as a number; NaN for one that ``float`` refuses."""
    try:
        return float(value)
    except TypeError, ValueError, OverflowError:
        return math.nan


def finite_or_nan(value: Any) -> float:
    """A cost or length as a number; NaN for one that is missing, below zero or not finite."""
    number = number_or_nan(value)
    return number if 0 <= number < math.inf else math.nan
