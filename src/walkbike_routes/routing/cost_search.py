"""Least costs to a set of nodes, without the routes: SciPy's compiled Dijkstra.

For the many searches that need only what the best route costs, as when each of
a screen's candidates is tried.  The costs are the ones NetworkX finds: both add
the links' costs outwards from the sources and keep the least.  Which of two
equally cheap routes is taken can differ between them, so a search whose routes
are used goes through :func:`walkbike_routes.routing.links.cheapest`.
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from walkbike_routes.routing.links import Links


def least_costs(links: Links, sources: Iterable[str], costs: np.ndarray) -> np.ndarray:
    """The least cost from any of ``sources`` to each node (infinite where none reaches).

    ``costs`` is by link; an infinite one hides it.
    """
    if np.isnan(costs).any() or (costs < 0).any():
        raise ValueError("link costs must be nonnegative numbers")
    size = len(links.names)
    matrix = csr_matrix((costs, links.heads, links.starts), shape=(size, size))
    return np.asarray(dijkstra(matrix, indices=links.at(sources), min_only=True), dtype=float)
