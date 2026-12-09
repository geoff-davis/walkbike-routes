"""Place names in the priority lists: one name for one place in every list, and no two alike."""

from __future__ import annotations

import pandas as pd
from shapely.geometry import Point

from tests.test_exposure_review import _net
from walkbike_routes.analysis import exposure, places

# Long Road (stressful to cycle) runs west to east, a-b-c-d.  First Street and
# Second Street (calm) meet it at b and c.  Its two ends meet no street, but
# West Lane and East Lane pass 40 m beyond them.
POINTS = {
    "a": (0, 0), "b": (100, 0), "c": (200, 0), "d": (300, 0),
    "bn": (100, 100), "cn": (200, 100),
    "w1": (-40, -50), "w2": (-40, 50), "e1": (340, -50), "e2": (340, 50),
}  # fmt: skip
LONG = {"name": "Long Road", "highway": "secondary", "lts_best": 3}


def _streets():
    return _net(
        POINTS,
        [("ab", "a", "b", LONG), ("bc", "b", "c", LONG), ("cd", "c", "d", LONG),
         ("first", "b", "bn", {"name": "First Street"}),
         ("second", "c", "cn", {"name": "Second Street"}),
         ("west", "w1", "w2", {"name": "West Lane"}),
         ("east", "e1", "e2", {"name": "East Lane"})],
    )[0]  # fmt: skip


def _labels(flow: dict[str, float]) -> list[str]:
    edges = _streets()
    risk = exposure.street_risk(edges, "bike")
    return exposure.exposed_streets(edges, pd.Series(flow), risk, counted=30).label.tolist()


def test_lists_that_use_more_or_less_of_a_street_name_it_alike() -> None:
    # One destination's routes use a-b; all destinations together use a-c.
    # Each used to be named by its own ends: "near First Street" against "near Second Street".
    assert _labels({"ab": 10.0}) == ["Long Road: West Lane to East Lane"]
    assert _labels({"ab": 10.0, "bc": 6.0}) == ["Long Road: West Lane to East Lane"]


def test_an_end_meeting_no_street_is_named_by_the_street_nearest_it() -> None:
    edges = _streets()
    edges = edges[edges.physical_edge_id != "east"]  # nothing near d now
    risk = exposure.street_risk(edges, "bike")
    found = exposure.exposed_streets(edges, pd.Series({"cd": 10.0}), risk, counted=30)
    assert found.label.tolist() == ["Long Road near West Lane"]  # not a bare "Long Road"


def test_two_places_of_one_name_in_a_list_say_which_side_each_is() -> None:
    # Routes use both ends of Long Road but not its middle: two places, one run.
    assert sorted(_labels({"ab": 10.0, "cd": 8.0})) == [
        "Long Road: West Lane to East Lane (east)",
        "Long Road: West Lane to East Lane (west)",
    ]


def test_tell_apart_goes_along_the_way_places_spread_and_counts_past_two() -> None:
    rows = [{"label": "Here", "geometry": Point(0, y)} for y in (200, 0, 100)]
    rows.append({"label": "Elsewhere", "geometry": Point(5, 5)})
    places.tell_apart(rows)
    assert [r["label"] for r in rows] == [
        "Here (3rd from the south)", "Here (1st from the south)", "Here (2nd from the south)",
        "Elsewhere",
    ]  # fmt: skip


def test_a_junction_has_one_name_whichever_of_its_nodes_is_busiest() -> None:
    # Big Road and Cross Street meet at n1 and, 30 m on, at n2, where Side Lane
    # joins too: one junction, so one name, whichever node a list's routes use most.
    big, cross = {"name": "Big Road", "highway": "secondary"}, {"name": "Cross Street"}
    edges, _ = _net(
        {"w": (-100, 0), "n1": (0, 0), "n2": (30, 0), "e": (130, 0), "s": (0, -100),
         "x": (30, 100), "y": (130, 100)},
        [("b1", "w", "n1", big), ("b2", "n1", "n2", cross), ("b3", "n2", "e", big),
         ("c1", "s", "n1", big), ("c2", "n2", "x", cross), ("l", "n2", "y", {"name": "Side Lane"})],
    )  # fmt: skip
    found = places.Places(edges)
    name = "Big Road, Cross Street and Side Lane"
    assert found.junction("n1") == found.junction("n2") == name
    assert places.junction_groups(found, {"J:n1": 9.0})[0][0] == name
