"""Improvement screens on a small made-up network, checked by hand."""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path

import geopandas as gpd
import networkx as nx
import pandas as pd
import pytest
from shapely import wkb
from shapely.geometry import LineString, MultiLineString, Point

from walkbike_routes.analysis import places, screens
from walkbike_routes.costs import presets
from walkbike_routes.models import Mode
from walkbike_routes.report import text
from walkbike_routes.routing.costs import CostComponents
from walkbike_routes.routing.turns import Transition, sink, state

CRS = 26910


def _edges(rows: list[dict[str, object]]) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        [{"geometry": LineString([(i, 0), (i + 1, 0)]), **row} for i, row in enumerate(rows)],
        geometry="geometry",
        crs=CRS,
    )


def test_treatments_fix_only_what_they_can() -> None:
    edges = _edges([
        {"physical_edge_id": "busy", "lts_best": 4, "bike_allowed": True, "pedestrian_status": "unknown", "ped_allowed": True},
        {"physical_edge_id": "calm", "lts_best": 2, "bike_allowed": True, "pedestrian_status": "supported", "ped_allowed": True},
        {"physical_edge_id": "freeway", "lts_best": 4, "bike_allowed": False, "pedestrian_status": "problematic", "ped_allowed": False},
    ])  # fmt: skip
    bike = screens.treat_edges(edges, screens.BIKE_LANE).set_index("physical_edge_id")
    assert bike.lts_best.to_dict() == {"busy": 1, "calm": 2, "freeway": 4}
    walk = screens.treat_edges(edges, screens.SIDEWALK).set_index("physical_edge_id")
    assert walk.pedestrian_status.to_dict() == {
        "busy": "supported", "calm": "supported", "freeway": "problematic"
    }  # fmt: skip
    assert edges.lts_best.tolist() == [4, 2, 4]  # the input is left alone
    # Furth's levels are treated on their own: "calm" is LTS 3 by Furth only.
    furth = edges.assign(lts_furth=[4, 3, 4])
    treated = screens.treat_edges(furth, screens.BIKE_LANE).set_index("physical_edge_id")
    assert treated.lts_furth.to_dict() == {"busy": 1, "calm": 1, "freeway": 4}
    assert treated.lts_best.to_dict() == {"busy": 1, "calm": 2, "freeway": 4}
    assert treated.bike_facility.to_dict()["calm"] != "track"  # facilities follow lts_best
    with pytest.raises(ValueError, match="no improvement treatment for car"):
        screens.treatments(Mode.CAR)


def test_crossing_treatments_change_only_crossings() -> None:
    edges = _edges([
        {"physical_edge_id": "walk", "pedestrian_status": "unknown"},
        {"physical_edge_id": "paint", "crossed_road": "tertiary", "crossing_marking": "unmarked", "pedestrian_status": "supported"},
        {"physical_edge_id": "lit", "crossed_road": "primary", "crossing": "traffic_signals", "pedestrian_status": "supported"},
        {"physical_edge_id": "wide", "crossed_road": "primary", "crossing_marking": "marked", "pedestrian_status": "supported"},
        {"physical_edge_id": "quiet", "crossed_road": "residential", "crossing_marking": "unmarked", "pedestrian_status": "unknown"},
    ])  # fmt: skip
    side = screens.treat_edges(edges, screens.SIDEWALK).set_index("physical_edge_id")
    assert side.pedestrian_status.to_dict()["walk"] == "supported"
    assert side.pedestrian_status.to_dict()["quiet"] == "unknown"  # a crossing is no sidewalk
    paint = screens.treat_edges(edges, screens.CROSSWALK).set_index("physical_edge_id")
    assert paint.crossing_marking.to_dict() == {
        "walk": "", "paint": "marked", "lit": "", "wide": "marked", "quiet": "marked"
    }  # fmt: skip
    assert paint.pedestrian_status.to_dict()["walk"] == "unknown"
    signal = screens.treat_edges(edges, screens.WALK_SIGNAL).set_index("physical_edge_id")
    assert signal.crossing.fillna("").to_dict() == {  # busy roads only
        "walk": "", "paint": "traffic_signals", "lit": "traffic_signals",
        "wide": "traffic_signals", "quiet": "",
    }  # fmt: skip
    assert screens.treat_edges(edges, screens.BIKE_SIGNAL).equals(edges)  # junctions only
    # The new signal's wait goes on its crossing, split over the crossing's pieces.
    links = gpd.GeoDataFrame({"physical_edge_id": ["paint", "lit", "walk"],
                          "travel_time_s": [10.0, 10.0, 10.0], "generalized_cost_s": [50.0] * 3})  # fmt: skip
    halves = signal.reset_index().assign(crossing_share=[1.0, 0.5, 1.0, 1.0, 1.0])
    waited = screens.add_signal_wait(links, edges, halves, 30.0)
    # "paint" is half of its crossing; "lit" had its signal already.
    assert waited.travel_time_s.tolist() == [25.0, 10.0, 10.0]
    assert waited.generalized_cost_s.tolist() == [65.0, 50.0, 50.0]
    # A link that crosses ("across") already pays the new signal's wait when the
    # links are rebuilt, so it is not charged again.
    crossing = halves.assign(movement_type=["along", "across", "across", "across", "across"])
    again = screens.add_signal_wait(links, edges, crossing, 30.0)
    assert again.travel_time_s.tolist() == [10.0, 10.0, 10.0]
    timed = screens.add_signal_wait(links, edges, halves, 30.0, in_cost=False)
    assert timed.travel_time_s.tolist() == [25.0, 10.0, 10.0]
    assert timed.generalized_cost_s.tolist() == [50.0, 50.0, 50.0]


def test_busy_streets_without_protection_are_treated_whatever_their_stress() -> None:
    edges = _edges([
        # LTS 2 at 25 mph, but 11,000 vehicles a day: Broach charges for that traffic.
        {"physical_edge_id": "counted", "lts_best": 2, "highway": "tertiary", "traffic_aadt": 11_000, "bike_facility": "none"},
        {"physical_edge_id": "painted", "lts_best": 2, "highway": "tertiary", "traffic_aadt": 15_000, "bike_facility": "lane"},
        {"physical_edge_id": "secondary", "lts_best": 2, "highway": "secondary", "traffic_aadt": None, "bike_facility": "none"},
        {"physical_edge_id": "quiet", "lts_best": 2, "highway": "tertiary", "traffic_aadt": 9_000, "bike_facility": "none"},
        {"physical_edge_id": "protected", "lts_best": 1, "highway": "tertiary", "traffic_aadt": 25_000, "bike_facility": "track"},
        {"physical_edge_id": "path", "lts_best": 1, "highway": "cycleway", "traffic_aadt": None, "bike_facility": "path"},
    ])  # fmt: skip
    busy = screens.busy_without_protection(edges)
    assert edges.physical_edge_id[busy].tolist() == ["counted", "painted", "secondary"]
    bike = screens.treat_edges(edges, screens.BIKE_LANE).set_index("physical_edge_id")
    assert bike.bike_facility.to_dict() == {
        "counted": "track", "painted": "track", "secondary": "track",
        "quiet": "none", "protected": "track", "path": "path",
    }  # fmt: skip
    assert bike.lts_best.to_dict()["quiet"] == 2 and bike.lts_best.to_dict()["counted"] == 1
    furth = screens.treat_edges(edges.assign(lts_furth=2), screens.BIKE_LANE)
    assert furth.set_index("physical_edge_id").lts_furth.to_dict() == {
        "counted": 1, "painted": 1, "secondary": 1, "quiet": 2, "protected": 2, "path": 2,
    }  # fmt: skip


def _links(rows: list[tuple[str, str, str, float, str]]) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        [{"routable_link_id": f"l:{e}", "physical_edge_id": e, "u": u, "v": v, "direction": d,
          "generalized_cost_s": c, "geometry": LineString([(0, 0), (1, 0)])}
         for e, u, v, c, d in rows],
        geometry="geometry", crs=CRS,
    )  # fmt: skip


def test_the_screen_graph_marks_what_the_treatment_improves_or_opens() -> None:
    baseline = _links([("calm", "A", "B", 100, "both"), ("busy", "B", "C", 400, "forward")])
    treated = _links([("calm", "A", "B", 100, "both"), ("busy", "B", "C", 150, "forward"),
                      ("new", "C", "D", 50, "both"), ("twin", "B", "A", 10, "forward")])  # fmt: skip
    graph, improved = screens.screen_graph(baseline, treated, preferred_cost="generalized_cost_s")
    assert improved == {"l:busy", "l:new"}
    assert graph["B"]["C"]["treated_cost_s"] == 150 and graph["B"]["C"]["baseline_available"]
    assert graph["C"]["D"]["baseline_available"] is False and graph.has_edge("D", "C")
    assert graph["B"]["A"]["routable_link_id"] == "l:calm"  # the baseline link keeps its place


def test_an_opened_one_way_link_is_kept_beside_a_baseline_link_the_other_way() -> None:
    baseline = _links([("back", "D", "H", 60, "forward"), ("h1", "H", "X", 90, "forward"),
                       ("h2", "X", "D", 90, "forward")])  # fmt: skip
    treated = pd.concat([baseline, _links([("new", "H", "D", 60, "forward")])])
    graph, improved = screens.screen_graph(baseline, gpd.GeoDataFrame(treated, crs=CRS),
                                           preferred_cost="generalized_cost_s")  # fmt: skip
    assert improved == {"l:new"} and graph["H"]["D"]["routable_link_id"] == "l:new"
    assert graph["D"]["H"]["routable_link_id"] == "l:back"


def _graph() -> nx.DiGraph[str]:
    # Home H to destination D: a calm detour H-x-D (300 s) or the busy main
    # street H-m-D, two blocks: 400 s each today, 50 s each with a protected lane.
    # A missing sidewalk link H-D opens only when treated, at 200 s.
    graph: nx.DiGraph[str] = nx.DiGraph()
    for edge, u, v, cost, treated, available in [
        ("c1", "H", "x", 150, 150, True), ("c2", "x", "D", 150, 150, True),
        ("m1", "H", "m", 400, 50, True), ("m2", "m", "D", 400, 50, True),
        ("y1", "m", "y", 100, 100, True),  # a calm side street splits Main into two blocks
    ]:  # fmt: skip
        graph.add_edge(u, v, routable_link_id=f"l:{edge}", physical_edge_id=edge,
                       generalized_cost_s=cost, treated_cost_s=treated, travel_time_s=cost,
                       physical_length_m=cost, baseline_available=available)  # fmt: skip
    return graph


EDGES = _edges([
    {"physical_edge_id": e, "name": n}
    for e, n in [("c1", "Calm Lane"), ("c2", "Calm Lane"), ("m1", "Main Street"),
                 ("m2", "Main Street"), ("y1", "Side Street")]
])  # fmt: skip
ORIGINS = pd.DataFrame({"node_id": ["H"], "weight": [10.0], "snap_travel_time_s": [0.0]})


def _labels(result: pd.DataFrame) -> list[str]:
    """Each place of a saved screen in words, as the report words it."""
    return [screens.label(r) for r in result.to_dict("records")]


def test_one_block_alone_saves_nothing_but_the_whole_street_does() -> None:
    result = screens.improvement_screen(
        _graph(), iter(["D"]), ORIGINS, improved=frozenset({"l:m1", "l:m2"}), edges=EDGES,
        mode=Mode.BICYCLE, candidates=10, time_limit_min=None,
    )  # fmt: skip
    best = result.iloc[0]
    assert _labels(result)[0] == "Main Street (2 sections)"
    # Saved as data: the kind of place and its street, not the words.
    assert best.place_kind == "street" and list(best.place_streets) == ["Main Street"]
    assert best.section_count == 2
    # 300 s today, 100 s with both blocks treated: 200 s = 3 1/3 minutes, for 10 people.
    assert best.weighted_generalized_minutes_saved == pytest.approx(10 * 200 / 60)
    assert best.benefiting_weight == 10 and best.treatment == "bike_lane"
    assert screens.treatment_label(best.treatment) == "protected bike lane"
    # Its two blocks are folded into it; alone they save nothing, so neither is named.
    assert not any(label.startswith("Main Street:") for label in _labels(result))
    assert best.best_part_id == "" and best.best_part_kind == ""
    assert screens.best_part_label(best) == "" and math.isnan(best.best_part_minutes_saved)
    assert result["rank"].tolist() == list(range(1, len(result) + 1))
    assert best.geometry.length == pytest.approx(2.0)


def test_a_link_missing_today_can_be_opened() -> None:
    graph = _graph()
    for u, v in (("H", "m"), ("m", "D")):
        graph[u][v]["treated_cost_s"] = 400  # Main Street is not part of this treatment
    graph.add_edge("H", "D", routable_link_id="l:s", physical_edge_id="s", generalized_cost_s=200,
                   treated_cost_s=200, travel_time_s=200, physical_length_m=200,
                   baseline_available=False)  # fmt: skip
    edges = pd.concat([EDGES, _edges([{"physical_edge_id": "s", "name": "Short Cut"}])])
    result = screens.improvement_screen(
        graph, ["D"], ORIGINS, improved=frozenset({"l:s"}), edges=gpd.GeoDataFrame(edges, crs=CRS),
        mode=Mode.PEDESTRIAN, candidates=10, time_limit_min=None,
    )  # fmt: skip
    assert _labels(result) == ["Short Cut: Calm Lane to Main Street"]
    assert list(result.place_streets.iloc[0]) == ["Short Cut", "Calm Lane", "Main Street"]
    assert result.weighted_generalized_minutes_saved.iloc[0] == pytest.approx(10 * 100 / 60)


def _crossing_at_m(u: str, v: str, w: str) -> CostComponents:
    """Riding on through m, from H to D, crosses a busy road: 250 s."""
    return CostComponents(crossing_cost_s=250.0 if (u, v, w) == ("H", "m", "D") else 0.0)


def test_movement_costs_count_in_the_screen() -> None:
    def screen(movements: Transition | None = None) -> gpd.GeoDataFrame:
        return screens.improvement_screen(
            _graph(), ["D"], ORIGINS, improved=frozenset({"l:m1", "l:m2"}), edges=EDGES,
            mode=Mode.BICYCLE, candidates=10, time_limit_min=None, movements=movements,
        )  # fmt: skip

    def small(u: str, v: str, w: str) -> CostComponents:
        return CostComponents(crossing_cost_s=50.0 if (u, v, w) == ("H", "m", "D") else 0.0)

    # On links alone, treating Main Street saves 200 s (300 s by Calm Lane, 100 s by Main).
    assert screen().weighted_generalized_minutes_saved.max() == pytest.approx(10 * 200 / 60)
    # With the crossing at m, treated Main costs 100 + 250 = 350 s, more than Calm
    # Lane's 300 s: nobody would use it, so it is not listed at all.
    assert screen(_crossing_at_m).empty
    # A smaller crossing still leaves a saving, net of it: 300 - (100 + 50) = 150 s.
    assert screen(small).weighted_generalized_minutes_saved.max() == pytest.approx(10 * 150 / 60)


def test_the_movement_screen_graph_adds_movement_costs_to_both_costs() -> None:
    graph = screens.movement_screen_graph(_graph(), _crossing_at_m)
    through = graph[state("H", "m")][state("m", "D")]
    assert through["generalized_cost_s"] == 400 + 250 and through["treated_cost_s"] == 50 + 250
    assert through["physical_edge_id"] == "m2" and through["travel_time_s"] == 400
    to_sink = graph[state("m", "D")][sink("D")]
    assert to_sink["baseline_available"] and to_sink["treated_cost_s"] == 0
    assert "physical_edge_id" not in to_sink


def test_the_time_cap_and_candidate_count_limit_the_screen() -> None:
    args = {"improved": frozenset({"l:m1", "l:m2"}), "edges": EDGES, "mode": Mode.BICYCLE}
    capped = screens.improvement_screen(_graph(), ["D"], ORIGINS, candidates=10,
                                        time_limit_min=4, **args)  # type: ignore[arg-type]  # fmt: skip
    # Today the best route takes 5 minutes, over the cap: nobody counted, nothing saved,
    # so nothing is listed rather than a list of places saving 0.
    assert capped.empty
    one = screens.improvement_screen(_graph(), ["D"], ORIGINS, candidates=1,
                                     time_limit_min=None, **args)  # type: ignore[arg-type]  # fmt: skip
    assert len(one) == 1
    none = screens.improvement_screen(_graph(), ["D"], ORIGINS, candidates=0,
                                      time_limit_min=None, **args)  # type: ignore[arg-type]  # fmt: skip
    assert none.empty and list(none.columns) == screens.SCREEN_COLUMNS
    listed = screens.improvement_screen(_graph(), ["D"], ORIGINS, candidates=10,
                                        time_limit_min=None, **args)  # type: ignore[arg-type]  # fmt: skip
    assert listed.weighted_generalized_minutes_saved.round(1).gt(0).all()
    assert listed["rank"].tolist() == list(range(1, len(listed) + 1))
    nothing = screens.improvement_screen(_graph(), ["D"], ORIGINS, candidates=5, time_limit_min=None,
                                         improved=frozenset(), edges=EDGES, mode=Mode.BICYCLE)  # fmt: skip
    assert nothing.empty


def test_each_place_is_ranked_once_with_its_best_part() -> None:
    table = pd.DataFrame({
        "section_id": ["W1", "S1", "S2", "S3", "S4"],
        "place_kind": ["street", "section", "section", "section", "section"],
        "place_streets": [["Main"], ["Main", "1st", "2nd"], ["Oak", "A", "B"],
                          ["Main", "2nd", "3rd"], ["Elm"]],
        "place_near": [""] * 5,
        "section_count": [3, 0, 0, 0, 0],
        "physical_edge_ids": ["a;b;c", "b", "x", "c", "a;y"],
        "weighted_generalized_minutes_saved": [90.0, 40.0, 30.0, 20.0, 10.0],
    }, index=[7, 3, 5, 1, 2])  # fmt: skip
    folded = screens.fold_overlaps(table)
    assert _labels(folded) == ["Main (3 sections)", "Oak: A to B"]  # Elm shares link a
    assert folded.best_part_id.tolist() == ["S1", ""]
    parts = [screens.best_part_label(r) for r in folded.to_dict("records")]
    assert parts == ["1st to 2nd", ""]  # a part of Main, so named by its cross streets
    assert folded.best_part_minutes_saved.iloc[0] == 40.0
    assert math.isnan(folded.best_part_minutes_saved.iloc[1])


def test_whole_streets_join_named_sections_only() -> None:
    sections = pd.DataFrame(
        {
            "section_id": ["S1", "S2", "S3", "S4", "S5"],
            "name": ["Oak Street", "Oak Street", "unnamed footway", "unnamed footway", "Elm"],
            "place_kind": ["section"] * 5,
            "place_streets": [["Oak Street"]] * 2 + [["unnamed footway"]] * 2 + [["Elm"]],
            "place_near": [""] * 5,
            "section_count": [0] * 5,
            "physical_edge_ids": ["a;b", "c", "d", "e", "f"],
            "edge_count": [2, 1, 1, 1, 1],
            "length_m": [200.0, 100.0, 50.0, 50.0, 80.0],
        }
    )
    streets = screens.whole_streets(sections)
    assert streets.to_dict("records") == [
        {"section_id": "WS1+S2", "name": "Oak Street", "place_kind": "street",
         "place_streets": ["Oak Street"], "place_near": "", "section_count": 2,
         "physical_edge_ids": "a;b;c", "edge_count": 3, "length_m": 300.0}
    ]  # fmt: skip


def test_unnamed_streets_are_labelled_by_road_type() -> None:
    edges = _edges([{"physical_edge_id": "a", "name": None, "highway": "living_street"},
                    {"physical_edge_id": "b", "name": " Oak ", "highway": "residential"},
                    {"physical_edge_id": "c", "name": "", "highway": None}])  # fmt: skip
    assert places.edge_names(edges) == {
        "a": "unnamed living street",
        "b": "Oak",
        "c": "unnamed link",
    }


def test_candidates_come_from_homes_within_the_limit_only() -> None:
    args = {"improved": frozenset({"l:m1", "l:m2"}), "edges": EDGES, "mode": Mode.BICYCLE,
            "candidates": 10}  # fmt: skip
    inside = ORIGINS.assign(within_limit=True)
    found = screens.improvement_screen(_graph(), ["D"], inside, time_limit_min=10, **args)  # type: ignore[arg-type]
    assert "Main Street (2 sections)" in set(_labels(found))
    # A home beyond the limit today proposes no sections: they would save nothing.
    outside = ORIGINS.assign(within_limit=False)
    assert screens.improvement_screen(_graph(), ["D"], outside, time_limit_min=10, **args).empty  # type: ignore[arg-type]
    # Without a limit, everyone who can get there counts.
    free = screens.improvement_screen(_graph(), ["D"], outside, time_limit_min=None, **args)  # type: ignore[arg-type]
    assert "Main Street (2 sections)" in set(_labels(free))


def test_only_homes_within_the_limit_propose_candidates(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []
    real = screens.treated_flows

    def spy(
        graph: nx.DiGraph[str], destinations: list[str], origins: pd.DataFrame, junction: None
    ) -> dict[str, float]:
        seen.append(sorted(origins.node_id))
        return real(graph, destinations, origins, junction)

    monkeypatch.setattr(screens, "treated_flows", spy)
    origins = pd.DataFrame({"node_id": ["H", "m"], "weight": [10.0, 500.0],
                            "snap_travel_time_s": [0.0, 0.0], "within_limit": [True, False]})  # fmt: skip
    args = {"improved": frozenset({"l:m1", "l:m2"}), "edges": EDGES, "mode": Mode.BICYCLE,
            "candidates": 10}  # fmt: skip
    screens.improvement_screen(_graph(), ["D"], origins, time_limit_min=10, **args)  # type: ignore[arg-type]
    screens.improvement_screen(_graph(), ["D"], origins, time_limit_min=None, **args)  # type: ignore[arg-type]
    assert seen == [["H"], ["H", "m"]]


def test_a_junction_treatment_is_ranked_as_one_place() -> None:
    # A signal at m would remove the 250 s crossing there: Main then costs 400 + 400
    # + 13 = 813 s, against 300 s by Calm Lane today, so nobody gains.  With the lane
    # links already cheap (treated_cost_s), it is the crossing alone that matters.
    graph = _graph()
    for edge in ("m1", "m2"):
        u, v = ("H", "m") if edge == "m1" else ("m", "D")
        graph[u][v]["generalized_cost_s"] = graph[u][v]["treated_cost_s"] = 50

    def signal(u: str, v: str, w: str) -> float | None:
        return 13.0 if (u, v, w) == ("H", "m", "D") else None

    search = screens.movement_screen_graph(graph, _crossing_at_m, signal)
    through = search[state("H", "m")][state("m", "D")]
    assert through["generalized_cost_s"] == 50 + 250 and through["treated_cost_s"] == 50 + 13
    assert through["intervention_key"] == "J:m"
    edges = EDGES.assign(u=["H", "x", "H", "m", "m"], v=["x", "D", "m", "D", "y"])
    result = screens.improvement_screen(
        graph, ["D"], ORIGINS, improved=frozenset(), edges=edges, mode=Mode.BICYCLE,
        candidates=5, time_limit_min=None, movements=_crossing_at_m,
        treatment=screens.BIKE_SIGNAL, junction=signal,
    )  # fmt: skip
    assert len(result) == 1
    best = result.iloc[0]
    # Today 300 s (Calm Lane; Main is 350); with the signal Main is 113 s.
    assert best.weighted_generalized_minutes_saved == pytest.approx(10 * (300 - 113) / 60)
    assert best.place_kind == "junction" and _labels(result) == ["Main Street and Side Street"]
    assert screens.treatment_label(best.treatment) == "signal or crossing beacon"
    assert best.geometry.geom_type == "Point"
    # Without a junction cost, a junction-only treatment has nothing to try.
    assert screens.improvement_screen(
        graph, ["D"], ORIGINS, improved=frozenset(), edges=edges, mode=Mode.BICYCLE,
        candidates=5, time_limit_min=None, movements=_crossing_at_m, treatment=screens.BIKE_SIGNAL,
    ).empty  # fmt: skip


def test_a_whole_street_wins_a_tie_with_its_one_useful_section() -> None:
    # Main's first block is cheap already; only the second gains from a lane, so
    # the whole street saves exactly what that block does.  It is listed as the street.
    graph = _graph()
    graph["H"]["m"]["generalized_cost_s"] = graph["H"]["m"]["treated_cost_s"] = 100
    result = screens.improvement_screen(
        graph, iter(["D"]), ORIGINS, improved=frozenset({"l:m1", "l:m2"}), edges=EDGES,
        mode=Mode.BICYCLE, candidates=10, time_limit_min=None,
    )  # fmt: skip
    assert _labels(result)[0] == "Main Street (2 sections)"
    assert "Main Street" not in " ".join(_labels(result)[1:])
    best = result.iloc[0]
    assert best.best_part_kind == "section" and best.best_part_id.startswith("S")
    assert list(best.best_part_streets)[0] == "Main Street"
    assert screens.best_part_label(best) == "Calm Lane to Side Street"
    assert best.best_part_minutes_saved == pytest.approx(best.weighted_generalized_minutes_saved)


def test_crossing_pieces_of_two_ways_are_one_place_and_multipart_edges_are_fine() -> None:
    edges = _edges([
        {"physical_edge_id": "w1-0", "crossed_road": "primary", "crossing_group": "w1-0"},
        {"physical_edge_id": "w2-0", "crossed_road": "primary", "crossing_group": "w1-0"},
        {"physical_edge_id": "w3-1", "crossed_road": "primary", "crossing_group": ""},
        {"physical_edge_id": "main", "name": "Main Street"},
    ])  # fmt: skip
    shapes = list(edges.geometry)
    shapes[3] = MultiLineString([[(3, 0), (4, 0)], [(4, 0), (5, 1)]])
    edges = edges.set_geometry(gpd.GeoSeries(shapes, index=edges.index, crs=CRS))
    found = places.Places(edges)
    assert found.crossing_of["w1-0"] == found.crossing_of["w2-0"] == "w1-0"
    assert found.crossing_of["w3-1"] == "w3"  # no group: the way it is a piece of


def test_one_junction_drawn_as_two_nodes_is_one_place() -> None:
    rows = [  # Main runs j1-j2-mid-j3; Oak crosses at j1, j2 (a divided road) and j3
        ("m1", "Main Street", "j1", "j2", (0, 0), (20, 0)),
        ("m2", "Main Street", "j2", "mid", (20, 0), (250, 0)),
        ("m3", "Main Street", "mid", "j3", (250, 0), (500, 0)),
        ("o1", "Oak", "o", "j1", (0, -100), (0, 0)),
        ("o2", "Oak", "j2", "p", (20, 0), (20, 100)),
        ("o3", "Oak", "j3", "q", (500, 0), (500, 100)),
        ("e1", "Elm", "e", "f", (240, 30), (260, 30)),
    ]
    edges = gpd.GeoDataFrame(
        {"physical_edge_id": [r[0] for r in rows], "name": [r[1] for r in rows],
         "u": [r[2] for r in rows], "v": [r[3] for r in rows]},
        geometry=[LineString([r[4], r[5]]) for r in rows], crs=CRS,
    )  # fmt: skip
    found = places.Places(edges)
    flow = {"J:j1": 5.0, "J:j2": 3.0, "J:j3": 1.0, "J:mid": 2.0, "l:x": 9.0}
    assert places.junction_groups(found, flow) == [
        ("Main Street and Oak", ["J:j1", "J:j2"]),  # 20 m apart: one junction
        ("Main Street near Elm", ["J:mid"]),  # only Main meets here
        ("Main Street and Oak", ["J:j3"]),  # 500 m away: another
    ]


def test_a_node_between_two_others_joins_them_whatever_the_order() -> None:
    rows = [
        ("m1", "Main Street", "a", "b", (0, 0), (50, 0)),
        ("m2", "Main Street", "b", "c", (50, 0), (100, 0)),
    ]
    rows += [
        (f"o{n}", "Oak", n, f"{n}x", (x, 0), (x, 100)) for n, x in (("a", 0), ("b", 50), ("c", 100))
    ]
    edges = gpd.GeoDataFrame(
        {"physical_edge_id": [r[0] for r in rows], "name": [r[1] for r in rows],
         "u": [r[2] for r in rows], "v": [r[3] for r in rows]},
        geometry=[LineString([r[4], r[5]]) for r in rows], crs=CRS,
    )  # fmt: skip
    found = places.Places(edges)
    for flow in ({"J:a": 3.0, "J:c": 2.0, "J:b": 1.0}, {"J:b": 3.0, "J:a": 2.0, "J:c": 1.0}):
        groups = places.junction_groups(found, flow)
        assert len(groups) == 1 and sorted(groups[0][1]) == ["J:a", "J:b", "J:c"]


def test_the_screen_report_says_how_many_people_each_change_helps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from walkbike_routes.report.tables import screen_table

    screen = pd.DataFrame(
        {
            "rank": [2, 1, 1], "place_kind": ["section", "section", "junction"],
            "place_streets": [["Oak", "A", "B"], ["Main Street"], ["1st", "Elm"]],
            "place_near": [""] * 3, "section_count": [0] * 3,
            "treatment": ["bike_lane"] * 2 + ["crosswalk"],
            "geometry": [LineString([(0, 0), (screens.METRES_PER_MILE / 2, 0)])] * 2 + [Point(0, 0)],
            "benefiting_weight": [1.0, 3.0, 0.2], "analyzed_weight": [600.0] * 3,
            "weighted_generalized_minutes_saved": [0.5, 3.6, 0.1],
            "best_part_kind": [""] * 3, "best_part_minutes_saved": [math.nan] * 3,
        }
    )  # fmt: skip
    assert len(screen_table(screen).rows) == 0  # each must help 10 people to be listed
    monkeypatch.setattr(screens, "PRIORITY_PEOPLE", 0.0)
    table = screen_table(screen)
    assert table.header[3:5] == ("People helped", "Share of those counted")
    # Each kind of change by its own rank; a part of one person is not "0".
    assert [row[:5] for row in table.rows] == [
        (
            "protected bike lane",
            "1",
            "Main Street (0.50 mi, 7 min saved per mile)",
            "3",
            "under 1%",
        ),
        (
            "protected bike lane",
            "2",
            "Oak: A to B (0.50 mi, 1 min saved per mile)",
            "1",
            "under 1%",
        ),
        ("marked crosswalk", "1", "1st and Elm", "fewer than 1", "under 1%"),
    ]
    unknown = screen_table(screen.assign(analyzed_weight=math.nan))
    assert {row[4] for row in unknown.rows} == {"–"}
    assert len(screen_table(screen, 1).rows) == 2  # the best one of each kind
    assert "Households helped" in screen_table(screen, unit="households").header
    assert "Weighted trips helped" in screen_table(screen, is_decayed=True).header


def test_the_map_names_a_barriers_street_alone_with_its_section_and_miles(tmp_path: Path) -> None:
    from pyproj import Transformer

    from walkbike_routes.report.map import _screen

    path = tmp_path / "screen.parquet"
    gpd.GeoDataFrame(
        {
            "rank": [1], "section_id": ["W:7"], "place_kind": ["street"], "place_streets": [["Oak"]],
            "place_near": [""], "section_count": [3], "treatment": ["sidewalk"], "miles": [1.234],
            "minutes_per_mile": [81.0], "benefiting_weight": [50.0], "analyzed_weight": [600.0],
            "weighted_generalized_minutes_saved": [100.04],
        },
        geometry=[LineString([(500000, 4100000), (501986, 4100000)])], crs="EPSG:26910",
    ).to_parquet(path)  # fmt: skip
    to_degrees = Transformer.from_crs("EPSG:26910", "EPSG:4326", always_xy=True)
    (row,) = _screen(tmp_path, path, to_degrees, lambda p: True)
    assert (row["id"], row["label"], row["miles"], row["per_mile"]) == ("W:7", "Oak", 1.23, 81)
    assert row["minutes"] == 100.04  # whole, so that the page can sort near ties
    assert row["helps"] == []  # one destination's own map names none


def test_the_map_prints_a_part_of_one_person_helped_as_the_report_does(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pyproj import Transformer

    from walkbike_routes.report.map import _screen

    path = tmp_path / "screen.parquet"
    gpd.GeoDataFrame(
        {
            "rank": [1], "place_kind": ["junction"], "place_streets": [["1st", "Elm"]],
            "place_near": [""], "section_count": [0], "treatment": ["crosswalk"],
            "benefiting_weight": [0.2], "analyzed_weight": [600.0],
            "weighted_generalized_minutes_saved": [0.1],
        },
        geometry=[Point(500000, 4100000)], crs="EPSG:26910",
    ).to_parquet(path)  # fmt: skip
    to_degrees = Transformer.from_crs("EPSG:26910", "EPSG:4326", always_xy=True)
    assert _screen(tmp_path, path, to_degrees, lambda p: True) == []  # it must help 10 people
    monkeypatch.setattr(screens, "PRIORITY_PEOPLE", 0.0)
    (row,) = _screen(tmp_path, path, to_degrees, lambda p: True)
    assert row["helped_text"] == "fewer than 1" and row["counted_text"] == "600"
    assert row["label"] == "1st and Elm" and row["treatment"] == "marked crosswalk"


def test_the_map_works_its_shares_from_unrounded_weights() -> None:
    from walkbike_routes.report.map import _finite, _share

    assert _share(0.06, 0.14) == 43  # not 100, as 0.1 of 0.1 would give
    assert _share(3, 600) == 0.5
    assert _share(1, 0) is None and _share(1, math.nan) is None
    assert _finite(math.nan, 1) is None and _finite(None, 1) is None


def test_priorities_cut_each_kind_at_a_share_of_its_best() -> None:
    from walkbike_routes.analysis.screens import priorities

    saved = {"sidewalk": [55.8, 21.7, 3.5, 3.0, 0.1], "signal": [5.2, 4.0, 3.0, 2.0, 1.0, 0.9, 0.2]}
    screen = pd.DataFrame(
        [
            {
                "treatment": kind,
                "rank": i + 1,
                "weighted_generalized_minutes_saved": m,
                "benefiting_weight": 10.0,
                "geometry": LineString([(0, 0), (100, 0)]),
            }
            for kind, values in saved.items()
            for i, m in enumerate(values)
        ]
    )
    kept = priorities(screen)
    # Sidewalks: 10% of 55.8 is 5.58, so two. Signals are cut against their own
    # best (5.2), not the sidewalks', so a cheap kind is not crowded out: six pass, five shown.
    assert kept.groupby("treatment", sort=False).size().to_dict() == {"sidewalk": 2, "signal": 5}
    assert list(kept.treatment.unique()) == ["sidewalk", "signal"]  # kinds keep their order
    assert priorities(screen.iloc[:0]).empty


def test_priorities_keep_a_place_at_exactly_the_share() -> None:
    # SP1: 0.1 * 3.0 is 0.30000000000000004, which dropped a place saving 0.3.
    from walkbike_routes.analysis.screens import priorities

    screen = pd.DataFrame(
        {
            "treatment": ["signal"] * 3,
            "rank": [1, 2, 3],
            "weighted_generalized_minutes_saved": [3.0, 0.3, 0.29],
            "benefiting_weight": [10.0] * 3,
        }
    )
    assert priorities(screen)["rank"].tolist() == [1, 2]  # at the share kept, below it cut


def _kinds(rows: Sequence[tuple[str, float, float, object]]) -> pd.DataFrame:
    """A made-up screen: (treatment, minutes saved, people helped, geometry) rows."""
    return pd.DataFrame(
        [{"treatment": t, "rank": i + 1, "weighted_generalized_minutes_saved": m,
          "benefiting_weight": w, "geometry": g} for i, (t, m, w, g) in enumerate(rows)]
    )  # fmt: skip


def _road(metres: float, y: float = 0.0) -> LineString:
    return LineString([(0, y), (metres, y)])


def test_every_kind_of_change_must_help_ten_people() -> None:
    rows = [(kind, 5.0, people, _road(500)) for kind in screens.TREATMENT_WORDS
            for people in (10.0, 9.9)]  # fmt: skip
    kept = screens.priorities(_kinds(rows))
    assert {"signal", "crosswalk", "sidewalk", "bike_lane"} == set(kept.treatment)
    assert kept.benefiting_weight.tolist() == [10.0] * 4


def test_sidewalks_and_bike_lanes_are_ordered_by_minutes_saved_per_mile() -> None:
    mile = screens.METRES_PER_MILE
    for kind in ("sidewalk", "bike_lane"):
        kept = screens.priorities(_kinds([
            (kind, 100.0, 20.0, _road(2 * mile)),  # 50 a mile
            (kind, 60.0, 20.0, _road(mile / 2)),  # 120 a mile
            (kind, 20.0, 20.0, _road(mile / 10)),  # counted as a quarter mile: 80, not 200
        ]))  # fmt: skip
        assert kept.weighted_generalized_minutes_saved.tolist() == [60.0, 20.0, 100.0]
        assert kept["rank"].tolist() == [1, 2, 3]
        assert kept.minutes_per_mile.tolist() == pytest.approx([120.0, 80.0, 50.0])
        assert kept.miles.tolist() == pytest.approx([0.5, 0.1, 2.0])
    signals = screens.priorities(_kinds([("signal", 9.0, 20.0, _road(10)),
                                         ("signal", 8.0, 20.0, _road(1))]))  # fmt: skip
    assert signals["rank"].tolist() == [1, 2] and signals.miles.isna().all()
    assert screens.length_words(kept.iloc[0].to_dict()) == "0.50 mi, 120 min saved per mile"
    assert screens.length_words(signals.iloc[0].to_dict()) == ""


def test_the_two_sides_of_a_divided_road_are_measured_once() -> None:
    mile = screens.METRES_PER_MILE
    both = MultiLineString([_road(mile), _road(mile, 20.0)])
    assert screens.street_miles(both) == pytest.approx(1.0, abs=0.01)
    apart = MultiLineString([_road(mile), _road(mile, 200.0)])
    assert screens.street_miles(apart) == pytest.approx(2.0)
    onward = MultiLineString([_road(mile), LineString([(mile, 0), (2 * mile, 0)])])
    assert screens.street_miles(onward) == pytest.approx(2.0)


def test_only_one_way_streets_are_sides_of_a_divided_road() -> None:
    def metres(shape: MultiLineString, oneway: MultiLineString) -> float:
        return screens.street_miles(shape, oneway) * screens.METRES_PER_MILE

    # A two-way street that turns back beside itself counts in full, with its bend or without.
    out, bend = _road(500), LineString([(500, 0), (500, 20)])
    back = LineString([(500, 20), (0, 20)])
    none = MultiLineString()
    assert metres(MultiLineString([out, bend, back]), none) == pytest.approx(1020)
    assert metres(MultiLineString([out, back]), none) == pytest.approx(1000)
    # The two sides of a road count once, though they part at one node.
    east = LineString([(0, 0), (50, -10), (550, -10)])
    west = LineString([(550, 10), (50, 10), (0, 0)])
    sides = MultiLineString([east, west])
    assert metres(sides, sides) == pytest.approx(550, abs=45)
    # So does a street that is divided for part of its length.
    lead = LineString([(-300, 0), (0, 0)])
    assert metres(MultiLineString([lead, east, west]), sides) == pytest.approx(850, abs=45)


def test_the_screen_saves_which_streets_are_one_way() -> None:
    def listed(oneway: str) -> gpd.GeoDataFrame:
        return screens.improvement_screen(
            _graph(), ["D"], ORIGINS, improved=frozenset({"l:m1", "l:m2"}), edges=EDGES.assign(oneway=oneway),
            mode=Mode.BICYCLE, candidates=5, time_limit_min=None,
        )  # fmt: skip

    one, two = listed("yes"), listed("no")
    assert len(one) and [wkb.loads(s).length for s in one.oneway_streets] == [
        g.length for g in one.geometry
    ]
    assert all(wkb.loads(s).is_empty for s in two.oneway_streets)
    # Joined over several destinations, a whole street keeps both parts' one-way streets.
    joined = screens.combined({"a": one, "b": one})
    assert wkb.loads(joined.oneway_streets[0]).length == one.geometry[0].length


def test_each_kind_of_saved_place_is_worded_from_its_data() -> None:
    assert screens.place_label("section", ["Oak", "A", "B"], "", 0) == "Oak: A to B"
    assert screens.place_label("section", ["Oak", "A"], "", 0) == "Oak near A"
    assert screens.place_label("street", ["Oak"], "", 3) == "Oak (3 sections)"
    assert screens.place_label("crossing", ["Oak"], "Elm", 0) == "Crossing of Oak near Elm"
    assert screens.place_label("crossing", [], "", 0) == "Crossing"
    assert screens.place_label("junction", ["A", "B", "C"], "", 0) == "A, B and C"
    assert screens.place_label("junction", ["Oak"], "Elm", 0) == "Oak near Elm"
    assert screens.place_label("junction", [], "Elm", 0) == "Junction near Elm"
    # A name holding ";" stays whole: names are saved as a list, not joined.
    assert screens.place_label("street", ["Oak;Elm"], "", 2) == "Oak;Elm (2 sections)"
    with pytest.raises(ValueError, match="unknown kind of place"):
        screens.place_label("bridge", ["Oak"], "", 0)
    assert {screens.treatment_label(t.key) for m in Mode if m in screens.TREATMENTS
            for t in screens.treatments(m)} == set(screens.TREATMENT_WORDS.values())  # fmt: skip


def _listing(rows: list[tuple[str, str, float, float]]) -> pd.DataFrame:
    """A saved screen: (treatment, section, minutes saved, people helped) rows."""
    return pd.DataFrame(
        [
            {"treatment": t, "section_id": s, "rank": i + 1, "place_kind": "crossing",
             "place_streets": [s], "place_near": "", "section_count": 1,
             "weighted_generalized_minutes_saved": m, "benefiting_weight": w,
             "analyzed_weight": 100.0, "best_part_minutes_saved": 1.0,
             "best_part_id": "S0001", "best_part_kind": "street", "best_part_streets": ["A"], "best_part_near": "",
             "best_part_section_count": 1}
            for i, (t, s, m, w) in enumerate(rows)
        ]
    )  # fmt: skip


def test_a_change_listed_for_several_destinations_adds_up() -> None:
    from walkbike_routes.analysis.screens import combined

    both = combined({
        "north": _listing([("signal", "N1", 10.0, 4.0), ("signal", "N2", 6.0, 2.0)]),
        "south": _listing([("signal", "N1", 5.0, 3.0), ("sidewalk", "S9", 7.0, 1.0)]),
        "empty": _listing([]),
    })  # fmt: skip
    signals = both[both.treatment.eq("signal")]
    # N1 helps both: 10 + 5 minutes, 4 + 3 people, ranked first; N2 only the north.
    assert signals.section_id.tolist() == ["N1", "N2"]
    assert signals["rank"].tolist() == [1, 2]
    first = signals.iloc[0]
    assert first.weighted_generalized_minutes_saved == 15.0
    assert first.benefiting_weight == 7.0
    assert first.by_destination == [("north", 10.0), ("south", 5.0)]
    # No single "counted" total or best part spans destinations.
    assert pd.isna(first.analyzed_weight) and pd.isna(first.best_part_minutes_saved)
    assert first.best_part_id == "" and first.best_part_kind == ""  # review BC-2
    assert first.best_part_streets == [] and first.best_part_near == ""
    assert first.best_part_section_count == 0
    # Ranks run within each treatment.
    assert both[both.treatment.eq("sidewalk")]["rank"].tolist() == [1]


def test_combining_no_screens_gives_an_empty_table() -> None:
    from walkbike_routes.analysis.screens import combined

    assert combined({}).empty
    assert combined({"a": _listing([])}).empty


def test_the_report_lists_combined_barriers_with_each_destinations_minutes() -> None:
    from shapely.geometry import Point

    from walkbike_routes.analysis.screens import combined
    from walkbike_routes.report.tables import screen_table

    def placed(rows: list[tuple[str, str, float, float]]) -> gpd.GeoDataFrame:
        frame = _listing(rows)
        return gpd.GeoDataFrame(frame, geometry=[Point(i, 0) for i in range(len(frame))], crs=32610)

    both = combined({
        "north": placed([("signal", "N1", 10.0, 8.0)]),
        "south": placed([("signal", "N1", 5.0, 3.0)]),
    })  # fmt: skip
    table = screen_table(both, labels={"north": "North School", "south": "South School"})
    assert "Saved for each destination" in table.header
    assert "Share of those counted" not in table.header
    (row,) = table.rows
    assert row[4] == "North School 10.0 min, South School 5.0 min"
    assert row[5] == "15.0" and row[3] == "11"


def test_one_street_cut_differently_for_each_destination_is_one_row() -> None:
    from walkbike_routes.analysis.screens import combined

    def listing(sid: str, kind: str, edges: str, x: float, minutes: float) -> gpd.GeoDataFrame:
        table = _listing([("sidewalk", sid, minutes, 1.0)])
        table["place_kind"] = kind
        table["place_streets"] = [["Main"]]
        table["section_count"] = len(sid.split("+"))
        table["physical_edge_ids"] = [edges]
        shape = LineString([(x, 0), (x + 100, 0)])
        return gpd.GeoDataFrame(table, geometry=[shape], crs=26910)

    both = combined({
        "north": listing("WS1+S2", "street", "a;b", 0, 10.0),
        "south": listing("WS2+S3", "street", "b;c", 100, 5.0),
        "west": pd.concat([
            listing("S4", "section", "d", 200, 2.0), listing("S5", "section", "f", 400, 1.5),
        ]),
        "east": listing("N7", "crossing", "e", 300, 1.0),
    })  # fmt: skip
    assert len(both) == 2  # the street once; the crossing on it stays its own row
    street = both.iloc[0]
    # The west's two pieces count once, at the better one's minutes.
    assert street.weighted_generalized_minutes_saved == 17.0
    assert street.benefiting_weight == 3.0
    assert street.by_destination == [("north", 10.0), ("south", 5.0), ("west", 2.0)]
    assert street.physical_edge_ids == "a;b;c;d;f"
    assert street.section_count == 5 and street.place_kind == "street"
    assert street.geometry.length == pytest.approx(400) and street.length_m == pytest.approx(400)
    assert both.iloc[1].section_id == "N7"


def test_people_helped_are_those_who_save_half_a_minute() -> None:
    rows = _kinds([("sidewalk", 50.0, 60.0, _road(1)), ("sidewalk", 40.0, 30.0, _road(1))])
    # Most of the first sidewalk's 60 people save only seconds.
    kept = screens.priorities(rows.assign(helped_0p5_min=[9.0, 12.0]))
    assert kept.helped_0p5_min.tolist() == [12.0] and kept["rank"].tolist() == [1]
    assert screens.helped(kept.iloc[0].to_dict()) == 12.0
    # A run saved without the figure counts everyone helped at all.
    assert len(screens.priorities(rows)) == 2 and screens.helped(rows.iloc[0].to_dict()) == 60.0
    assert screens.helped(rows.assign(helped_0p5_min=math.nan).iloc[0].to_dict()) == 60.0


def test_the_screen_saves_the_people_helped_by_the_minimum(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def main_street() -> pd.DataFrame:
        return screens.improvement_screen(
            _graph(), ["D"], ORIGINS, improved=frozenset({"l:m1", "l:m2"}), edges=EDGES,
            mode=Mode.BICYCLE, candidates=5, time_limit_min=None,
        ).head(1)  # fmt: skip

    # Both blocks treated save each of the 10 people 3 1/3 minutes.
    assert main_street().helped_0p5_min.tolist() == [10.0]
    monkeypatch.setattr(screens, "HELPED_COLUMNS", {0.25: "helped_0p25_min", 3.5: "helped_0p5_min"})
    monkeypatch.setattr(screens, "SAVED_MINUTES", (0.25, 3.5))
    few = main_street()
    assert few.helped_0p5_min.tolist() == [0.0] and few.benefiting_weight.tolist() == [10.0]
    assert few.weighted_generalized_minutes_saved.tolist() == pytest.approx([10 * 200 / 60])
    # Added up over destinations as the minutes are; an older run counts everyone.
    joined = screens.combined(
        {"a": few, "b": few, "c": few.drop(columns=[*screens.HELPED_COLUMNS.values()])}
    )
    assert joined.helped_0p5_min.tolist() == [10.0] and joined.benefiting_weight.tolist() == [30.0]


def test_all_but_sidewalks_help_at_a_quarter_minute_and_ten_split_people_are_ten() -> None:
    rows = _kinds(
        [(k, 5.0, 40.0, _road(500)) for k in ("crosswalk", "signal", "bike_lane", "sidewalk")]
    )
    rows = rows.assign(helped_0p25_min=20.0, helped_0p5_min=[4.0, 4.0, 4.0, sum([0.1] * 100)])
    assert screens.people_helped(rows).tolist()[:3] == [20.0, 20.0, 20.0]
    assert set(screens.priorities(rows).treatment) == {
        "crosswalk",
        "signal",
        "bike_lane",
        "sidewalk",
    }
    # As a crossing's minimum compares them: just under ten is not ten.
    under = screens.priorities(rows.assign(helped_0p5_min=9.999999995))
    assert set(under.treatment) == {"crosswalk", "signal", "bike_lane"}


def test_a_signal_on_a_middling_road_can_pass_its_minimum_in_the_adult_model() -> None:
    # The most a signal saves a rider who crosses 10,000-20,000 vehicles a day.
    preset = presets.load("bike", "broach-2011").parameters
    terms = preset["coefficients"]
    crossing = terms["unsignalised_cross_10_20k_per_mi"] - terms["signals_per_mi"]
    minutes = crossing / terms["ln_distance"] / preset["speed_mph"] * 60
    assert minutes == pytest.approx(23 / 60, abs=0.01)
    assert screens.HELPED_MINUTES_BY_KIND["signal"] < minutes < screens.HELPED_MINUTES


def test_a_crosswalk_junction_with_two_crossings_can_pass_either_minimum() -> None:
    # Marking the crossings at m saves 21 s to those who cross one road there, as in the
    # adult walking model, and 42 s to those who cross two.
    graph: nx.DiGraph[str] = nx.DiGraph()
    for edge, u, v in [("h", "H", "m"), ("k", "K", "m"), ("d", "m", "D")]:
        graph.add_edge(u, v, routable_link_id=f"l:{edge}", physical_edge_id=edge,
                       generalized_cost_s=100, treated_cost_s=100, travel_time_s=100,
                       physical_length_m=100, baseline_available=True)  # fmt: skip
    seconds = {("H", "m", "D"): 21.0, ("K", "m", "D"): 42.0}
    result = screens.improvement_screen(
        graph, ["D"],
        pd.DataFrame({"node_id": ["H", "K"], "weight": [30.0, 12.0], "snap_travel_time_s": 0.0}),
        improved=frozenset(),
        edges=_edges([{"physical_edge_id": e, "name": n, "u": u, "v": v} for e, n, u, v in
                      [("h", "Elm", "H", "m"), ("k", "Oak", "K", "m"), ("d", "Main", "m", "D")]]),
        mode=Mode.PEDESTRIAN, candidates=5, time_limit_min=None, treatment=screens.CROSSWALK,
        movements=lambda *t: CostComponents(crossing_cost_s=seconds.get(t, 0.0)),
        junction=lambda *t: 0.0 if t in seconds else None,
    )  # fmt: skip
    assert len(result) == 1
    row = result.iloc[0]
    assert (row.helped_0p25_min, row.helped_0p5_min) == (42.0, 12.0)
    assert screens.helped(row.to_dict()) == 42.0
    assert row.weighted_generalized_minutes_saved == pytest.approx((30 * 21 + 12 * 42) / 60)


def test_the_words_match_the_minimum_for_each_kind() -> None:
    # Change text.LOWER_BAR, map.html and the docs along with these.
    assert screens.HELPED_MINUTES == 0.5
    assert screens.HELPED_MINUTES_BY_KIND == {
        "signal": 0.25, "crosswalk": 0.25, "bike_lane": 0.25
    }  # fmt: skip
    assert {screens.HELPED_MINUTES, *screens.HELPED_MINUTES_BY_KIND.values()} <= set(
        screens.SAVED_MINUTES
    )


def test_the_helped_heading_explains_a_run_saved_without_the_figure() -> None:
    (tip,) = text.tips(("People helped",), "People")
    assert text.LOWER_BAR in tip and tip.endswith(text.OLDER_RUN)
