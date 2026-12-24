"""Least costs to a set of nodes, without the routes: SciPy's compiled Dijkstra.

For the many searches that need only what the best route costs, as when each of
a screen's candidates is tried.  The costs are the ones NetworkX finds: both add
the links' costs outwards from the sources and keep the least.  Which of two
equally cheap routes is taken can differ between them, so a search whose routes
are used stays with NetworkX.
"""

from __future__ import annotations

import math

import networkx as nx
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra


class CostSearch:
    """A graph's links in the order ``graph.edges`` gives them, to search with any costs.

    Costs are arrays in that order; an infinite one hides its link.
    """

    def __init__(self, graph: nx.Graph[str]) -> None:
        self.position = {str(node): i for i, node in enumerate(graph)}
        links = [(self.position[str(u)], self.position[str(v)]) for u, v in graph.edges]
        ends = np.array(links, dtype=np.int32).reshape(-1, 2)
        number = np.arange(len(ends))
        tail, head = ends[:, 0], ends[:, 1]
        if not graph.is_directed():  # each link both ways, but a loop only once
            back = tail != head
            tail, head = np.concatenate([tail, head[back]]), np.concatenate([head, tail[back]])
            number = np.concatenate([number, number[back]])
        order = np.lexsort((head, tail))
        self._link = number[order]
        self._heads = head[order]
        self._starts = np.searchsorted(tail[order], np.arange(len(self.position) + 1))

    def costs(self, sources: list[str], link_costs: np.ndarray) -> np.ndarray:
        """The least cost from any of ``sources`` to each node (infinite where none reaches)."""
        if np.isnan(link_costs).any() or (link_costs < 0).any():
            raise ValueError("link costs must be nonnegative numbers")
        size = len(self.position)
        matrix = csr_matrix((link_costs[self._link], self._heads, self._starts), shape=(size, size))
        found = dijkstra(matrix, indices=[self.position[s] for s in sources], min_only=True)
        return np.asarray(found, dtype=float)

    def reached(self, sources: list[str], link_costs: np.ndarray) -> dict[str, float]:
        """:meth:`costs` by node, for the nodes some source reaches."""
        costs = self.costs(sources, link_costs).tolist()
        return {node: costs[i] for node, i in self.position.items() if math.isfinite(costs[i])}
