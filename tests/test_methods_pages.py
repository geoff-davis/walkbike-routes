"""The plain-language methods pages (docs/methods/): shipped copies, format, and their numbers.

The pages quote figures that come from the code: the default traffic danger points and
priority rule, and worked examples costed with the shipped route models and
distance-decay curve.  Each figure is worked out again here from the code and
looked for in the page, so a change to a default or a preset that makes a page
wrong fails a test.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from walkbike_routes.analysis.exposure_rules import FixFirst, RiskPoints
from walkbike_routes.choice.path_size import (
    Alternative,
    ChoiceSettings,
    bound_to_best,
    path_size_probabilities,
)
from walkbike_routes.costs import presets
from walkbike_routes.demand import decay
from walkbike_routes.network.broach_walk import WalkBroachProfile, link_share
from walkbike_routes.report.site_export import METHODS_PAGES, methods_page

DOCS = Path(__file__).resolve().parents[1] / "docs" / "methods"


def _page(name: str) -> str:
    return (DOCS / f"{name}.md").read_text(encoding="utf-8")


def _one(value: float) -> str:
    """A figure as the pages print it: one decimal place."""
    return f"{value:.1f}"


def _pct(share: float) -> str:
    return f"{round(share * 100)}%"


# The shipped copies and the format a site needs.


@pytest.mark.parametrize("key", METHODS_PAGES)
def test_the_shipped_methods_pages_match_the_docs(key: str) -> None:
    # To refresh: cp docs/methods/*.md src/walkbike_routes/report/methods/
    assert methods_page(key) == _page(key), f"refresh src/walkbike_routes/report/methods/{key}.md"


def test_every_methods_page_is_shipped() -> None:
    assert sorted(p.stem for p in DOCS.glob("*.md")) == sorted(METHODS_PAGES)


@pytest.mark.parametrize("key", METHODS_PAGES)
def test_each_page_has_one_title_absolute_links_and_no_html(key: str) -> None:
    page = _page(key)
    lines = page.splitlines()
    assert lines[0].startswith("# ")
    outside_code = re.sub(r"```.*?```", "", page, flags=re.S)
    assert len(re.findall(r"^# ", outside_code, re.M)) == 1
    assert not re.search(r"<[a-zA-Z/][^>]*>", re.sub(r"`[^`]*`", "", outside_code))
    for target in re.findall(r"\]\(([^)]+)\)", page):
        assert target.startswith("https://"), target


@pytest.mark.parametrize("key", METHODS_PAGES)
def test_each_page_closes_with_the_same_section_and_names_the_code_for_what_it_is(key: str) -> None:
    page = _page(key)
    assert re.findall(r"^## (.+)$", page, re.M)[-1] == "More detail"
    # A site that publishes these pages has its own "Source code" link in its bar.
    assert "[Source code]" not in page


# Traffic danger points and the priority rule (risk.md), from the code's defaults.


def test_the_risk_page_quotes_the_default_points_and_rule() -> None:
    page = _page("risk")
    points, rule = RiskPoints(), FixFirst()
    g = "{:.12g}".format
    lts = " / ".join(g(points.bike_lts[level]) for level in (2, 3, 4))
    sidewalk = " / ".join(g(points.walk_no_sidewalk[band]) for band in (0, 1, 2))
    assert points.walk_no_sidewalk[3] == points.walk_no_sidewalk[4] == points.walk_no_sidewalk[2]
    assert f"| Cycling | traffic stress level 2 / 3 / 4 | {lts} |" in page
    assert f"band 0 / 1 / 2 or more | {sidewalk} |" in page
    assert f"speed limit of {g(points.fast_mph)} mph or more | +{g(points.fast)} |" in page
    assert f"among the {_pct(points.drop_off_share)} of streets" in page
    assert f"| +{g(points.drop_off)} |" in page
    crossing = [points.crossing_band[band] for band in range(5)]
    assert crossing == list(range(5))
    assert "| Both | the band of the road crossed | 0 to 4 |" in page
    assert f"{g(points.wide_lanes)} or more lanes to cross | +{g(points.wide)} |" in page
    assert f"band 1 or more | +{g(points.unmarked)} |" in page
    assert f"| Both | a signal | the total × {g(points.signal_factor)} |" in page
    assert (
        f"**Priority:** {g(rule.min_points)} or more traffic danger points, used by at least "
        f"{g(rule.min_people)} people."
    ) in " ".join(page.split())
    assert f"{g(rule.busy_points)} or more points is also priority when at least" in page
    assert (rule.busy_people, rule.min_share) == (50, None)
    assert rule.busiest_share is None  # the page's rule has no busiest-share clause


def test_the_risk_pages_worked_example_adds_up() -> None:
    page = _page("risk")
    points, rule = RiskPoints(), FixFirst()
    g = "{:.12g}".format
    # Main Street: band 2, 35 mph, four lanes; 40 children cross it unmarked.
    crossing = points.crossing_band[2] + points.fast + points.wide + points.unmarked
    assert f"| **Total** | **{g(crossing)}** |" in page
    assert f"40 × {g(crossing)} = {g(40 * crossing)}" in page
    signalled = crossing * points.signal_factor
    assert f"{g(crossing)} × {g(points.signal_factor)} = {g(signalled)} points" in page
    assert crossing >= rule.min_points > signalled
    # 12 children on a stretch with no sidewalk, plus drop-off traffic.
    street = points.walk_no_sidewalk[2] + points.fast
    assert f"| **Total** | **{g(street)}** |" in page
    dropped = street + points.drop_off
    assert f"12 × {g(dropped)} = {g(12 * dropped)}" in page
    assert dropped >= rule.min_points and 12 >= rule.min_people


# The routes page's worked example (routes.md), and the barriers page's (barriers.md).

LENGTHS = {"a": 620.0, "b": 680.0, "c": 640.0, "school_street": 80.0}
EDGES: dict[str, Mapping[str, str]] = {
    "a": {"highway": "tertiary", "pedestrian_status": "supported"},
    "b": {"highway": "residential", "pedestrian_status": "unknown"},
    "c": {"highway": "tertiary", "pedestrian_status": "unknown"},
    "school_street": {"highway": "residential", "pedestrian_status": "unknown"},
}
# Each route's links, turns, and unmarked collector crossings.
ROUTES = {
    "A": (("a", "school_street"), 1, 0),
    "B": (("b", "school_street"), 3, 1),
    "C": (("c", "school_street"), 1, 0),
}
HOME_TO_STREET_M = 30.0
CHILDREN = 6


def _profile(name: str) -> WalkBroachProfile:
    profile = presets.load("walk", name).profile()
    assert isinstance(profile, WalkBroachProfile)
    return profile


def _metres(profile: WalkBroachProfile, links: Sequence[str], turns: int, collector: int) -> float:
    """A route's cost as metres of plain walking, by the model's terms."""
    along = sum(LENGTHS[e] * (1 + link_share(profile, EDGES[e], 0.0)) for e in links)
    return (
        along
        + turns * profile.metres("turns")
        + collector * profile.metres("unmarked_collector_crossings")
    )


def _minutes(profile: WalkBroachProfile, metres: float) -> float:
    return metres / profile.speed_mps / 60


def _shares(profile: WalkBroachProfile) -> dict[str, float]:
    """Each route's share of the home's trips, after the near-best bound."""
    found = {
        name: Alternative(
            "school",
            links,
            sum(LENGTHS[e] for e in links),
            sum(LENGTHS[e] for e in links) / profile.speed_mps,
            _metres(profile, links, turns, collector) / profile.speed_mps,
        )
        for name, (links, turns, collector) in ROUTES.items()
    }
    best = min(a.cost_s for a in found.values())
    kept = bound_to_best({"home": tuple(found.values())}, {"home": best}, settings=ChoiceSettings())
    alternatives = kept["home"]
    shares, _ = path_size_probabilities(
        alternatives,
        edge_lengths=LENGTHS,
        logit_scale_s=profile.logit_scale_s,
        path_size_exponent=profile.coefficients["ln_path_size"],
    )
    names = {a: n for n, a in found.items()}
    return {names[a]: share for a, share in zip(alternatives, shares, strict=True)}


def test_the_near_best_bound_is_the_pages() -> None:
    settings = ChoiceSettings()
    assert (settings.maximum_cost_gap_s, settings.maximum_cost_ratio) == (60.0, 1.10)
    assert "by a minute, or by\n10%, whichever is less" in _page("routes")


def test_the_routes_pages_feature_costs_for_a_child() -> None:
    page = _page("routes")
    child = _profile("broach-2016-child")
    busy = 1 + link_share(child, EDGES["a"], 0.0)
    bare = 1 + link_share(child, EDGES["c"], 0.0)
    assert f"| A meter along a collector or busier road | {busy:.2f} m |" in page
    assert f"| A meter along such a road with no known sidewalk | {bare:.2f} m |" in page
    assert f"| A turn | {child.metres('turns'):.0f} m more |" in page
    collector = child.metres("unmarked_collector_crossings")
    arterial = child.metres("unsignalised_arterial_crossings")
    assert f"no marked crosswalk | {collector:.0f} m more |" in page
    assert f"arterial road with no signal | {arterial:.0f} m more |" in page
    assert f"At a child's {child.speed_mph:.12g} mph, {child.speed_mps * 60:.0f} m takes a" in page


def test_the_routes_pages_worked_example_for_a_child() -> None:
    page = _page("routes")
    child = _profile("broach-2016-child")
    rows = {"A": "A, main road", "B": "B, quiet streets", "C": "C, no sidewalks"}
    for name, (links, turns, collector) in ROUTES.items():
        length = sum(LENGTHS[e] for e in links)
        metres = _metres(child, links, turns, collector)
        clock = _one(_minutes(child, length))
        cost = _one(_minutes(child, metres))
        assert f"| {rows[name]} | {clock} | {metres:,.0f} m | {cost} |" in page, name
    shares = _shares(child)
    assert sorted(shares) == ["A", "B"]  # C costs too much to get trips
    assert f"| A, main road | {_pct(shares['A'])} |" in page
    assert f"| B, quiet streets | {_pct(shares['B'])} |" in page
    gap = _minutes(child, _metres(child, *ROUTES["B"])) - _minutes(
        child, _metres(child, *ROUTES["A"])
    )
    assert f"but only\n  {_one(gap)} route-cost minutes more than A" in page
    # A minute of route cost is worth about a third of the weight.
    assert abs(math.exp(-60 / child.logit_scale_s) - 1 / 3) < 0.05
    # The home: time limit, weighted trips and what goes on each route.
    trip = LENGTHS["a"] + LENGTHS["school_street"] + HOME_TO_STREET_M
    assert f"takes {_one(_minutes(child, trip))} minutes by the clock" in page
    curve = decay.load("walk-school-5-10")
    factor = float(curve.factor([trip])[0])
    expected = CHILDREN * factor
    assert f"the trip is {trip:.0f} m, {trip / 1609.344:.2f} miles. About {_pct(factor)}" in (
        " ".join(page.split())
    )
    assert f"{CHILDREN} × {factor:.2f} = {_one(expected)} weighted trips" in " ".join(page.split())
    assert (
        f"{_one(expected * shares['A'])} of them go on route A's streets and "
        f"{_one(expected * shares['B'])} on route B's"
    ) in " ".join(page.split())


def test_the_routes_pages_worked_example_for_an_adult() -> None:
    page = " ".join(_page("routes").split())
    adult = _profile("broach-2016")
    costs = {n: _one(_minutes(adult, _metres(adult, *route))) for n, route in ROUTES.items()}
    assert (
        f"At {adult.speed_mph:.12g} mph, A costs {costs['A']} route-cost minutes, "
        f"C {costs['C']} and B {costs['B']}."
    ) in page
    shares = _shares(adult)
    assert sorted(shares) == ["A", "C"]  # B is past the near-best bound
    assert f"share the trips, {_pct(shares['A'])} and {_pct(shares['C'])}" in page


def test_the_routes_pages_travel_survey_shares() -> None:
    page = " ".join(_page("routes").split())
    curve = decay.load("walk-school-5-10")
    quarter, half, mile = (float(f) for f in curve.factor([402.336, 804.672, 1609.344]))
    assert (
        f"about {_pct(quarter)} of trips are at least a quarter mile long, {_pct(half)} at "
        f"least half a mile and {_pct(mile)} at least a mile"
    ) in page
    assert f"about {half:.2f} of a trip, a child a mile away as {mile:.2f}" in page


def test_the_barriers_pages_worked_example() -> None:
    page = " ".join(_page("barriers").split())
    child = _profile("broach-2016-child")
    turn, arterial = child.metres("turns"), child.metres("unsignalised_arterial_crossings")
    assert f"a turn counts as {turn:.0f} m more and crossing an arterial" in page
    assert f"without a signal as {arterial:.0f} m more" in page
    direct = _minutes(child, 500 + turn + arterial)
    by_signal = _minutes(child, 800 + 3 * turn)
    treated = _minutes(child, 500 + turn)
    saved = direct - treated
    assert (
        f"| D, direct | 500 m | 1 turn, crosses the arterial with no signal | {_one(direct)} |"
        in (page)
    )
    assert f"| E, by the signal | 800 m | 3 turns, crosses at the signal | {_one(by_signal)} |" in (
        page
    )
    assert direct < by_signal
    assert f"D now costs {_one(treated)} route-cost minutes, {_one(saved)} less" in page
    trip = 530.0
    factor = float(decay.load("walk-school-5-10").factor([trip])[0])
    expected = CHILDREN * factor
    assert f"The trip is {trip:.0f} m, {trip / 1609.344:.2f} miles. About {_pct(factor)}" in page
    assert f"{CHILDREN} × {factor:.2f} = {_one(expected)} weighted trips" in page
    said = (
        f"Saved: {_one(expected)} weighted trips × {_one(saved)} minutes, about "
        f"{_one(expected * saved)} route-cost minutes ({_one(float(_one(expected)) * float(_one(saved)))} "
        "from the rounded figures)."
    )
    assert said in page
    # A sidewalk on the routes page's road without one.
    sidewalk = dict(EDGES["c"], pedestrian_status="supported")
    fixed = _minutes(
        child,
        LENGTHS["c"] * (1 + link_share(child, sidewalk, 0.0))
        + LENGTHS["school_street"]
        + child.metres("turns"),
    )
    before = _minutes(child, _metres(child, *ROUTES["C"]))
    best = _minutes(child, _metres(child, *ROUTES["A"]))
    assert f"from {_one(before)} to {_one(fixed)} route-cost minutes" in page
    assert f"Route A still costs {_one(best)}" in page and best < fixed
