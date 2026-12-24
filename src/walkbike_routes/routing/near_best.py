"""The near-best search's inner loop, compiled by Numba on first use.

A label is one way to a node: its cost, the entrance it started from, and the
label it came by, so a path is a chain of labels rather than a list copied at
every step.  Nodes and entrances are numbered in the order of their names, so
comparing numbers settles ties as comparing names does.
:func:`~walkbike_routes.routing.paths.multi_source_k_paths` states the rules.
"""

from __future__ import annotations

import numba
import numpy as np

FIRST_LABELS = 1 << 16  # room made at the start; it doubles as needed


@numba.njit(cache=True)
def _path(label, node, back, steps, into):  # pragma: no cover
    """Write a label's nodes into ``into``, entrance first; return how many."""
    count = steps[label]
    for i in range(count - 1, -1, -1):
        into[i] = node[label]
        label = back[label]
    return count


@numba.njit(cache=True)
def _before(a, b, cost, entrance, node, back, steps, path_a, path_b):  # pragma: no cover
    """Whether label ``a`` is taken before ``b``: by cost, then entrance, then path."""
    if cost[a] != cost[b]:
        return cost[a] < cost[b]
    if entrance[a] != entrance[b]:
        return entrance[a] < entrance[b]
    length_a = _path(a, node, back, steps, path_a)
    length_b = _path(b, node, back, steps, path_b)
    for i in range(min(length_a, length_b)):
        if path_a[i] != path_b[i]:
            return path_a[i] < path_b[i]
    return length_a < length_b


@numba.njit(cache=True)
def _push(heap, size, label, cost, entrance, node, back, steps, path_a, path_b):  # pragma: no cover
    """Add ``label`` to the binary heap of ``size`` labels."""
    i = size
    heap[i] = label
    while i > 0:
        up = (i - 1) // 2
        if not _before(heap[i], heap[up], cost, entrance, node, back, steps, path_a, path_b):
            break
        heap[i], heap[up] = heap[up], heap[i]
        i = up


@numba.njit(cache=True)
def _pop(heap, size, cost, entrance, node, back, steps, path_a, path_b):  # pragma: no cover
    """Take the first label off the heap of ``size`` labels, leaving one fewer."""
    first = heap[0]
    size -= 1
    heap[0] = heap[size]
    i = 0
    while 2 * i + 1 < size:
        down = 2 * i + 1
        if down + 1 < size and _before(
            heap[down + 1], heap[down], cost, entrance, node, back, steps, path_a, path_b
        ):
            down += 1
        if not _before(heap[down], heap[i], cost, entrance, node, back, steps, path_a, path_b):
            break
        heap[i], heap[down] = heap[down], heap[i]
        i = down
    return first


@numba.njit(cache=True)
def _double(values):  # pragma: no cover
    return np.concatenate((values, np.empty_like(values)))


@numba.njit(cache=True)
def search(
    starts, heads, link_cost, place, source_entrance, source_node, maximum_paths, gap
):  # pragma: no cover
    """Up to ``maximum_paths`` labels a node, each within ``gap`` of its best.

    ``starts`` and ``heads`` list each node's following nodes; ``place`` numbers
    the place each node stands at, which no path passes twice.  Returns the
    labels' cost, entrance, node and the label each came by (-1 at an entrance),
    the labels kept, in the order taken (so each node's come cheapest first); and
    the number of a link met with an invalid cost, or -1.
    """
    nodes = len(starts) - 1
    room = max(FIRST_LABELS, 2 * len(source_node))
    cost = np.empty(room, np.float64)
    entrance = np.empty(room, np.int32)
    node = np.empty(room, np.int32)
    back = np.empty(room, np.int64)
    steps = np.empty(room, np.int32)
    heap = np.empty(room, np.int64)
    kept = np.empty(room, np.int64)
    count = np.zeros(nodes, np.int64)
    best = np.full(nodes, np.inf)
    seen = np.zeros(nodes, np.int64)  # by place: the last label whose path passed it
    path_a = np.empty(nodes + 1, np.int32)
    path_b = np.empty(nodes + 1, np.int32)
    labels = queued = 0
    for i in range(len(source_node)):
        cost[labels] = 0.0
        entrance[labels] = source_entrance[i]
        node[labels] = source_node[i]
        back[labels] = -1
        steps[labels] = 1
        _push(heap, queued, labels, cost, entrance, node, back, steps, path_a, path_b)
        labels += 1
        queued += 1
    bad = -1
    taken = 0
    while queued and bad < 0:
        label = _pop(heap, queued, cost, entrance, node, back, steps, path_a, path_b)
        queued -= 1
        at = node[label]
        if count[at] >= maximum_paths or (count[at] and cost[label] > best[at] + gap):
            continue
        if count[at] == 0:
            best[at] = cost[label]
        kept[taken] = label
        count[at] += 1
        taken += 1
        passed = label
        while passed >= 0:
            seen[place[node[passed]]] = taken
            passed = back[passed]
        for link in range(starts[at], starts[at + 1]):
            following = heads[link]
            if seen[place[following]] == taken:
                continue
            if not (link_cost[link] >= 0 and link_cost[link] < np.inf):
                bad = link
                break
            total = cost[label] + link_cost[link]
            # Labels leave the heap cheapest first, so a node that is full, or whose
            # best is already more than the gap below this, would refuse it later.
            if count[following] >= maximum_paths or (
                count[following] and total > best[following] + gap
            ):
                continue
            if labels == len(cost):
                cost, entrance, node = _double(cost), _double(entrance), _double(node)
                back, steps, heap = _double(back), _double(steps), _double(heap)
                kept = _double(kept)
            cost[labels] = total
            entrance[labels] = entrance[label]
            node[labels] = following
            back[labels] = label
            steps[labels] = steps[label] + 1
            _push(heap, queued, labels, cost, entrance, node, back, steps, path_a, path_b)
            labels += 1
            queued += 1
    return cost[:labels], entrance[:labels], node[:labels], back[:labels], kept[:taken], bad
