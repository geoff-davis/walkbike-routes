"""Reading links once, and sharing their attributes, changes no route's measures."""

from __future__ import annotations

import copy
import math
import random

import networkx as nx
import pandas as pd
import pytest
from shapely.geometry import LineString, Point

from walkbike_routes.analysis.screens import treated_flows
from walkbike_routes.exceptions import AccessibilityError
from walkbike_routes.routing.costs import CostComponents
from walkbike_routes.routing.links import Links
from walkbike_routes.routing.routes import COMPONENT_FIELDS, measure_path, measure_paths
from walkbike_routes.routing.turns import heading_from, headings_from, sink, state, turn_graph


def _street(seed: int = 3) -> nx.DiGraph[str]:
    rng = random.Random(seed)
    graph: nx.DiGraph[str] = nx.DiGraph()
    for i in range(30):
        for u, v in ((i, i + 1), (i + 1, i), (i, i + 2)):
            graph.add_edge(
                f"n{u}", f"n{v}", routable_link_id=f"{u}>{v}",
                physical_edge_id=None if i == 4 else f"p{min(u, v)}",
                physical_length_m=rng.uniform(1, 200), travel_time_s=rng.uniform(1, 90),
                generalized_cost_s=rng.uniform(1, 200),
                **{field: rng.uniform(0, 9) for field in COMPONENT_FIELDS},
            )  # fmt: skip
    return graph


def _turn(u: str, v: str, w: str) -> CostComponents:
    return CostComponents(turn_cost_s=2.5) if int(v[1:]) % 3 == 0 else CostComponents()


def test_paths_measured_together_measure_as_they_do_alone() -> None:
    graph = turn_graph(_street(), _turn)
    paths = [
        nx.dijkstra_path(graph, "n0", sink(f"n{i}"), weight="generalized_cost_s")
        for i in range(0, 31, 3)
    ]
    assert measure_paths(graph, paths) == [measure_path(graph, path) for path in paths]
    assert measure_paths(graph, []) == []


@pytest.mark.parametrize("change", [{"travel_time_s": None}, {"generalized_cost_s": -1.0},
                                    {"physical_length_m": float("nan")}])  # fmt: skip
def test_a_path_over_a_link_with_no_usable_measure_is_refused(change: dict[str, object]) -> None:
    graph = _street()
    graph["n1"]["n2"].update(change)
    with pytest.raises(AccessibilityError):
        measure_paths(graph, [["n5", "n6"], ["n0", "n1", "n2"]])


def test_a_movement_graph_shares_attributes_and_leaves_the_streets_alone() -> None:
    street = _street()
    before = copy.deepcopy({(u, v): dict(a) for u, v, a in street.edges(data=True)})
    graph = turn_graph(street, _turn)
    # Two ways onto n4>n5 with nothing charged at n4, and two onto n6>n7 with a turn.
    assert (
        graph[state("n3", "n4")][state("n4", "n5")] is graph[state("n2", "n4")][state("n4", "n5")]
    )
    turned = graph[state("n4", "n6")][state("n6", "n7")]
    assert turned is graph[state("n5", "n6")][state("n6", "n7")]
    assert turned["generalized_cost_s"] == street["n6"]["n7"]["generalized_cost_s"] + 2.5
    assert {(u, v): dict(a) for u, v, a in street.edges(data=True)} == before


def test_headings_worked_out_together_are_those_worked_out_alone() -> None:
    rng = random.Random(5)
    lines = [
        LineString([(rng.uniform(0, 60), rng.uniform(0, 60)) for _ in range(rng.randint(2, 5))])
        for _ in range(200)
    ]
    points = [Point(line.coords[rng.choice((0, -1))]) for line in lines]
    assert headings_from(lines, points) == [
        heading_from(line, point) for line, point in zip(lines, points, strict=True)
    ]
    assert headings_from([], []) == []


def test_a_heading_from_a_missing_point_is_unknown() -> None:
    line = LineString([(0, 0), (100, 0)])
    placed, missing = headings_from([line, line], [Point(0, 0), None])
    assert placed == heading_from(line, Point(0, 0)) == 0.0
    assert math.isnan(missing) and math.isnan(heading_from(line, None))


def test_an_empty_path_among_others_is_measured_as_alone() -> None:
    graph: nx.DiGraph[str] = nx.DiGraph()
    for u, v in (("a", "b"), ("b", "z")):
        graph.add_edge(u, v, edge_id=u + v, travel_time_s=1.0, physical_length_m=5.0)
    links, bounds = Links(graph).along([[], ["a", "b", "z"], [], ["b", "z"], ["z"]])
    assert len(links) == 3  # room for each link: the loop checks no bounds
    assert bounds.tolist() == [0, 0, 2, 2, 3, 3]
    paths = [["a", "b", "z"], [], ["b", "z"]]
    assert measure_paths(graph, paths) == [measure_path(graph, path) for path in paths]


def test_flows_refuse_a_cost_that_is_no_number_only_on_a_link_the_search_tries() -> None:
    graph: nx.DiGraph[str] = nx.DiGraph()
    graph.add_edge("a", "z", physical_edge_id="az", treated_cost_s=1.0, generalized_cost_s=1.0)
    graph.add_edge("x", "y", physical_edge_id="xy", treated_cost_s=pd.NA, generalized_cost_s=1.0)
    origins = pd.DataFrame({"node_id": ["a"], "weight": [5.0]})
    assert treated_flows(graph, ["z"], origins) == {"az": 5.0}
    reached = nx.DiGraph(graph)
    reached.add_edge("y", "z", physical_edge_id="yz", treated_cost_s=1.0, generalized_cost_s=1.0)
    with pytest.raises(TypeError, match="NAType"):
        treated_flows(reached, ["z"], origins)


def _priced(*edges: tuple[str, str, dict[str, float | None]]) -> nx.DiGraph[str]:
    """A graph of links that cost 1 today, with the treated cost given, if any."""
    graph: nx.DiGraph[str] = nx.DiGraph()
    for u, v, treated in edges:
        graph.add_edge(u, v, physical_edge_id=u + v, generalized_cost_s=1.0, **treated)
    return graph


@pytest.mark.parametrize(
    ("unpriced", "expected"),
    [({}, {"ab": 5.0, "bz": 5.0}), ({"treated_cost_s": None}, {"az": 5.0})],
)
def test_flows_read_an_absent_treated_cost_as_networkx_does(
    unpriced: dict[str, float | None], expected: dict[str, float]
) -> None:
    origins = pd.DataFrame({"node_id": ["a"], "weight": [5.0]})
    apart = _priced(("a", "z", {"treated_cost_s": 1.0}), ("x", "y", unpriced))
    assert treated_flows(apart, ["z"], origins) == {"az": 5.0}
    direct, first = {"treated_cost_s": 3.0}, {"treated_cost_s": 1.0}
    reached = _priced(("a", "z", {**direct}), ("a", "b", {**first}), ("b", "z", unpriced))
    assert treated_flows(reached, ["z"], origins) == expected
