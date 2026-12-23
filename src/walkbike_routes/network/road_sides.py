"""Which side of a road someone walking along it is on, where they join or leave it.

A road is one line on the map, so a walker who turns onto it from the south and
leaves it to the north has crossed it, though no single movement passes over it.
The routing (``network.broach_walk``) and the crossing lists
(``analysis.exposure_crossings``) both follow the side with :func:`side_of`.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

LEFT, RIGHT, EITHER = "L", "R", ""
STRAIGHT_DEG = 30.0  # at a road's end, a link this close to straight on is on neither side


def _apart(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


def side_of(link: float, behind: float, ahead: float) -> str:
    """The side of a road that ``link`` is on, for travel from ``behind`` to ``ahead``.

    All are directions out of one node, in degrees anticlockwise from east.
    """
    if any(math.isnan(x) for x in (link, behind, ahead)) or _apart(behind, ahead) < 1.0:
        return EITHER
    return LEFT if (link - ahead) % 360.0 < (behind - ahead) % 360.0 else RIGHT


def side_left(link: float, behind: float, others: Iterable[float]) -> str:
    """The side ``link`` leaves on, for a walker who came along the leg ``behind``.

    ``others`` are the road's other legs at the node.  With none the road ends
    there, and a link leading nearly straight on is on neither side.
    """
    ahead = _opposite(behind, others)
    if math.isnan(ahead):
        ahead = behind + 180.0
        if _apart(link, ahead) < STRAIGHT_DEG:
            return EITHER
    return side_of(link, behind, ahead)


def side_joined(link: float, ahead: float, others: Iterable[float]) -> str:
    """The near side for a walker who comes by ``link`` and goes on along the leg ``ahead``."""
    behind = _opposite(ahead, others)
    if math.isnan(behind):
        behind = ahead + 180.0
        if _apart(link, behind) < STRAIGHT_DEG:
            return EITHER
    return side_of(link, behind, ahead)


def _opposite(leg: float, others: Iterable[float]) -> float:
    """The one of ``others`` most nearly opposite ``leg``; NaN when there is none."""
    known = [x for x in others if not math.isnan(x)]
    return max(known, key=lambda x: _apart(x, leg)) if known else math.nan
