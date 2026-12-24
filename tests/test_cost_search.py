"""The compiled searches find the costs and routes NetworkX's do, to the last digit."""

from __future__ import annotations

import itertools
import math
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd
import pytest

from walkbike_routes.analysis import generalized_cost_reduction_screen
from walkbike_routes.routing.cost_search import least_costs
from walkbike_routes.routing.links import (
    Links,
    cheapest,
    finite_or_nan,
    links_of,
    route_links,
    total_from_source,
)

SOURCES = ["n0", "n7", "n7", "n31"]


def _network(seed: int, directed: bool) -> nx.Graph[str]:
    rng = np.random.default_rng(seed)
    graph: nx.Graph[str] = nx.DiGraph() if directed else nx.Graph()
    graph.add_nodes_from(f"n{i}" for i in range(61))  # nothing joins n60
    for u, v in rng.integers(0, 60, (170, 2)):
        # Few distinct costs, so that routes tie; some free, as a movement graph's
        # virtual links are; and a few hidden.
        cost = float(rng.choice([0.0, 0.1, 0.2, 0.3, rng.uniform(0.1, 1.0)]))
        graph.add_edge(f"n{u}", f"n{v}", cost=cost, hidden=bool(rng.random() < 0.1))
    return graph


@pytest.mark.parametrize("backward", [False, True])
@pytest.mark.parametrize("kind", ["directed", "undirected", "undirected view"])
@pytest.mark.parametrize("seed", range(8))
def test_costs_and_routes_equal_networkx(seed: int, kind: str, backward: bool) -> None:
    directed = kind == "directed"
    graph = _network(seed, directed=kind != "undirected")
    if kind == "undirected view":  # whose links can cost a different amount each way
        graph = graph.to_undirected(as_view=True)
    searched = graph.reverse(copy=False) if backward and directed else graph  # type: ignore[attr-defined]
    distance, paths = nx.multi_source_dijkstra(
        searched, list(dict.fromkeys(SOURCES)),
        weight=lambda _u, _v, a: None if a["hidden"] else a["cost"],
    )  # fmt: skip
    assert isinstance(paths, dict)
    links = links_of(graph, backward=backward)
    costs = links.values(lambda a: math.inf if a["hidden"] else a["cost"])
    tree = cheapest(links, SOURCES, costs)
    for found in (tree.cost, least_costs(links, SOURCES, costs)):
        assert {n: c for n, c in zip(links.names, found, strict=True) if c < math.inf} == distance
        assert found[links.position["n60"]] == math.inf
    totals = total_from_source(links, tree, links.values(lambda a: a["cost"]))
    for node, path in paths.items():
        numbers = route_links(links, tree, node)
        assert [links.names[links.tails[n]] for n in numbers] == path[:-1]
        added = 0.0
        for u, v in itertools.pairwise(path):
            added += searched[u][v]["cost"]
        assert totals[links.position[node]] == added
    assert math.isnan(totals[links.position["n60"]])


def test_links_with_one_attribute_dictionary_are_read_once() -> None:
    graph: nx.DiGraph[str] = nx.DiGraph([("a", "b"), ("b", "c"), ("a", "c")])
    shared = {"cost": 2.0}
    graph._succ["a"]["b"] = graph._pred["b"]["a"] = shared  # type: ignore[attr-defined]
    graph._succ["b"]["c"] = graph._pred["c"]["b"] = shared  # type: ignore[attr-defined]
    graph["a"]["c"]["cost"] = 5.0
    links = Links(graph)
    assert len(links.attributes) == 2
    assert links.values(lambda a: a["cost"]).tolist() == [2.0, 5.0, 2.0]


def test_a_path_the_graph_lacks_is_refused() -> None:
    graph: nx.DiGraph[str] = nx.DiGraph([("a", "b")])
    with pytest.raises(KeyError):
        Links(graph).along([["b", "a"]])


@pytest.mark.parametrize("search", [cheapest, least_costs])
@pytest.mark.parametrize("bad", [-1.0, math.nan])
def test_a_cost_that_is_not_one_is_refused(bad: float, search: object) -> None:
    graph: nx.DiGraph[str] = nx.DiGraph([("a", "b"), ("b", "c")])
    with pytest.raises(ValueError, match="nonnegative"):
        search(Links(graph), ["a"], np.array([1.0, bad]))  # type: ignore[operator]
    assert math.isnan(finite_or_nan(bad)) and math.isnan(finite_or_nan(None))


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
