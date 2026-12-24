"""The loops over links behind :mod:`walkbike_routes.routing.links`, compiled by Numba on first use."""

from __future__ import annotations

import heapq

import numba
import numpy as np


@numba.njit(cache=True)
def cheapest(starts, heads, costs, sources):  # pragma: no cover
    # NetworkX's steps: of equal costs the first queued leaves the queue first, and a
    # node's route changes only for a cheaper one.
    nodes = len(starts) - 1
    cost = np.full(nodes, np.inf)
    done = np.zeros(nodes, np.bool_)
    link = np.full(nodes, -1, np.int64)
    order = np.empty(nodes, np.int32)
    reached = queued = 0
    queue = [(0.0, 0, np.int32(0)) for _ in range(0)]
    for source in sources:
        cost[source] = 0.0
        heapq.heappush(queue, (0.0, queued, source))
        queued += 1
    while queue:
        so_far, _, node = heapq.heappop(queue)
        if done[node]:
            continue
        done[node] = True
        order[reached] = node
        reached += 1
        for number in range(starts[node], starts[node + 1]):
            following = heads[number]
            total = so_far + costs[number]
            if not done[following] and total < cost[following]:
                cost[following] = total
                link[following] = number
                heapq.heappush(queue, (total, queued, following))
                queued += 1
    return cost, link, order[:reached]


@numba.njit(cache=True)
def total(tails, link, order, values):  # pragma: no cover
    total = np.full(len(link), np.nan)
    for node in order:
        total[node] = 0.0 if link[node] < 0 else total[tails[link[node]]] + values[link[node]]
    return total


@numba.njit(cache=True)
def links_along(starts, heads, nodes, ends):  # pragma: no cover
    paths = len(ends) - 1
    room = 0
    for path in range(paths):  # an empty path has no links, not one fewer than none
        room += max(ends[path + 1] - ends[path] - 1, 0)
    links = np.full(room, -1, np.int64)
    bounds = np.zeros(paths + 1, np.int64)
    count = 0
    for path in range(paths):
        for i in range(ends[path], ends[path + 1] - 1):
            for number in range(starts[nodes[i]], starts[nodes[i] + 1]):
                if heads[number] == nodes[i + 1]:
                    links[count] = number
                    break
            count += 1
        bounds[path + 1] = count
    return links, bounds


@numba.njit(cache=True)
def add_along(route_links, bounds, values):  # pragma: no cover
    totals = np.zeros((len(bounds) - 1, values.shape[1]))
    for route in range(len(bounds) - 1):
        for i in range(bounds[route], bounds[route + 1]):
            for column in range(values.shape[1]):
                totals[route, column] += values[route_links[i], column]
    return totals
