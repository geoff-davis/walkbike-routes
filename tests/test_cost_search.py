"""The compiled costs-only search finds the costs NetworkX's does, to the last digit."""

from __future__ import annotations

import math
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd
import pytest

from walkbike_routes.analysis import generalized_cost_reduction_screen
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


@pytest.mark.parametrize("kind", ["directed", "undirected", "undirected view"])
@pytest.mark.parametrize("seed", range(8))
def test_costs_equal_networkx(seed: int, kind: str) -> None:
    graph = _network(seed, directed=kind != "undirected")
    if kind == "undirected view":  # whose links can cost a different amount each way
        graph = graph.to_undirected(as_view=True)
    sources = ["n0", "n7", "n7", "n31"]
    expected = nx.multi_source_dijkstra_path_length(
        graph, set(sources), weight=lambda _u, _v, a: None if a["hidden"] else a["cost"]
    )
    search = CostSearch(graph)
    costs = np.array([math.inf if a["hidden"] else a["cost"] for _, _, a in search.links])
    assert search.reached(sources, costs) == expected
    everywhere = search.costs(sources, costs)
    unreached = set(graph) - set(expected)
    assert "n60" in unreached
    assert all(everywhere[search.position[n]] == math.inf for n in unreached)


@pytest.mark.parametrize("bad", [-1.0, math.nan])
def test_a_cost_that_is_not_one_is_refused_on_a_link_the_search_tries(bad: float) -> None:
    search = CostSearch(nx.DiGraph([("a", "b"), ("b", "c")]))
    costs = np.array([1.0, bad])
    with pytest.raises(ValueError, match="nonnegative"):
        search.costs(["a"], costs)
    assert search.reached(["c"], costs) == {"c": 0.0}


@pytest.mark.parametrize(
    ("cost", "treated_cost", "error", "message"),
    [
        (pd.NA, 1.0, TypeError, "NAType"),
        (-1.0, 1.0, ValueError, "route_cost_m must be nonnegative"),
        (60.0, 90.0, ValueError, "cannot increase"),
        (60.0, -1.0, ValueError, "improved intervention cost"),
    ],
)
def test_a_screen_refuses_a_cost_only_on_a_link_its_search_tries(
    cost: Any, treated_cost: float, error: type[Exception], message: str
) -> None:
    def screen(near: str) -> pd.DataFrame:
        road: nx.DiGraph[str] = nx.DiGraph()
        road.add_edge("home", "school", physical_edge_id="block", route_cost_m=60.0)
        road.add_edge("far", near, physical_edge_id="lane", route_cost_m=cost)
        return generalized_cost_reduction_screen(
            road,
            ["school"],
            pd.DataFrame({"node_id": ["home"], "weight": [10.0]}),
            {"candidate": ["lane"]},
            lambda attrs: treated_cost,
            cost_units_per_minute=60,
        )

    assert screen("island").weighted_generalized_minutes_saved.tolist() == [0.0]
    with pytest.raises(error, match=message):
        screen("home")


@pytest.mark.parametrize(
    ("to_school", "from_school", "treated", "saved"),
    [(60.0, 120.0, [], 0.0), (120.0, 60.0, ["block"], 5.0)],
)
def test_a_screen_keeps_the_two_costs_of_an_undirected_views_link(
    to_school: float, from_school: float, treated: list[str], saved: float
) -> None:
    road: nx.DiGraph[str] = nx.DiGraph()
    road.add_edge("home", "school", physical_edge_id="block", route_cost_m=to_school)
    road.add_edge("school", "home", physical_edge_id="block", route_cost_m=from_school)
    result = generalized_cost_reduction_screen(
        road.to_undirected(as_view=True),
        ["school"],
        pd.DataFrame({"node_id": ["home"], "weight": [10.0]}),
        {"candidate": treated},
        lambda attrs: float(attrs["route_cost_m"]) / 2,
        cost_units_per_minute=60,
    )
    assert result.weighted_generalized_minutes_saved.tolist() == [saved]
