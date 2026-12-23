"""Where routes meet traffic danger: traffic danger points, crossings and tiers, on made-up streets."""

from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import LineString, Point

from walkbike_routes.analysis import exposure, exposure_crossings, exposure_lists, exposure_rules

# A four-way junction: Main Street (busy, east-west) meets Oak Street (quiet,
# north-south) at node c.  A mapped crosswalk crosses Main Street east of it.
NODES = {"c": (0, 0), "w": (-100, 0), "e": (100, 0), "n": (0, 100), "s": (0, -100),
         "f1": (50, -12), "f2": (50, 12)}  # fmt: skip


def _edge(pid: str, u: str, v: str, **attrs: object) -> dict[str, object]:
    line = LineString([NODES[u], NODES[v]])
    row: dict[str, object] = {
        "physical_edge_id": pid, "u": u, "v": v, "name": "", "highway": "residential",
        "lanes": 2.0, "speed_mph": 25.0, "traffic_aadt": float("nan"), "car_allowed": True,
        "lts_best": 1, "pedestrian_status": "supported", "movement_type": "along",
        "crossed_road": "", "crossing_marking": "", "crossing": "", "length_m": line.length,
        "geometry": line,
    }  # fmt: skip
    row.update(attrs)
    return row


def _edges(**changes: dict[str, object]) -> gpd.GeoDataFrame:
    main = {"name": "Main Street", "highway": "secondary", "lts_best": 3}
    oak = {"name": "Oak Street"}
    rows = [
        _edge("mw", "w", "c", **main), _edge("me", "c", "e", **main),
        _edge("on", "c", "n", **oak), _edge("os", "s", "c", **oak),
        _edge("x1", "f1", "f2", name="", highway="footway", car_allowed=False,
              crossed_road="secondary", crossing_marking="unmarked"),
    ]  # fmt: skip
    for row in rows:
        row.update(changes.get(str(row["physical_edge_id"]), {}))
    return gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:26910")


def _nodes(control: str = "none") -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {
            "node_id": list(NODES),
            "control": [control if n == "c" else "none" for n in NODES],
            "crossing_marking": [""] * len(NODES),
        },
        geometry=[Point(xy) for xy in NODES.values()],
        crs="EPSG:26910",
    )


def _shares(*routes: tuple[str, float]) -> pd.DataFrame:
    return pd.DataFrame(
        {"physical_edge_ids": [r for r, _ in routes], "assigned_weight": [w for _, w in routes]}
    )


def test_cycling_points_follow_traffic_stress() -> None:
    risk = exposure.street_risk(_edges(), "bike")
    assert (
        risk.risk_points["mw"] == 3 and "high traffic stress for cycling" in risk.risk_factors["mw"]
    )
    assert risk.risk_points["on"] == 0
    assert risk.risk_points["x1"] == 0  # a crossing is scored as a crossing, not a street


def test_walking_points_come_from_missing_sidewalks_and_traffic() -> None:
    edges = _edges(
        mw={"pedestrian_status": "unknown"},
        on={"pedestrian_status": "problematic"},
        me={"pedestrian_status": "unknown", "speed_mph": 40.0},
    )
    risk = exposure.street_risk(edges, "walk")
    assert risk.risk_points["mw"] == 4  # band 2 (a secondary road), no known sidewalk
    assert risk.risk_points["on"] == 1  # band 0
    assert risk.risk_points["me"] == 5 and "35 mph or faster" in risk.risk_factors["me"]
    assert risk.risk_points["os"] == 0  # a sidewalk


def test_drop_off_traffic_adds_a_point_only_on_the_busiest_car_streets() -> None:
    edges = _edges()
    cars = pd.Series({"mw": 100.0, "me": 1.0, "on": 1.0, "os": 1.0})
    risk = exposure.street_risk(edges, "bike", cars)
    assert risk.risk_points["mw"] == 4 and "car trips to the destination" in risk.risk_factors["mw"]
    assert risk.risk_points["me"] == 3
    assert risk.risk_points["on"] == 0  # no risk of its own, so no drop-off point either


@pytest.mark.parametrize(
    ("route", "crosses"),
    [
        ("os;on", True),  # straight across Main Street
        ("mw;me", False),  # along it
        ("os;me", False),  # right turn onto it
        ("os;mw", True),  # left turn onto it
        ("mw;on", True),  # left turn off it
        ("mw;os", False),  # right turn off it
    ],
)
def test_crossings_at_a_junction(route: str, crosses: bool) -> None:
    events = exposure.crossing_events(_shares((route, 1.0)), _edges(), _nodes())
    assert events.place.tolist() == (["J:c"] if crosses else [])


def test_a_mapped_crosswalk_is_a_crossing_of_its_road() -> None:
    events = exposure.crossing_events(_shares(("x1", 2.0)), _edges(), _nodes())
    assert events.kind.tolist() == ["way"] and events.weight.tolist() == [2.0]
    crossings = exposure.exposed_crossings(events, _edges(), _nodes(), "walk", counted=10)
    row = crossings.iloc[0]
    assert row.risk_points == 3  # band 2, and unmarked
    assert "no marked crosswalk" in row.risk_factors and row.people == 2.0


def test_a_signal_cuts_a_crossings_points_to_a_quarter() -> None:
    shares = _shares(("os;on", 6.0))
    plain = exposure.exposed_crossings(
        exposure.crossing_events(shares, _edges(), _nodes()), _edges(), _nodes(), "bike", 6
    )
    signal = exposure.exposed_crossings(
        exposure.crossing_events(shares, _edges(), _nodes("signal")),
        _edges(), _nodes("signal"), "bike", 6,
    )  # fmt: skip
    assert plain.risk_points.iloc[0] == 2  # band 2
    assert signal.risk_points.iloc[0] == 0.5 and "signal" in signal.risk_factors.iloc[0]
    walked = exposure.exposed_crossings(
        exposure.crossing_events(_shares(("x1", 1.0)), _edges(), _nodes()),
        _edges(x1={"crossing": "traffic_signals"}), _nodes(), "walk", 1,
    )  # fmt: skip
    assert walked.risk_points.iloc[0] == 0.75


def test_people_crossing_sum_the_routes_counting_each_once() -> None:
    shares = _shares(("os;on", 2.0), ("mw;on", 3.0), ("mw;me", 7.0), ("os;on;on", 1.0))
    events = exposure.crossing_events(shares, _edges(), _nodes())
    crossings = exposure.exposed_crossings(events, _edges(), _nodes(), "bike", 13)
    assert crossings.people.tolist() == [6.0]


def test_streets_join_same_named_neighbours_and_skip_places_without_risk() -> None:
    edges = _edges()
    flow = pd.Series({"mw": 10.0, "me": 4.0, "on": 20.0})
    risk = exposure.street_risk(edges, "bike")
    streets = exposure.exposed_streets(edges, flow, risk, counted=30)
    # Its two ends meet no street and none is within 80 m; Oak Street is further off.
    assert streets.label.tolist() == ["Main Street near Oak Street"]
    row = streets.iloc[0]
    assert row.people == 10.0 and row.person_km == pytest.approx(1.4)
    assert row.exposure == pytest.approx(30.0) and row.tier == "priority"  # people × points


def test_tiers() -> None:
    assert exposure_rules.tier_of(3, 10, 1000) == "priority"
    assert exposure_rules.tier_of(3, 9.9, 1000) == "watch"
    assert exposure_rules.tier_of(3, 1, 10) == "watch"  # the same 10 however few are counted
    share = exposure_rules.FixFirst(min_share=0.05)
    assert exposure_rules.tier_of(3, 1, 10, share) == "priority"  # 5% of 10 counted is 0.5


def test_a_busy_crossing_is_priority_with_two_points() -> None:
    assert exposure_rules.tier_of(2, 50, 1000) == "priority"
    assert exposure_rules.tier_of(2, 49.9, 1000) == "watch"
    assert exposure_rules.tier_of(1.9, 500, 1000) == "watch"
    assert exposure_rules.tier_reason(2, 374, 1000) == (
        "Priority: 2 traffic danger points, under the usual 3, but about 374 people use it."
    )


def test_a_busy_street_still_needs_three_points() -> None:
    risk = exposure.street_risk(_edges(), "bike").assign(risk_points=2.0)
    streets = exposure.exposed_streets(_edges(), pd.Series({"mw": 400.0}), risk, counted=400)
    assert streets.tier.tolist() == ["watch"]


def test_people_a_signal_would_help_count_towards_a_crossings_minimum() -> None:
    assert exposure_rules.tier_of(3, 4, 1000, helped=10) == "priority"
    assert exposure_rules.tier_of(3, 4, 1000, helped=9.9) == "watch"
    assert exposure_rules.tier_of(2.5, 4, 1000, helped=60) == "watch"  # too few points
    assert exposure_rules.tier_reason(3, 4, 1000, helped=25) == (
        "Priority: 3 traffic danger points. Fewer than 10 people use it now (about 4), "
        "but a signal here would help about 25."
    )


def test_no_routes_give_empty_lists_with_their_columns() -> None:
    streets, crossings = exposure.exposure(
        _edges(), _nodes(), pd.Series(dtype=float), _shares(), "walk"
    )
    assert streets.empty and list(streets.columns) == exposure.STREET_COLUMNS
    assert crossings.empty and list(crossings.columns) == exposure.CROSSING_COLUMNS


def test_a_crosswalk_through_the_road_node_is_counted_once() -> None:
    edges = _edges()
    pieces = [
        _edge("xs", "s", "c", highway="footway", car_allowed=False, crossed_road="secondary",
              crossing_group="X"),
        _edge("xn", "c", "n", highway="footway", car_allowed=False, crossed_road="secondary",
              crossing_group="X"),
    ]  # fmt: skip
    edges = gpd.GeoDataFrame(
        pd.concat([edges, gpd.GeoDataFrame(pieces, crs=edges.crs)], ignore_index=True),
        geometry="geometry", crs=edges.crs,
    )  # fmt: skip
    events = exposure.crossing_events(_shares(("xs;xn", 5.0)), edges, _nodes())
    assert events.place.tolist() == ["X"]


def test_a_missing_speed_on_one_leg_does_not_hide_the_other() -> None:
    edges = _edges(mw={"speed_mph": float("nan"), "lanes": float("nan")},
                   me={"speed_mph": 40.0, "lanes": 4.0})  # fmt: skip
    events = exposure.crossing_events(_shares(("os;on", 6.0)), edges, _nodes())
    crossings = exposure.exposed_crossings(events, edges, _nodes(), "bike", 6)
    assert crossings.risk_points.iloc[0] == 5  # 4 lanes raise band 2 to 3; 35+ mph; 4+ lanes


def test_drop_off_traffic_alone_gives_no_points() -> None:
    cars = pd.Series({"on": 100.0, "mw": 1.0, "me": 1.0, "os": 1.0})
    assert exposure.street_risk(_edges(), "bike", cars).risk_points["on"] == 0


def test_out_and_back_links_still_find_the_node_passed() -> None:
    # os reaches c from the south; a pair of links c<->n is ridden out and back,
    # then the route continues east along Main: no crossing.  Ridden north and
    # left onto Main westbound from c, it crosses.
    edges = _edges()
    extra = [_edge("p1", "c", "n", name="Oak Street"), _edge("p2", "n", "c", name="Oak Street")]
    edges = gpd.GeoDataFrame(
        pd.concat([edges, gpd.GeoDataFrame(extra, crs=edges.crs)], ignore_index=True),
        geometry="geometry", crs=edges.crs,
    )  # fmt: skip
    assert exposure_crossings._turns(
        exposure_crossings._Network(edges, _nodes()), ["p1", "p2", "mw"]
    )[-1] == (
        "p2",
        "mw",
        "c",
    )


def _with(edges: gpd.GeoDataFrame, rows: list[dict[str, object]]) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        pd.concat([edges, gpd.GeoDataFrame(rows, crs=edges.crs)], ignore_index=True),
        geometry="geometry", crs=edges.crs,
    )  # fmt: skip


def test_a_second_leg_leaving_the_same_way_does_not_hide_the_crossing() -> None:
    edges = _with(_edges(), [_edge("mw2", "w", "c", name="Main Street", highway="secondary")])
    edges = gpd.GeoDataFrame(
        pd.concat([edges.iloc[[5]], edges.iloc[:5]], ignore_index=True),
        geometry="geometry",
        crs=edges.crs,
    )  # fmt: skip  (the duplicate westward leg comes first)
    events = exposure.crossing_events(_shares(("os;on", 1.0)), edges, _nodes())
    assert events.place.tolist() == ["J:c"]


def test_a_longer_out_and_back_still_reaches_the_turn() -> None:
    extra = [_edge(p, "c", "n", name="Oak Street") for p in ("p1", "p2", "p3")]
    extra.append(_edge("q", "n", "w", name="Pine Street"))
    turns = exposure_crossings._turns(exposure_crossings._Network(_with(_edges(), extra), _nodes()),
                            ["p1", "p2", "p3", "q"])  # fmt: skip
    assert [t[2] for t in turns] == ["n", "c", "n"]


def test_a_quiet_loop_arrives_by_its_last_end() -> None:
    loop = _edge("loop", "c", "c", name="Elm Court")
    loop["geometry"] = LineString([(0, 0), (0, -30), (20, 0), (0, 30), (0, 0)])
    edges = _with(_edges(), [loop])
    events = exposure.crossing_events(_shares(("loop;os", 1.0)), edges, _nodes())
    assert events.place.tolist() == ["J:c"]  # in from the north, out to the south


def test_a_crosswalk_ending_on_another_busy_road_still_counts_that_road() -> None:
    edges = _edges(on={"name": "Oak Street", "highway": "primary"},
                   os={"name": "Oak Street", "highway": "primary"})  # fmt: skip
    walk = _edge("xw", "w", "c", highway="footway", car_allowed=False, crossed_road="secondary",
                 crossing_group="X")  # fmt: skip
    walk["geometry"] = LineString([(-100, 5), (0, 0)])
    events = exposure.crossing_events(_shares(("xw;on", 1.0)), _with(edges, [walk]), _nodes())
    assert sorted(events.place) == ["J:c", "X"]  # Oak is crossed by the left turn


def test_one_signal_covers_both_nodes_of_a_divided_junction() -> None:
    nodes = _nodes()
    nodes = pd.concat([nodes, gpd.GeoDataFrame(
        {"node_id": ["c2"], "control": ["signal"], "crossing_marking": [""]},
        geometry=[Point(0, 20)], crs=nodes.crs)], ignore_index=True)  # fmt: skip
    events = pd.DataFrame({"route": [0, 0], "place": ["J:c", "J:c2"], "kind": "junction",
                           "detail": "Main Street", "weight": 6.0})  # fmt: skip
    # The second carriageway of Main Street meets Oak Street at c2, 20 m north of c.
    m2 = _edge("m2", "w", "c", name="Main Street", highway="secondary")
    m2.update(u="c2", v="w2")
    m2["geometry"] = LineString([(0, 20), (-100, 20)])
    o2 = _edge("o2", "c", "n", name="Oak Street")
    o2.update(u="c2")
    o2["geometry"] = LineString([(0, 20), (0, 100)])
    edges = _with(_edges(), [m2, o2])
    crossings = exposure.exposed_crossings(events, edges, gpd.GeoDataFrame(nodes), "bike", 6)
    assert len(crossings) == 1 and crossings.risk_points.iloc[0] == 0.5
    # The signal screen may name the other node of the junction routes use.
    plain = gpd.GeoDataFrame(nodes.assign(control="none"))
    four = events.iloc[:1].assign(weight=4.0)
    found = exposure.exposed_crossings(four, edges, plain, "bike", 100, helped={"J:c2": 12.0})
    assert found.signal_helps.tolist() == [12.0] and found.people.tolist() == [4.0]


def test_a_crosswalk_ending_on_another_road_of_the_same_class_still_counts_it() -> None:
    edges = _edges(on={"name": "Oak Street", "highway": "secondary"},
                   os={"name": "Oak Street", "highway": "secondary"})  # fmt: skip
    walk = _edge("xw", "w", "c", highway="footway", car_allowed=False, crossed_road="secondary",
                 crossing_group="X")  # fmt: skip
    walk["geometry"] = LineString([(-100, 5), (0, 0)])
    events = exposure.crossing_events(_shares(("xw;on", 1.0)), _with(edges, [walk]), _nodes())
    assert sorted(events.place) == ["J:c", "X"]


def test_a_signal_at_a_node_no_route_uses_still_covers_its_junction() -> None:
    nodes = _nodes()
    nodes = pd.concat([nodes, gpd.GeoDataFrame(
        {"node_id": ["c2"], "control": ["signal"], "crossing_marking": [""]},
        geometry=[Point(0, 20)], crs=nodes.crs)], ignore_index=True)  # fmt: skip
    m2 = _edge("m2", "w", "c", name="Main Street", highway="secondary")
    m2.update(u="c2", v="w2", geometry=LineString([(0, 20), (-100, 20)]))
    o2 = _edge("o2", "c", "n", name="Oak Street")
    o2.update(u="c2", geometry=LineString([(0, 20), (0, 100)]))
    edges = _with(_edges(), [m2, o2])
    events = pd.DataFrame({"route": [0], "place": ["J:c"], "kind": "junction",
                           "detail": "Main Street", "weight": 6.0})  # fmt: skip
    crossings = exposure.exposed_crossings(events, edges, gpd.GeoDataFrame(nodes), "bike", 6)
    assert crossings.risk_points.iloc[0] == 0.5


def test_a_left_turn_onto_a_busy_road_that_ends_here_is_a_crossing() -> None:
    edges = _edges().query("physical_edge_id != 'mw'")
    events = exposure.crossing_events(_shares(("on;me", 1.0)), edges, _nodes())
    assert events.place.tolist() == ["J:c"]  # north to east is a left turn
    assert exposure.crossing_events(_shares(("os;me", 1.0)), edges, _nodes()).empty


def test_a_multipart_line_with_a_reversed_piece_gives_the_right_bearing() -> None:
    from shapely.geometry import MultiLineString

    edges = _edges(os={"geometry": MultiLineString([[(0, -100), (0, -50)], [(0, 0), (0, -50)]])})
    events = exposure.crossing_events(_shares(("os;on", 1.0)), edges, _nodes())
    assert events.place.tolist() == ["J:c"]


def test_a_divided_road_adds_up_its_carriageways_lanes() -> None:
    nodes = _nodes()
    nodes = pd.concat([nodes, gpd.GeoDataFrame(
        {"node_id": ["c2", "w2", "e2"], "control": ["none"] * 3, "crossing_marking": [""] * 3},
        geometry=[Point(0, 20), Point(-100, 20), Point(100, 20)], crs=nodes.crs)],
        ignore_index=True)  # fmt: skip
    main = {"name": "Main Street", "highway": "secondary", "oneway": "yes", "lanes": 2.0}
    edges = _edges(mw=main, me=main)
    rows = []
    for pid, u, v, line in [("m2e", "e2", "c2", [(100, 20), (0, 20)]),
                            ("m2w", "c2", "w2", [(0, 20), (-100, 20)])]:  # fmt: skip
        row = _edge(pid, "w", "c", **main)
        row.update(u=u, v=v, geometry=LineString(line))
        rows.append(row)
    link = _edge("ol", "c", "n", name="Oak Street")
    link.update(v="c2", geometry=LineString([(0, 0), (0, 20)]))
    edges = _with(edges, [*rows, link])
    events = pd.DataFrame({"route": [0, 0], "place": ["J:c", "J:c2"], "kind": "junction",
                           "detail": "Main Street", "weight": 6.0})  # fmt: skip
    crossings = exposure.exposed_crossings(events, edges, gpd.GeoDataFrame(nodes), "bike", 6)
    assert len(crossings) == 1 and crossings.risk_points.iloc[0] == 3  # band 2, 4 lanes
    # A node no route crosses at brings the people a signal there would help, not its lanes.
    one = events.iloc[:1].assign(weight=12.0)
    for helped in ({}, {"J:c2": 12.0}):
        found = exposure.exposed_crossings(one, edges, gpd.GeoDataFrame(nodes), "bike", 100,
                                           helped=helped)  # fmt: skip
        assert found.risk_points.tolist() == [2] and found.tier.tolist() == ["watch"]
        assert found.people.tolist() == [12.0]
        assert found.signal_helps.tolist() == [helped.get("J:c2", 0.0)]


def test_a_signal_mapped_on_the_approaches_controls_the_junction() -> None:
    events = exposure.crossing_events(_shares(("os;on", 6.0)), _edges(), _nodes())
    crossings = exposure.exposed_crossings(
        events, _edges(), _nodes(), "bike", 6, signal_nodes=frozenset({"c"})
    )
    assert crossings.risk_points.iloc[0] == 0.5


def test_a_junction_is_drawn_at_its_node() -> None:
    from shapely.geometry import MultiLineString

    edges = _edges(os={"geometry": MultiLineString([[(0, -100), (0, -50)], [(0, 0), (0, -50)]])})
    edges = gpd.GeoDataFrame(
        pd.concat([edges[edges.physical_edge_id.eq("os")], edges[~edges.physical_edge_id.eq("os")]]),
        geometry="geometry", crs=edges.crs,
    )  # fmt: skip
    events = exposure.crossing_events(_shares(("os;on", 6.0)), edges, _nodes())
    crossings = exposure.exposed_crossings(events, edges, _nodes(), "bike", 6)
    assert crossings.geometry.iloc[0].equals(Point(0, 0))


def test_where_two_divided_roads_meet_each_carriageway_counts_once() -> None:
    # Main's two one-lane carriageways (eastbound at y=0, westbound at y=10) meet
    # Oak's two (northbound at x=0, southbound at x=10): four nodes, one junction.
    pts = {"a": (0, 0), "b": (10, 0), "d": (0, 10), "f": (10, 10),
           "W0": (-100, 0), "E0": (100, 0), "W1": (-100, 10), "E1": (100, 10),
           "S0": (0, -100), "N0": (0, 100), "S1": (10, -100), "N1": (10, 100)}  # fmt: skip
    main = {"name": "Main Street", "highway": "secondary", "oneway": "yes", "lanes": 1.0,
            "traffic_aadt": 10000.0}  # fmt: skip
    oak = {"name": "Oak Street", "oneway": "yes", "lanes": 1.0}
    links = [("W0", "a", main), ("a", "b", main), ("b", "E0", main),
             ("E1", "f", main), ("f", "d", main), ("d", "W1", main),
             ("S0", "a", oak), ("a", "d", oak), ("d", "N0", oak),
             ("N1", "f", oak), ("f", "b", oak), ("b", "S1", oak)]  # fmt: skip
    rows = []
    for u, v, attrs in links:
        row = _edge(f"{u}-{v}", "c", "n", **attrs)
        row.update(u=u, v=v, geometry=LineString([pts[u], pts[v]]))
        rows.append(row)
    edges = gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:26910")
    nodes = gpd.GeoDataFrame(
        {"node_id": list(pts), "control": "none", "crossing_marking": ""},
        geometry=[Point(xy) for xy in pts.values()], crs="EPSG:26910",
    )  # fmt: skip
    events = exposure.crossing_events(
        _shares(("S0-a;a-d;d-N0", 3.0), ("N1-f;f-b;b-S1", 3.0)), edges, nodes
    )
    crossings = exposure.exposed_crossings(events, edges, nodes, "bike", 6)
    assert len(crossings) == 1 and crossings.risk_points.iloc[0] == 2  # band 2, 2 lanes


def test_a_curved_approach_is_still_the_same_carriageway() -> None:
    nodes = _nodes()
    nodes = pd.concat([nodes, gpd.GeoDataFrame(
        {"node_id": ["c2", "w2", "e2", "sw"], "control": "none", "crossing_marking": ""},
        geometry=[Point(0, 10), Point(-100, 10), Point(100, 10), Point(-100, -100)],
        crs=nodes.crs)], ignore_index=True)  # fmt: skip
    main = {"name": "Main Street", "highway": "secondary", "oneway": "yes",
            "traffic_aadt": 10000.0}  # fmt: skip
    links = [("sw", "c", [(-100, -100), (-100, -50), (-50, 0), (0, 0)], 1.0),
             ("c", "e", [(0, 0), (100, 0)], 1.0),
             ("e2", "c2", [(100, 10), (0, 10)], 2.0),
             ("c2", "w2", [(0, 10), (-100, 10)], 2.0)]  # fmt: skip
    rows = [_edge("os", "s", "c", name="Oak Street")]
    for u, v, line, lanes in links:
        row = _edge(f"{u}-{v}", "c", "n", **main, lanes=lanes)
        row.update(u=u, v=v, geometry=LineString(line))
        rows.append(row)
    link = _edge("ol", "c", "n", name="Oak Street")
    link.update(v="c2", geometry=LineString([(0, 0), (0, 10)]))
    rows.append(link)
    edges = gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:26910")
    events = pd.DataFrame({"route": [0, 0], "place": ["J:c", "J:c2"], "kind": "junction",
                           "detail": "Main Street", "weight": 6.0})  # fmt: skip
    crossings = exposure.exposed_crossings(events, edges, gpd.GeoDataFrame(nodes), "bike", 6)
    assert crossings.risk_points.iloc[0] == 2  # band 2; 1 + 2 = 3 lanes


def test_a_one_way_street_bending_at_a_junction_is_one_carriageway() -> None:
    main = {"name": "Main Street", "highway": "secondary", "oneway": "yes", "lanes": 2.0,
            "traffic_aadt": 10000.0}  # fmt: skip
    edges = _edges(mw=main, me=main)
    edges.loc[edges.physical_edge_id.eq("me"), "v"] = "n"
    edges.loc[edges.physical_edge_id.eq("me"), "geometry"] = gpd.GeoSeries(
        [LineString([(0, 0), (0, 100)])], index=edges.index[edges.physical_edge_id.eq("me")]
    )
    events = pd.DataFrame({"route": [0], "place": ["J:c"], "kind": "junction",
                           "detail": "Main Street", "weight": 6.0})  # fmt: skip
    crossings = exposure.exposed_crossings(events, edges, _nodes(), "bike", 6)
    assert crossings.risk_points.iloc[0] == 2  # band 2, 2 lanes


def test_each_place_says_why_it_is_in_its_tier() -> None:
    assert exposure_rules.tier_reason(4, 86.1, 1000) == (
        "Priority: 4 traffic danger points, and about 86 people use it."
    )
    assert exposure_rules.tier_reason(1, 373.6, 1000) == (
        "Watch: about 374 people use it, but it has 1 traffic danger point."
    )
    assert exposure_rules.tier_reason(4, 2.5, 1000) == (
        "Watch: 4 traffic danger points, but fewer than 10 people use it (about 2)."
    )
    assert "about 9.99" in exposure_rules.tier_reason(4, 9.99, 1000)
    # Less than half of one is "fewer than 1", not a false "about 0.02".
    tiny = exposure_rules.tier_reason(3, 0.02, 0.2, exposure_rules.FixFirst(min_share=0.05))
    assert "and fewer than 1 person uses it." in tiny and "0.02" not in tiny
    streets = exposure.exposed_streets(
        _edges(), pd.Series({"mw": 10.0}), exposure.street_risk(_edges(), "bike"), counted=30
    )
    assert streets.tier_reason.iloc[0].startswith("Priority: 3 traffic danger points")


def test_traffic_from_the_road_type_says_it_is_estimated() -> None:
    walk = _edges(mw={"pedestrian_status": "unknown"},
                  me={"pedestrian_status": "unknown", "traffic_aadt": 12000.0})  # fmt: skip
    risk = exposure.street_risk(walk, "walk")
    assert "estimated from the road type" in risk.risk_factors["mw"]
    assert "estimated" not in risk.risk_factors["me"]
    assert exposure_lists.traffic_words(4, True) == "30,000 or more vehicles a day"


def test_reasons_keep_enough_digits_to_stay_true() -> None:
    assert "it has 2.999 traffic danger points." in exposure_rules.tier_reason(2.999, 10, 1000)
    reason = exposure_rules.tier_reason(
        4, 1.233, 24.68, exposure_rules.FixFirst(min_share=0.05)
    )  # the bar is 1.234
    assert (
        "fewer than 1.234 people use it (about 1.233; the bar is 5% of the 24.7 counted)" in reason
    )


def test_a_negative_count_is_not_a_count() -> None:
    walk = _edges(mw={"pedestrian_status": "unknown", "traffic_aadt": -1.0})
    assert "estimated from the road type" in exposure.street_risk(walk, "walk").risk_factors["mw"]


def test_one_risk_point_is_singular() -> None:
    assert "it has 1 traffic danger point." in exposure_rules.tier_reason(1, 50, 1000)


def _run(flow: dict[str, float], *routes: tuple[str, float]) -> exposure.RunFlows:
    return exposure.RunFlows(pd.Series(flow), _shares(*routes))


def test_destinations_together_add_up_and_say_how_many_come_from_each() -> None:
    runs = {
        "almond": _run({"mw": 4.0, "me": 4.0}, ("mw;on", 3.0), ("mw;me", 1.0)),
        "egan": _run({"mw": 6.0, "me": 2.0}, ("os;on", 2.0), ("mw;on", 1.0)),
    }
    streets, crossings = exposure.combined_exposure(_edges(), _nodes(), runs, "bike")
    main = streets.iloc[0]
    assert main.people == 10.0  # the busiest link, mw, carries 4 + 6
    assert json.loads(main.people_by_destination) == {"egan": 6.0, "almond": 4.0}
    assert main.tier == "priority"
    oak = crossings.iloc[0]  # Main Street crossed by the routes turning onto Oak
    assert oak.people == 6.0 and json.loads(oak.people_by_destination) == {
        "almond": 3.0,
        "egan": 3.0,
    }
    assert list(streets.columns) == exposure.STREET_COLUMNS
    assert list(crossings.columns) == exposure.CROSSING_COLUMNS


def test_a_place_is_judged_on_everyone_together() -> None:
    # 6 people at an LTS 3 street: under the bar of 10 for either school alone,
    # but together the street carries 12.
    runs = {
        "a": _run({"mw": 6.0}, ("mw", 100.0)),
        "b": _run({"mw": 6.0}, ("mw", 100.0)),
    }
    alone = exposure.exposure(_edges(), _nodes(), pd.Series({"mw": 6.0}),
                              _shares(("mw", 100.0)), "bike")[0]  # fmt: skip
    together = exposure.combined_exposure(_edges(), _nodes(), runs, "bike")[0]
    assert alone.tier.tolist() == ["watch"] and together.tier.tolist() == ["priority"]
    assert alone.people_by_destination.eq("").all()


def test_drop_off_traffic_together_is_every_destinations_car_trips() -> None:
    quiet = {"me": 2.0, "on": 2.0, "os": 2.0}  # the other streets' car trips
    bikes = (pd.Series({"mw": 5.0}), _shares(("mw", 5.0)))
    a = exposure.RunFlows(*bikes, pd.Series({"mw": 1.0, **quiet}))
    b = exposure.RunFlows(*bikes, pd.Series({"mw": 9.0, **quiet}))
    alone = exposure.exposure(_edges(), _nodes(), *bikes, "bike", a.car_flow)[0]
    together = exposure.combined_exposure(_edges(), _nodes(), {"a": a, "b": b}, "bike")[0]
    assert "car trips to the destination" not in alone.risk_factors.iloc[0]
    assert "car trips to the destination" in together.risk_factors.iloc[0]


def test_together_edge_ids_as_numbers_or_text_add_up() -> None:
    edges = _edges(mw={"physical_edge_id": "1"})
    runs = {
        "a": exposure.RunFlows(pd.Series({1: 5.0}), _shares(("1", 5.0))),
        "b": exposure.RunFlows(pd.Series({"1": 7.0}), _shares(("1", 7.0))),
    }
    streets = exposure.combined_exposure(edges, _nodes(), runs, "bike")[0]
    assert streets.people.tolist() == [12.0]
    assert json.loads(streets.people_by_destination.iloc[0]) == {"b": 7.0, "a": 5.0}


def test_together_with_no_runs_gives_empty_lists() -> None:
    streets, crossings = exposure.combined_exposure(_edges(), _nodes(), {}, "walk")
    assert streets.empty and list(streets.columns) == exposure.STREET_COLUMNS
    assert crossings.empty and list(crossings.columns) == exposure.CROSSING_COLUMNS


def test_fix_first_places_are_numbered_first_without_gaps() -> None:
    """A watch place outranks no priority place, whatever its exposure."""
    table = pd.DataFrame(
        {
            "place_id": ["a", "b", "c", "d"],
            "people": [100.0, 16.0, 50.0, 18.0],
            "risk_points": [1.0, 3.0, 1.0, 4.0],
            "geometry": [Point(0, 0)] * 4,
        }
    )
    table["exposure"] = table.people * table.risk_points
    out = exposure_lists.ranked(
        table, ["rank", "place_id", "tier", "exposure", "geometry"], None, 200.0,
        exposure_rules.FixFirst(),
    )  # fmt: skip
    assert out.place_id.tolist() == ["d", "b", "a", "c"]
    assert out.tier.tolist() == ["priority", "priority", "watch", "watch"]
    assert out["rank"].tolist() == [1, 2, 3, 4]


def test_the_network_tables_are_built_once_for_the_same_edges_and_nodes() -> None:
    edges, nodes = _edges(), _nodes()
    first = exposure_crossings._tables(edges, nodes)
    assert exposure_crossings._tables(edges, nodes) is first
    # Another table, or the same one changed in shape, is built again.
    assert exposure_crossings._tables(edges.copy(), nodes) is not first
    again = exposure_crossings._tables(edges, nodes)
    edges["extra"] = 1
    assert exposure_crossings._tables(edges, nodes) is not again


# Issue #178: a junction's crosswalk is mapped a few metres along a leg, not on its node.
def _junction_crossing(
    *extra: dict[str, object],
    marks: dict[str, str] | None = None,
    changes: dict[str, dict[str, object]] | None = None,
    centre: str = "",
) -> str:
    """The factors of the junction crossing straight over Main Street at c.

    ``marks`` adds nodes "m0", "m1", ... at "x,y" with that crossing paint;
    ``centre`` is the paint tagged on the junction node c itself."""
    edges = _edges(**(changes or {}))
    if extra:
        edges = gpd.GeoDataFrame([*edges.to_dict("records"), *extra], geometry="geometry",
                                 crs=edges.crs)  # fmt: skip
    nodes = _nodes()
    nodes.loc[nodes.node_id.eq("c"), "crossing_marking"] = centre
    if marks:
        added = gpd.GeoDataFrame(
            {"node_id": [f"m{i}" for i in range(len(marks))], "control": ["none"] * len(marks),
             "crossing_marking": list(marks.values())},
            geometry=[Point(*map(float, xy.split(","))) for xy in marks], crs=nodes.crs,
        )  # fmt: skip
        nodes = gpd.GeoDataFrame(pd.concat([nodes, added], ignore_index=True), crs=nodes.crs)
    events = exposure.crossing_events(_shares(("os;on", 1.0)), edges, nodes)
    rows = exposure.exposed_crossings(events, edges, nodes, "walk", 1)
    return str(rows.set_index("place_id").risk_factors["J:c"])


def _way(x: float, *, across: str = "main", **attrs: object) -> dict[str, object]:
    """A crossing way 'x' metres from c, across Main Street or across Oak Street."""
    line = LineString([(x, -10), (x, 10)]) if across == "main" else LineString([(-8, x), (8, x)])
    road = "secondary" if across == "main" else "residential"
    row = _edge("w", "f1", "f2", highway="footway", car_allowed=False, crossed_road=road)
    row.update(geometry=line, physical_edge_id=f"w{x}{across}", **attrs)
    return row


def test_a_junction_with_nothing_mapped_says_its_crosswalk_is_unknown() -> None:
    assert "no crosswalk recorded on the map (check on site) (+1)" in _junction_crossing()


def test_a_marked_crossing_way_beside_a_junction_marks_it() -> None:
    assert "crosswalk" not in _junction_crossing(_way(8.0, crossing_marking="marked"))
    assert "crosswalk" not in _junction_crossing(_way(-11.0))  # a mapped way is marked
    unmarked = _junction_crossing(_way(8.0, crossing_marking="unmarked"))
    assert "no marked crosswalk on the map (+1)" in unmarked
    # One marked leg marks the junction, as at a road marked on one side only.
    both = _junction_crossing(_way(8.0, crossing_marking="unmarked"), _way(-11.0))
    assert "crosswalk" not in both


def test_a_marked_crosswalk_node_on_the_road_marks_the_junction() -> None:
    assert "crosswalk" not in _junction_crossing(marks={"7,0": "marked"})
    assert "no marked crosswalk on the map" in _junction_crossing(marks={"7,0": "unmarked"})
    assert "no crosswalk recorded" in _junction_crossing(marks={"7,5": "marked"})  # off the road


def test_a_crossing_far_off_or_of_the_side_street_does_not_mark_the_junction() -> None:
    assert "no crosswalk recorded" in _junction_crossing(_way(25.0, crossing_marking="marked"))
    side = _way(8.0, across="oak", crossing_marking="marked")
    assert "no crosswalk recorded" in _junction_crossing(side)


def test_a_crossing_must_meet_the_road_within_reach_of_the_junction() -> None:
    # Within 11 m of the junction, but it meets Main Street only 35 m away (review CW-01).
    far = _way(0.0, crossing_marking="marked")
    far["geometry"] = LineString([(0, 11), (35, 1), (35, -10)])
    assert "no crosswalk recorded" in _junction_crossing(far)


def test_a_crossings_class_is_checked_against_the_road_piece_it_meets() -> None:
    # A secondary road's crossing 0.5 m from Main's primary leg is not Main's crossing,
    # though Main's other leg is secondary (review CW-01).
    side = _way(0.0, crossing_marking="marked")
    side["geometry"] = LineString([(-10, 0.5), (-10, 10)])
    assert "no crosswalk recorded" in _junction_crossing(
        side, changes={"mw": {"highway": "primary"}}
    )


def test_a_crossing_ways_own_node_does_not_overrule_its_settled_paint() -> None:
    # Ingestion settles a way and its on-road node into one marking (review CW-02).
    half = _way(8.0, crossing_marking="unmarked", v="m0")
    half["geometry"] = LineString([(8, -10), (8, 0)])
    assert "no marked crosswalk" in _junction_crossing(half, marks={"8,0": "marked"})
    other = _way(-11.0, crossing_marking="marked")  # another leg's marked crossing still counts
    assert "crosswalk" not in _junction_crossing(half, other, marks={"8,0": "marked"})


@pytest.mark.parametrize(("paint", "words"), [("marked", ""), ("unmarked", "no marked crosswalk")])
def test_a_crossing_ways_node_counts_where_the_way_is_classed_for_another_road(
    paint: str, words: str
) -> None:
    # One footway crosses Main (secondary) and then a primary road: ingestion
    # classes every piece primary, so the way does not count for Main, and its
    # node on Main speaks for itself (review CW-03).
    half = _way(8.0, crossed_road="primary", crossing_marking="", v="m0")
    half["geometry"] = LineString([(8, -10), (8, 0)])
    factors = _junction_crossing(half, marks={"8,0": paint})
    assert (words in factors) if words else ("crosswalk" not in factors)
    at_centre = _way(0.0, crossed_road="primary", crossing_marking="", v="c")
    at_centre["geometry"] = LineString([(3, -10), (0, 0)])
    factors = _junction_crossing(at_centre, centre=paint)
    assert (words in factors) if words else ("crosswalk" not in factors)


def test_someone_walking_along_a_road_crosses_it_only_to_leave_on_the_other_side() -> None:
    # Main runs east from c through c4 (Pine, north p1 and south p2) to e.
    main = {"name": "Main Street", "highway": "secondary"}
    rows = []
    for pid, u, v, line, attrs in [
        ("m1", "c", "c4", [(0, 0), (50, 0)], main), ("m2", "c4", "e", [(50, 0), (100, 0)], main),
        ("p1", "c4", "p1", [(50, 0), (50, 90)], {"name": "Pine Street"}),
        ("p2", "p2", "c4", [(50, -90), (50, 0)], {"name": "Pine Street"}),
    ]:  # fmt: skip
        row = _edge(pid, "w", "c", **attrs)
        row.update(u=u, v=v, geometry=LineString(line))
        rows.append(row)
    base = _edges()
    edges = _with(gpd.GeoDataFrame(base[~base.physical_edge_id.eq("me")]), rows)
    extra = gpd.GeoDataFrame(
        {"node_id": ["c4", "p1", "p2"], "control": "none", "crossing_marking": ""},
        geometry=[Point(50, 0), Point(50, 90), Point(50, -90)], crs=edges.crs,
    )  # fmt: skip

    def crossed(route: str, mode: str, *signals: str, near: str = "") -> list[str]:
        nodes = gpd.GeoDataFrame(pd.concat([_nodes(), extra], ignore_index=True))
        nodes.loc[nodes.node_id.isin(signals), "control"] = "signal"
        inside = frozenset({near} - {""})  # a signal's footprint
        return exposure.crossing_events(
            _shares((route, 1.0)), edges, nodes, mode, inside
        ).place.tolist()

    assert crossed("os;m1;p2", "walk") == []  # from the south and back to the south
    assert crossed("on;m1;p1", "walk") == []  # the same on the north side
    assert crossed("os;m1;p1", "walk") == ["J:c4"]  # to the north: once, where it leaves
    assert crossed("p1;m1;os", "walk") == ["J:c"]
    assert crossed("os;m1;p1", "walk", "c") == ["J:c"]  # or at the signal on the way
    assert crossed("os;m1;p1", "walk", "c", "c4") == ["J:c4"]  # at the last of two
    assert crossed("os;m1;p1", "walk", near="c") == ["J:c"]
    # A footway is a way off the road, as in the routing.
    pine = edges.physical_edge_id.isin(["p1", "p2"])
    edges = edges.assign(highway=edges.highway.mask(pine, "footway"),
                         car_allowed=edges.car_allowed.mask(pine, False))  # fmt: skip
    assert crossed("os;m1;p1", "walk") == ["J:c4"]
    pine = edges.physical_edge_id.isin(["p1", "p2"])
    edges = edges.assign(highway=edges.highway.mask(pine, "residential"),
                         car_allowed=edges.car_allowed.mask(pine, True))  # fmt: skip
    assert crossed("m1;p1", "walk") == []  # starting on the road, on either side
    assert crossed("os;on", "walk") == ["J:c"]
    # Someone cycling keeps right, so each left turn crosses: onto Main, and off it.
    assert crossed("on;m1;p1", "bike") == ["J:c", "J:c4"]
    assert crossed("os;m1;p2", "bike") == []


def _stretches(*starts: float, name: str = "Long Road") -> gpd.GeoDataFrame:
    """100 m stretches of one street, each starting this far along it."""
    rows = [(f"s{i}", LineString([(x, 0), (x + 100, 0)])) for i, x in enumerate(starts)]
    edges = _edges().iloc[[0] * len(rows)].reset_index(drop=True)
    ids = [r[0] for r in rows]
    return edges.assign(
        physical_edge_id=ids, name=name, u=[f"{i}a" for i in ids], v=[f"{i}b" for i in ids],
        geometry=gpd.GeoSeries([r[1] for r in rows], crs=edges.crs), length_m=100.0,
    )  # fmt: skip


def test_priority_stretches_of_a_street_within_half_a_mile_are_one_entry() -> None:
    edges = _stretches(0, 700, 1500, 3000)  # 600 and 700 m apart, then 1,400 m
    risk = exposure.street_risk(edges, "bike")
    flow = pd.Series({"s0": 20.0, "s1": 40.0, "s2": 30.0, "s3": 15.0})
    found = exposure.exposed_streets(edges, flow, risk, counted=100)
    assert found.people.tolist() == [40.0, 15.0]  # the busiest stretch speaks for the entry
    assert found.physical_edge_ids[0] == "s0;s1;s2"
    assert found.label[0].endswith("(and 2 more stretches nearby)")
    assert found.geometry[0].length == pytest.approx(300)
    assert found.person_km[0] == pytest.approx(9.0)


def test_watch_stretches_are_not_joined() -> None:
    edges = _stretches(0, 700)
    risk = exposure.street_risk(edges, "bike")
    found = exposure.exposed_streets(edges, pd.Series({"s0": 20.0, "s1": 4.0}), risk, counted=100)
    assert found.tier.tolist() == ["priority", "watch"]
    assert "nearby" not in " ".join(found.label)


def test_a_crossing_everyone_avoids_is_priority_when_a_signal_would_help_enough() -> None:
    busy: dict[str, object] = {"traffic_aadt": 40000.0}
    args = (
        _edges(mw=busy, me=busy),
        _nodes(),
        pd.Series({"on": 12.0}),
        _shares(("on", 12.0)),
        "bike",
    )

    def crossings(helped: dict[str, float]) -> gpd.GeoDataFrame:
        runs = {"a": exposure.RunFlows(args[2], args[3], helped=helped)}
        return exposure.combined_exposure(args[0], args[1], runs, "bike")[1]

    assert crossings({}).empty and crossings({"J:c": 9.9}).empty
    found = crossings({"J:c": 12.0})
    assert found.physical_edge_ids.tolist() == ["J:c"] and found.tier.tolist() == ["priority"]
    assert found.people[0] == 0 and found.signal_helps[0] == 12
    assert "a signal here would help about 12" in found.tier_reason[0]


def test_joining_stretches_moves_no_other_street_into_priority() -> None:
    edges = _stretches(0, 700, 5000, 9000)
    edges["name"] = ["Long Road", "Long Road", "Elm Street", "Oak Street"]
    rule = exposure_rules.FixFirst(busiest_share=0.5)
    risk = exposure.street_risk(edges, "bike")
    flow = pd.Series({"s0": 100.0, "s1": 90.0, "s2": 80.0, "s3": 70.0})
    for points in ([1.0] * 4, [3.0, 3.0, 1.0, 1.0]):
        found = exposure.exposed_streets(
            edges, flow, risk.assign(risk_points=points), counted=400, rule=rule
        )
        assert found.tier.tolist() == ["priority", "watch", "watch"]
        assert found.physical_edge_ids[0] == "s0;s1"
