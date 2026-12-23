"""Place names in the priority lists: one name for one place in every list, and no two alike."""

from __future__ import annotations

import tracemalloc

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, Point

from tests.test_exposure_review import _net
from walkbike_routes.analysis import exposure, places
from walkbike_routes.report.text import place_name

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


def test_a_junction_name_does_not_join_nodes_that_are_apart() -> None:
    # a-b and b-c are each one junction; a and c share only Big Road, so they stay
    # apart, as before the whole junction gave them one name (review PN-1).
    big, one, two = {"name": "Big Road"}, {"name": "Lane One"}, {"name": "Lane Two"}
    pts = {"a": (0, 0), "b": (25, 0), "c": (50, 0)}
    rows = [("l1", "a", "b", one), ("l2", "b", "c", two)]
    for n, (x, _) in list(pts.items()):
        pts[n + "n"], pts[n + "s"] = (x, 100), (x, -100)
        rows += [(n + "1", n, n + "n", big), (n + "2", n + "s", n, big)]
    found = places.Places(_net(pts, rows)[0])
    groups = places.junction_groups(found, {"J:a": 10.0, "J:c": 7.0})
    assert [keys for _, keys in groups] == [["J:a"], ["J:c"]]


def test_a_divided_junction_takes_the_street_near_its_middle_whichever_node_is_used() -> None:
    # Big Road's carriageways meet an unnamed link 40 m apart; West Lane is nearer
    # the western node, East Lane nearer the middle (review PN-2).
    big = {"name": "Big Road"}
    edges, _ = _net(
        {"p": (0, 0), "q": (40, 0), "pn": (0, 100), "ps": (0, -100), "qn": (40, 100),
         "qs": (40, -100), "w1": (-30, -50), "w2": (-30, 50), "e1": (65, -50), "e2": (65, 50)},
        [("gap", "p", "q", {"name": ""}), ("p1", "p", "pn", big), ("p2", "ps", "p", big),
         ("q1", "q", "qn", big), ("q2", "qs", "q", big),
         ("w", "w1", "w2", {"name": "West Lane"}), ("e", "e1", "e2", {"name": "East Lane"})],
    )  # fmt: skip
    found = places.Places(edges)
    assert found.junction("p") == found.junction("q") == "Big Road near East Lane"


def test_a_side_never_repeats_a_name_already_in_the_list() -> None:
    rows = [
        {"label": label, "geometry": Point(x, 0)}
        for label, x in (("Long Road", 0), ("Long Road", 100), ("Long Road (east)", 500))
    ]
    places.tell_apart(rows)  # review PN-3
    assert [r["label"] for r in rows] == [
        "Long Road (west)",
        "Long Road (east, 2)",
        "Long Road (east)",
    ]


def test_a_long_run_is_named_without_a_copy_of_it_for_each_link() -> None:
    n = 2000  # one straight road of n risky links, flow on the first only (review PN-4)
    pts = {f"n{i}": (i * 10, 0) for i in range(n + 1)}
    edges = _net(pts, [(f"r{i}", f"n{i}", f"n{i + 1}", LONG) for i in range(n)])[0]
    risk = exposure.street_risk(edges, "bike")
    tracemalloc.start()
    found = exposure.exposed_streets(edges, pd.Series({"r0": 10.0}), risk, counted=30)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert len(found) == 1 and peak < 15 * 2**20  # a copy per link took 35 MiB


def test_a_junction_group_keeps_its_name_whichever_node_is_busiest() -> None:
    # a and b, 50 m apart on Big Road, join by their own names ("Big Road near
    # Side Lane"); c, 45 m beyond a, is a's junction and brings Third Road.  The
    # group's name must not follow whichever of a and b is busiest (review PN-5).
    big = {"name": "Big Road"}
    edges, _ = _net(
        {"c": (-45, 0), "a": (0, 0), "b": (50, 0), "e": (150, 0), "t": (-45, 100),
         "s1": (-100, 15), "s2": (200, 15), "w": (-145, 0), "as": (0, -30), "bs": (50, -30)},
        [("w1", "w", "c", big), ("gap", "c", "a", {"name": ""}), ("ab", "a", "b", big),
         ("be", "b", "e", big), ("third", "c", "t", {"name": "Third Road"}),
         ("side", "s1", "s2", {"name": "Side Lane"}),
         ("a_path", "a", "as", {"name": ""}), ("b_path", "b", "bs", {"name": ""})],
    )  # fmt: skip
    found = places.Places(edges)
    one = places.junction_groups(found, {"J:a": 10.0, "J:b": 7.0})
    other = places.junction_groups(found, {"J:a": 7.0, "J:b": 10.0})
    assert (
        [sorted(keys) for _, keys in one] == [sorted(keys) for _, keys in other] == [["J:a", "J:b"]]
    )
    assert one[0][0] == other[0][0]
    # The same crossing keeps its name when another destination's flow adds a
    # member node: one list with only b, the joint list with a too (review PN-7).
    alone = places.junction_groups(found, {"J:b": 10.0})
    joint = places.junction_groups(found, {"J:b": 10.0, "J:a": 7.0})
    assert alone[0][1][0] == joint[0][1][0] == "J:b"
    assert alone[0][0] == joint[0][0] == one[0][0]


def test_a_junction_is_named_by_its_own_streets_not_those_along_the_road() -> None:
    # Big Road runs 2 km through plain vertices 40 m apart, Frontage Road 15 m
    # beside it.  At each end a crossing node joins, by a short connector, the
    # other carriageway's node where West Lane or East Lane meets.  The plain
    # vertices must not carry one end's streets to the other (review PN-8).
    big = {"name": "Big Road"}
    pts = {f"v{i}": (40 * i, 0) for i in range(51)}
    pts |= {"f1": (-100, 15), "f2": (2100, 15), "vs": (-30, 0), "ve": (2030, 0),
            "cw": (0, -20), "cwa": (-60, -20), "wl": (0, -80),
            "ce": (2000, -20), "cea": (2060, -20), "el": (2000, -80)}  # fmt: skip
    links = [(f"r{i}", f"v{i}", f"v{i + 1}", big) for i in range(50)]
    links += [("front", "f1", "f2", {"name": "Frontage Road"}),
              ("ws", "v0", "vs", {"name": ""}), ("es", "v50", "ve", {"name": ""}),
              ("wgap", "v0", "cw", {"name": ""}), ("egap", "v50", "ce", {"name": ""}),
              ("wc", "cwa", "cw", big), ("ec", "ce", "cea", big),
              ("west", "cw", "wl", {"name": "West Lane"}),
              ("east", "ce", "el", {"name": "East Lane"})]  # fmt: skip
    # Nor may a same-named parallel link on every other stretch (review PN-10),
    # or a driveway at every vertex, which makes each one a node a route may
    # cross at.
    parallel = [(f"p{i}", f"v{i}", f"v{i + 1}", big) for i in range(0, 50, 2)]
    drives = {f"d{i}": (40 * i, -10) for i in range(1, 50)}
    driveways = [(f"dw{i}", f"v{i}", f"d{i}", {"name": ""}) for i in range(1, 50)]
    for more_pts, more_links in [({}, []), ({}, parallel), (drives, driveways)]:
        found = places.Places(_net(pts | more_pts, links + more_links)[0])
        assert found.junction("v0") == "Big Road and West Lane"
        assert found.junction("v50") == "Big Road and East Lane"


def test_a_junction_group_on_loop_roads_keeps_its_name_in_every_list() -> None:
    # As above, but a and b each sit on a loop of Loop (a road leaving and
    # coming back, two legs) with an unnamed spur: nodes a route can cross at,
    # though each has only one other neighbour (review PN-9).
    loop = {"name": "Loop", "highway": "secondary"}
    edges, _ = _net(
        {"c": (-45, 0), "a": (0, 0), "b": (50, 0), "t": (-45, 100), "w": (-145, 0),
         "s1": (-100, 15), "s2": (200, 15), "as": (0, -30), "bs": (50, -30)},
        [("la", "a", "a", loop), ("lb", "b", "b", loop), ("wc", "w", "c", loop),
         ("gap", "c", "a", {"name": ""}), ("third", "c", "t", {"name": "Third Road"}),
         ("side", "s1", "s2", {"name": "Side Lane"}),
         ("a_spur", "as", "a", {"name": ""}), ("b_spur", "bs", "b", {"name": ""})],
    )  # fmt: skip
    found = places.Places(edges)
    alone = places.junction_groups(found, {"J:b": 10.0})
    joint = places.junction_groups(found, {"J:b": 10.0, "J:a": 7.0})
    assert [keys for _, keys in joint] == [["J:b", "J:a"]]
    assert alone[0][0] == joint[0][0]


def test_both_carriageways_of_one_junction_give_it_one_name() -> None:
    # a and b, Big Road's two carriageways 40 m apart, are one junction.  Only
    # a is within 60 m of d, which has the same streets of its own and is one
    # junction with q, where Third Road meets Big Road.  The name must not
    # depend on which carriageway the junction is listed by (review PN-11).
    big = {"name": "Big Road"}
    edges, _ = _net(
        {"a": (0, 0), "b": (40, 0), "d": (-45, 0), "q": (-85, 0),
         "as": (0, -100), "bs": (40, -100), "ds": (-45, -100), "qs": (-85, -100),
         "t": (-85, -200), "s1": (-150, 15), "s2": (150, 15)},
        [("a1", "a", "as", big), ("b1", "b", "bs", big), ("d1", "d", "ds", big),
         ("q1", "q", "qs", big), ("third", "q", "t", {"name": "Third Road"}),
         ("ab", "a", "b", {"name": ""}), ("dq", "d", "q", {"name": ""}),
         ("side", "s1", "s2", {"name": "Side Lane"})],
    )  # fmt: skip
    found = places.Places(edges)
    assert found.junction("a") == found.junction("b")
    one = places.junction_groups(found, {"J:a": 10.0, "J:b": 7.0})
    other = places.junction_groups(found, {"J:a": 7.0, "J:b": 10.0})
    assert one[0][0] == other[0][0]


def test_a_street_and_a_crossing_of_one_mode_never_read_alike() -> None:
    # Both lists of a mode are shown together, so a name one shares with the
    # other gets a side across the two; names in one list only stay (bsc#219).
    streets = gpd.GeoDataFrame(
        {"label": ["Big Road", "Oak Lane"]},
        geometry=[LineString([(0, 0), (100, 0)]), LineString([(0, 50), (0, 150)])],
    )
    crossings = gpd.GeoDataFrame(
        {"label": ["Big Road", "Big Road (west)"]}, geometry=[Point(900, 0), Point(-500, 0)]
    )
    places.tell_apart_lists(streets, crossings)
    assert streets.label.tolist() == ["Big Road (west, 2)", "Oak Lane"]
    assert crossings.label.tolist() == ["Big Road (east)", "Big Road (west)"]


def test_a_stretch_with_no_street_near_its_ends_names_one_further_off() -> None:
    # Long Road's risky stretch ends 150 m from West Lane at one end and far
    # from anything at the other: it is near West Lane, not a bare name.
    edges = _net(
        {"a": (0, 0), "b": (500, 0), "w1": (-150, -50), "w2": (-150, 50)},
        [("ab", "a", "b", LONG), ("west", "w1", "w2", {"name": "West Lane"})],
    )[0]
    risk = exposure.street_risk(edges, "bike")
    found = exposure.exposed_streets(edges, pd.Series({"ab": 10.0}), risk, counted=30)
    assert found.label.tolist() == ["Long Road near West Lane"]


def test_places_on_one_run_share_its_end_names_without_working_them_out_again() -> None:
    n = 400  # flow on every other link of one road: 200 places, one run (review PN-6)
    pts = {f"n{i}": (i * 10, 0) for i in range(n + 1)}
    edges = _net(pts, [(f"r{i}", f"n{i}", f"n{i + 1}", LONG) for i in range(n)])[0]
    risk = exposure.street_risk(edges, "bike")
    flow = pd.Series({f"r{i}": 5.0 for i in range(0, n, 2)})  # watch places are not joined
    calls = []
    near = places.Places.street_near

    def counted(
        self: places.Places, node: str, besides: set[str], within_m: float = places.NEAR_M
    ) -> str:
        calls.append(node)
        return near(self, node, besides, within_m)

    places.Places.street_near = counted  # type: ignore[method-assign]
    try:
        found = exposure.exposed_streets(edges, flow, risk, counted=30)
    finally:
        places.Places.street_near = near  # type: ignore[method-assign]
    assert (
        len(found) == n // 2 and len(calls) == 4
    )  # the run's two ends, near then further off, once


def test_a_road_with_no_name_is_shown_in_plain_words() -> None:
    said = "unnamed ramp or connecting road: Elm Street to Oak Avenue"
    assert place_name("unnamed secondary link: Elm Street to Oak Avenue") == said
    assert place_name("unnamed service at Elm Street") == "unnamed service road at Elm Street"
    for same in ("Elm Street", "unnamed service road", "unnamed footway", "Service Road"):
        assert place_name(same) == same
