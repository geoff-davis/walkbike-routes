"""Least costs to a set of nodes, without the routes: SciPy's compiled Dijkstra.

For the many searches that need only what the best route costs, as when each of
a screen's candidates is tried.  The costs are the ones NetworkX finds: both add
the links' costs outwards from the sources and keep the least.  Which of two
equally cheap routes is taken can differ between them, so a search whose routes
are used stays with NetworkX.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from typing import Any

import networkx as nx
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra


class CostSearch:
    """A graph's links, to search with any costs.

    ``links`` holds them as (from, to, attributes): a directed graph's in the
    order ``graph.edges`` gives them, an undirected one's once from each end,
    since a view of a directed graph can hold a different cost each way.  Costs
    are arrays in the order of ``links``; an infinite one hides its link.  One
    that is NaN or negative is refused if the search tries its link, as a search
    that asks for each cost as it goes would, and otherwise doesn't matter.
    """

    def __init__(self, graph: nx.Graph[str]) -> None:
        self.position = {str(node): i for i, node in enumerate(graph)}
        self.links: list[tuple[str, str, Mapping[str, Any]]] = [
            (str(u), str(v), attrs) for u, near in graph.adjacency() for v, attrs in near.items()
        ]
        ends = np.array(
            [(self.position[u], self.position[v]) for u, v, _ in self.links], dtype=np.int32
        ).reshape(-1, 2)
        tail, head = ends[:, 0], ends[:, 1]
        self._tail = tail
        self._link = np.lexsort((head, tail))
        self._heads = head[self._link]
        self._starts = np.searchsorted(tail[self._link], np.arange(len(self.position) + 1))

    def costs(
        self,
        sources: list[str],
        link_costs: np.ndarray,
        refuse: Callable[[int], object] = lambda link: None,
    ) -> np.ndarray:
        """The least cost from any of ``sources`` to each node (infinite where none reaches).

        ``refuse(link)`` may raise a better error for a link tried whose cost is no good.
        """
        bad = ~(link_costs >= 0)
        usable = np.where(bad, math.inf, link_costs)[self._link]
        size = len(self.position)
        matrix = csr_matrix((usable, self._heads, self._starts), shape=(size, size))
        found = np.asarray(
            dijkstra(matrix, indices=[self.position[s] for s in sources], min_only=True),
            dtype=float,
        )
        tried = np.flatnonzero(bad & np.isfinite(found[self._tail]))
        if len(tried):
            refuse(int(tried[np.argmin(found[self._tail[tried]])]))
            raise ValueError("link costs must be nonnegative numbers")
        return found

    def reached(self, sources: list[str], link_costs: np.ndarray) -> dict[str, float]:
        """:meth:`costs` by node, for the nodes some source reaches."""
        costs = self.costs(sources, link_costs).tolist()
        return {node: costs[i] for node, i in self.position.items() if math.isfinite(costs[i])}
