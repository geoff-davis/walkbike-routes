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

from walkbike_routes.routing.links import Links, Refuse, refuse_tried, usable


def least_costs(
    links: Links, sources: Iterable[str], costs: np.ndarray, refuse: Refuse | None = None
) -> np.ndarray:
    """The least cost from any of ``sources`` to each node (infinite where none reaches).

    ``costs`` is by link; an infinite one hides it (see :func:`~links.refuse_tried`).
    """
    size = len(links.names)
    matrix = csr_matrix((usable(costs), links.heads, links.starts), shape=(size, size))
    found = np.asarray(dijkstra(matrix, indices=links.at(sources), min_only=True), dtype=float)
    refuse_tried(links, costs, found, refuse)
    return found
