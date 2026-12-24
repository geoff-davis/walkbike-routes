"""The compiled near-best search keeps the routes the plain one does, ties included."""

from __future__ import annotations

import heapq
import random
from collections.abc import Callable, Mapping
from typing import cast

import networkx as nx
import pytest

from walkbike_routes.exceptions import AccessibilityError
from walkbike_routes.models import TravelDirection
from walkbike_routes.routing import near_best
from walkbike_routes.routing.paths import MultiPathTree, PathAlternative, multi_source_k_paths

ACCESS = {"west": "1-1", "east": "6-5", "also-east": "6-5", "off the map": "9-99"}


def _one_at_a_time(
    graph: nx.Graph[str],
    access_points: Mapping[str, str],
    *,
    weight: str,
    direction: TravelDirection,
    maximum_paths: int,
    maximum_cost_gap: float,
    maximum_cost_ratio: float,
    place: Callable[[str], str] | None = None,
) -> MultiPathTree:
    """The search as written before it was compiled, kept to compare with."""
    valid = sorted(
        (str(access_id), str(node_id))
        for access_id, node_id in access_points.items()
        if str(node_id) in graph
    )
    if not valid:
        return MultiPathTree(direction, {})
    search: nx.Graph[str]
    if direction is TravelDirection.TO_DESTINATION and graph.is_directed():
        search = cast("nx.DiGraph[str]", graph).reverse(copy=False)
    else:
        search = graph
    where = place or str
    accepted: dict[str, list[tuple[float, str, tuple[str, ...]]]] = {}
    queue: list[tuple[float, str, tuple[str, ...], str, frozenset[str]]] = []
    for access_id, node_id in valid:
        heapq.heappush(queue, (0.0, access_id, (node_id,), node_id, frozenset({where(node_id)})))
    while queue:
        cost, access_id, search_path, node, visited = heapq.heappop(queue)
        alternatives = accepted.setdefault(node, [])
        if len(alternatives) >= maximum_paths:
            continue
        # Only the gap prunes here.  The ratio bound belongs to the whole trip:
        # a detour near the destination is a small share of a long trip's cost
        # though a large share of what remains from this node.
        if alternatives and cost > alternatives[0][0] + maximum_cost_gap:
            continue
        if any(existing[2] == search_path for existing in alternatives):
            continue
        alternatives.append((cost, access_id, search_path))
        for neighbor_raw in sorted(search.neighbors(node), key=str):
            neighbor = str(neighbor_raw)
            at = where(neighbor)
            if at in visited:
                continue
            edge_cost = float(search[node][neighbor][weight])
            heapq.heappush(
                queue,
                (cost + edge_cost, access_id, (*search_path, neighbor), neighbor, visited | {at}),
            )
    result: dict[str, tuple[PathAlternative, ...]] = {}
    for node, alternatives in accepted.items():
        converted: list[PathAlternative] = []
        limit = alternatives[0][0] * maximum_cost_ratio
        for cost, access_id, search_path in alternatives:
            if cost > limit:
                continue
            path = (
                tuple(reversed(search_path))
                if direction is TravelDirection.TO_DESTINATION
                else search_path
            )
            converted.append(PathAlternative(cost, access_id, path))
        result[node] = tuple(converted)
    return MultiPathTree(direction, result)


def _grid(seed: int, directed: bool) -> nx.Graph[str]:
    """A grid with few distinct costs, so that many routes tie, and some free links."""
    rng = random.Random(seed)
    graph: nx.Graph[str] = nx.DiGraph() if directed else nx.Graph()
    for i in range(8):
        for j in range(8):
            for a, b in ((i + 1, j), (i, j + 1)):
                if a < 8 and b < 8 and rng.random() < 0.9:
                    for u, v in ((f"{i}-{j}", f"{a}-{b}"), (f"{a}-{b}", f"{i}-{j}")):
                        graph.add_edge(u, v, cost=rng.choice((0.0, 0.1, 0.2, 0.2, 0.3)))
    return graph


def _column(node: str) -> str:
    """Two nodes to a place, as a junction drawn as several nodes is."""
    i, j = node.split("-")
    return f"{int(i) // 2}-{j}"


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("directed", [True, False])
@pytest.mark.parametrize(
    "direction", [TravelDirection.TO_DESTINATION, TravelDirection.FROM_DESTINATION]
)
@pytest.mark.parametrize("place", [None, _column])
def test_the_compiled_search_keeps_the_same_routes(
    seed: int,
    directed: bool,
    direction: TravelDirection,
    place: Callable[[str], str] | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    graph = _grid(seed, directed)
    for paths, gap, ratio in ((1, 0.3, 2.0), (5, 0.25, 1.4), (12, 1.0, 3.0)):
        found, plain = (
            search(
                graph, ACCESS, weight="cost", direction=direction, maximum_paths=paths,
                maximum_cost_gap=gap, maximum_cost_ratio=ratio, place=place,
            )
            for search in (multi_source_k_paths, _one_at_a_time)
        )  # fmt: skip
        assert found.alternatives_by_node == plain.alternatives_by_node
        assert max(map(len, plain.alternatives_by_node.values())) > (1 if paths > 1 else 0)


def test_only_the_nodes_asked_for_are_returned() -> None:
    graph = _grid(1, True)

    def tree(nodes: set[str] | None) -> MultiPathTree:
        return multi_source_k_paths(
            graph, ACCESS, weight="cost", direction=TravelDirection.TO_DESTINATION,
            maximum_paths=4, maximum_cost_gap=1.0, maximum_cost_ratio=2.0, nodes=nodes,
        )  # fmt: skip

    everything = tree(None).alternatives_by_node
    assert tree({"0-0", "7-7", "nowhere"}).alternatives_by_node == {
        n: everything[n] for n in ("0-0", "7-7")
    }


def test_the_search_makes_room_for_more_labels_than_it_starts_with() -> None:
    grid: nx.Graph[str] = nx.Graph()
    for (a, b), (c, d) in nx.grid_2d_graph(50, 50).edges:
        grid.add_edge(f"{50 * a + b:04d}", f"{50 * c + d:04d}")
    nx.set_edge_attributes(grid, 1.0, "cost")
    found = multi_source_k_paths(
        grid, {"gate": "0000"}, weight="cost", direction=TravelDirection.TO_DESTINATION,
        maximum_paths=40, maximum_cost_gap=2.0, maximum_cost_ratio=2.0,
    )  # fmt: skip
    assert sum(map(len, found.alternatives_by_node.values())) > near_best.FIRST_LABELS
    assert [a.cost for a in found.alternatives_by_node["2499"]] == [98.0] * 40


@pytest.mark.parametrize(("cost", "message"), [(None, "no 'cost' cost"), (-1.0, "invalid"),
                                               (float("inf"), "invalid")])  # fmt: skip
def test_a_link_with_no_usable_cost_is_named(cost: float | None, message: str) -> None:
    graph: nx.DiGraph[str] = nx.DiGraph()
    graph.add_edge("a", "b", cost=1.0)
    graph.add_edge("b", "c", cost=cost)
    with pytest.raises(AccessibilityError, match=f"'b'->'c' has {message}"):
        multi_source_k_paths(
            graph, {"gate": "a"}, weight="cost", direction=TravelDirection.FROM_DESTINATION,
            maximum_paths=2, maximum_cost_gap=1.0, maximum_cost_ratio=2.0,
        )  # fmt: skip
