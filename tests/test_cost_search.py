"""The compiled costs-only search finds the costs NetworkX's does, to the last digit."""

from __future__ import annotations

import math

import networkx as nx
import numpy as np
import pytest

from walkbike_routes.routing.cost_search import CostSearch


def _network(seed: int, directed: bool) -> nx.Graph[str]:
    rng = np.random.default_rng(seed)
    graph: nx.Graph[str] = nx.DiGraph() if directed else nx.Graph()
    graph.add_nodes_from(f"n{i}" for i in range(61))  # nothing joins n60
    for u, v in rng.integers(0, 60, (170, 2)):
        # A few free links, as a movement graph's virtual ones are, and a few hidden.
        cost = float(rng.choice([0.0, rng.uniform(0.1, 50.0)], p=[0.1, 0.9]))
        graph.add_edge(f"n{u}", f"n{v}", cost=cost, hidden=bool(rng.random() < 0.1))
    return graph


@pytest.mark.parametrize("directed", [True, False])
@pytest.mark.parametrize("seed", range(8))
def test_costs_equal_networkx(seed: int, directed: bool) -> None:
    graph = _network(seed, directed)
    sources = ["n0", "n7", "n7", "n31"]
    expected = nx.multi_source_dijkstra_path_length(
        graph, set(sources), weight=lambda _u, _v, a: None if a["hidden"] else a["cost"]
    )
    costs = np.array([math.inf if a["hidden"] else a["cost"] for _, _, a in graph.edges(data=True)])
    search = CostSearch(graph)
    assert search.reached(sources, costs) == expected
    everywhere = search.costs(sources, costs)
    unreached = set(graph) - set(expected)
    assert "n60" in unreached
    assert all(everywhere[search.position[n]] == math.inf for n in unreached)


@pytest.mark.parametrize("bad", [-1.0, math.nan])
def test_a_cost_that_is_not_one_is_refused(bad: float) -> None:
    graph: nx.DiGraph[str] = nx.DiGraph([("a", "b"), ("b", "c")])
    with pytest.raises(ValueError, match="nonnegative"):
        CostSearch(graph).costs(["a"], np.array([1.0, bad]))
