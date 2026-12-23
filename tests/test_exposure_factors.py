"""Risk factors as data: their words, the column that keeps them, and joining by them."""

from __future__ import annotations

import itertools
import math
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest

from tests.test_exposure import _edges, _nodes, _shares
from walkbike_routes.analysis import exposure, exposure_crossings, exposure_streets
from walkbike_routes.analysis.exposure_factors import (
    BIKE_LTS,
    CROSSING_BAND,
    CROSSING_ROAD,
    DROP_OFF,
    FAST,
    NO_SIDEWALK,
    PLAIN,
    SIGNAL,
    UNMARKED,
    WIDE,
    Wording,
    factor,
    factors_from_json,
    factors_json,
    factors_text,
    reasons,
    traffic_words,
    wording,
)
from walkbike_routes.analysis.exposure_rules import RiskPoints, signal_words, tidy


@pytest.mark.parametrize(
    ("factors", "words"),
    [
        (
            [factor(BIKE_LTS, 3, level=3), factor(DROP_OFF, 1, share=0.1)],
            "high traffic stress for cycling (level 3 of 4: suits confident adults) (+3); among the "
            "busiest 10% of streets for car trips to the destination (such as school drop-off) (+1)",
        ),
        ([factor(BIKE_LTS, 1, level=2)],
         "some traffic stress for cycling (level 2 of 4: suits most adults) (+1)"),
        ([factor(BIKE_LTS, 5, level=4)],
         "very high traffic stress for cycling (level 4 of 4: suits only the most confident "
         "adults) (+5)"),
        # A study may give level 1 points; it too says who it suits (PRN-1).
        ([factor(BIKE_LTS, 3, level=1)],
         "low traffic stress for cycling (level 1 of 4: suits children) (+3)"),
        ([factor(BIKE_LTS, 2, level=5)], "traffic stress 5 (+2)"),
        (
            [factor(NO_SIDEWALK, 4, band=2, counted=False), factor(FAST, 1, mph=35.0)],
            "no sidewalk recorded on the map (check on site), on a street with 10,000 to 20,000 "
            "vehicles a day (estimated from the road type) (+4); 35 mph or faster (+1)",
        ),
        (
            [factor(NO_SIDEWALK, 4, band=4, counted=True), factor(DROP_OFF, 1, share=0.5)],
            "no sidewalk recorded on the map (check on site), on a street with 30,000 or more "
            "vehicles a day (+4); among the busiest 50% of streets for car trips to the destination (such as school drop-off) (+1)",
        ),
        (
            [factor(CROSSING_ROAD, road="East Main Street / West Main Street"),
             factor(CROSSING_BAND, 3, band=3, counted=True), factor(WIDE, 1, lanes=4.0),
             factor(UNMARKED, 1), factor(SIGNAL, factor=0.25)],
            "crossing East Main Street / West Main Street: 20,000 to 30,000 vehicles a day (+3); "
            "4 or more lanes to cross (+1); no marked crosswalk on the map (+1); "
            "has a signal (points cut to a quarter)",
        ),
        (
            [factor(CROSSING_BAND, 1, band=1, counted=True), factor(UNMARKED, 1, unknown=True)],
            "5,000 to 10,000 vehicles a day (+1); no crosswalk recorded on the map (check on site) (+1)",
        ),
        (
            [factor(CROSSING_BAND, 2, band=2, counted=False), factor(FAST, 1, mph=30.0),
             factor(SIGNAL, factor=0.5)],
            "10,000 to 20,000 vehicles a day (estimated from the road type) (+2); "
            "30 mph or faster (+1); has a signal (points cut in half)",
        ),
        (
            [factor(CROSSING_BAND, 0.1, band=1, counted=True), factor(FAST, 0.7, mph=35.0)],
            "5,000 to 10,000 vehicles a day (+0.1); 35 mph or faster (+0.7)",
        ),
        ([], ""),
    ],
)  # fmt: skip
def test_the_words_are_the_sentences_the_lists_print(factors: list, words: str) -> None:
    assert factors_text(factors) == words


def _old_crossing_text(
    band: int,
    speed: float,
    lanes: float,
    mode: str,
    unmarked: bool,
    signal: bool,
    counted: bool,
    points: RiskPoints,
) -> tuple[float, str]:
    """The crossing words as they were made before factors were data (origin/main)."""
    band = min(max(band, 0), 4)
    parts = [(traffic_words(band, counted), float(points.crossing_band[band]))]
    if speed >= points.fast_mph:
        parts.append((f"{points.fast_mph:.12g} mph or faster", points.fast))
    if lanes >= points.wide_lanes:
        parts.append((f"{points.wide_lanes:.12g} or more lanes to cross", points.wide))
    if mode == "walk" and unmarked and band >= 1:
        parts.append(("no marked crosswalk on the map", points.unmarked))
    kept = [(n, p) for n, p in parts if p]
    total, text = tidy(sum(p for _, p in kept)), "; ".join(f"{n} (+{p:.12g})" for n, p in kept)
    if signal and total:
        total = tidy(total * points.signal_factor)
        text += f"; has a signal ({signal_words(points.signal_factor)})"
    return total, text  # fmt: skip


@pytest.mark.parametrize(
    "points",
    [RiskPoints(), RiskPoints(fast_mph=30, signal_factor=0.5, unmarked=0, wide_lanes=6),
     RiskPoints(crossing_band={0: 0, 1: 0.1, 2: 2, 3: 3, 4: 4}, fast=0.7, signal_factor=0.3)],
)  # fmt: skip
def test_every_crossing_reads_as_it_did(points: RiskPoints) -> None:
    for band, speed, lanes, mode, unmarked, signal, counted in itertools.product(
        range(-1, 6), (math.nan, 25.0, 30.0, 45.0), (math.nan, 2.0, 4.0, 6.0), ("walk", "bike"),
        (False, True), (False, True), (False, True),
    ):  # fmt: skip
        total, factors = exposure_crossings._crossing_points(
            band, speed, lanes, mode=mode, unmarked=unmarked, signal=signal, counted=counted,
            points=points,
        )  # fmt: skip
        assert (total, factors_text(factors)) == _old_crossing_text(
            band, speed, lanes, mode, unmarked, signal, counted, points
        )


def test_street_risk_keeps_its_factors_and_their_words() -> None:
    risk = exposure.street_risk(_edges(), "bike", pd.Series({"mw": 9.0, "me": 1.0}))
    assert risk.risk_factors["mw"] == (
        "high traffic stress for cycling (level 3 of 4: suits confident adults) (+3); among the "
        "busiest 10% of streets for car trips to the destination (such as school drop-off) (+1)"
    )
    assert risk.factors["mw"] == (factor(BIKE_LTS, 3, level=3), factor(DROP_OFF, 1, share=0.1))
    assert risk.factors["on"] == ()  # a low-stress street adds no points, so no reason
    assert all(factors_text(f) == t for f, t in zip(risk.factors, risk.risk_factors, strict=True))


def test_the_factors_column_comes_back_from_parquet(tmp_path: Path) -> None:
    edges = _edges(mw={"speed_mph": 40.0, "pedestrian_status": "unknown"})
    shares = _shares(("os;on", 2.0), ("mw;on", 3.0), ("mw;me", 7.0))
    flow = pd.Series({"mw": 10.0, "me": 7.0, "on": 5.0, "os": 2.0})
    streets, crossings = exposure.exposure(edges, _nodes("signal"), flow, shares, "walk")
    for name, table in {"streets": streets, "crossings": crossings}.items():
        assert len(table) and "factors" in table.columns
        table.to_parquet(tmp_path / f"{name}.parquet")
        back = gpd.read_parquet(tmp_path / f"{name}.parquet")
        for text, words, total in zip(back.factors, back.risk_factors, back.risk_points,
                                      strict=True):  # fmt: skip
            factors = factors_from_json(text)
            assert factors and factors_json(factors) == text
            assert factors_text(factors) == words
            if not any(f.code == SIGNAL for f in factors):
                assert tidy(sum(f.points for f in factors)) == total
    codes = [f.code for f in factors_from_json(crossings.factors.iloc[0])]
    assert codes[0] == CROSSING_ROAD and SIGNAL in codes


def _risk(**links: tuple) -> pd.DataFrame:
    """A made-up risk table: each link's factors, with words that may not match them."""
    return pd.DataFrame(
        {
            "risk_points": [tidy(sum(f.points for f in fs)) for fs, _ in links.values()],
            "risk_factors": [words for _, words in links.values()],
            "factors": [fs for fs, _ in links.values()],
        },
        index=list(links),
    )


def test_street_sections_join_by_their_factors_not_their_words() -> None:
    edges = _edges()
    flow = pd.Series({"mw": 10.0, "me": 4.0})
    stress = (factor(BIKE_LTS, 3, level=3),)
    # The same name and factors join, even worded differently.
    same = _risk(mw=(stress, "one way to say it"), me=(stress, "another"))
    assert len(exposure.exposed_streets(edges, flow, same, counted=30)) == 1
    # The same name and total, but other factors, do not, even worded alike.
    other = (factor(NO_SIDEWALK, 2, band=1, counted=True), factor(FAST, 1, mph=35.0))
    differ = _risk(mw=(stress, "the same words"), me=(other, "the same words"))
    streets = exposure.exposed_streets(edges, flow, differ, counted=30)
    assert len(streets) == 2 and set(streets.risk_points) == {3.0}
    assert {tuple(f.code for f in factors_from_json(t)) for t in streets.factors} == {
        (BIKE_LTS,),
        (NO_SIDEWALK, FAST),
    }
    # A setting in a factor's words counts: the same code at another share is another reason.
    drop = (factor(BIKE_LTS, 2, level=3), factor(DROP_OFF, 1, share=0.1))
    drop_half = (factor(BIKE_LTS, 2, level=3), factor(DROP_OFF, 1, share=0.5))
    shares = _risk(mw=(drop, "x"), me=(drop_half, "x"))
    assert len(exposure.exposed_streets(edges, flow, shares, counted=30)) == 2


def test_the_street_risk_cache_holds_one_table_per_mode() -> None:
    """Each destination's own drop-off streets make a new table; only the latest is kept."""
    edges = _edges()
    for flow in ({"mw": 9.0, "me": 1.0}, {"mw": 1.0, "me": 9.0}, {"mw": 5.0}):
        for mode in ("walk", "bike"):
            exposure.street_risk(edges, mode, pd.Series(flow))
    held = exposure_streets._RISKS
    assert held is not None and sorted(held[2]) == ["bike", "walk"]


def test_a_saved_place_reads_in_the_current_words() -> None:
    """A run scored before a change of wording prints the new words (bsc#227)."""
    kept = (factor(BIKE_LTS, 4, level=4), factor(DROP_OFF, 1, share=0.1))
    old = "very high traffic stress for cycling (level 4 of 4) (+4); ... (drop-off) (+1)"
    assert reasons({"risk_factors": old, "factors": factors_json(kept)}, PLAIN) == factors_text(
        kept
    )
    assert "(drop-off)" not in factors_text(kept) and "suits only" in factors_text(kept)
    # A run saved before the factors column keeps its words.
    assert reasons({"risk_factors": old}, PLAIN) == old
    assert reasons({"risk_factors": old, "factors": math.nan}, PLAIN) == old


def test_a_study_s_own_sidewalks_and_schools_change_its_words() -> None:
    kept = (factor(NO_SIDEWALK, 4, band=4, counted=True), factor(DROP_OFF, 1, share=0.1))
    street = "on a street with 30,000 or more vehicles a day (+4); "
    on_map = f"no sidewalk recorded on the map (check on site), {street}"
    own = f"no sidewalk on record (check on site), {street}"
    any_trip = (
        "among the busiest 10% of streets for car trips to the destination "
        "(such as school drop-off) (+1)"
    )
    school = "in the top 10% of streets for school drop-off traffic (+1)"
    row = {"factors": factors_json(kept), "risk_factors": "not read"}
    assert reasons(row, PLAIN) == on_map + any_trip
    assert reasons(row, Wording(own_sidewalks=True)) == own + any_trip
    assert reasons(row, Wording(schools=True)) == on_map + school
    assert reasons(row, Wording(own_sidewalks=True, schools=True)) == own + school


@pytest.mark.parametrize(
    ("layers", "categories", "said"),
    [
        ([], ["school", "school"], Wording(schools=True)),
        ([], ["school", "station"], PLAIN),
        ([], ["school", None], PLAIN),
        ([], [], PLAIN),
        (["signals"], ["station"], PLAIN),
        (["signals", "sidewalks"], ["station"], Wording(own_sidewalks=True)),
    ],
)
def test_the_wording_comes_from_the_run_s_manifest(
    layers: list[str], categories: list[str | None], said: Wording
) -> None:
    manifest = {
        "local_layers": [{"kind": kind, "name": "Made up"} for kind in layers],
        "settings": {"destinations": [{"id": "a", "category": c} for c in categories]},
    }
    assert wording(manifest) == said
    assert wording({"settings": {"destinations": []}}) == PLAIN
