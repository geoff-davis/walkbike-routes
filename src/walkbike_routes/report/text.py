"""Words and number formats shared by the report and the maps.

Both read the same run, so a figure or a phrase that appears in both is made
here once: a place's people are "12" in the report's table and on the map.
"""

from __future__ import annotations

import functools
import json
import math
import re
from collections.abc import Iterable, Mapping
from typing import Any

# NO_DECAY, decayed, flow_noun and unit_words word the scored lists' tier reasons,
# so they live with scoring's code (see report/cache.py); still importable from here.
from walkbike_routes.analysis.exposure_rules import NO_DECAY as NO_DECAY
from walkbike_routes.analysis.exposure_rules import (
    ExposureRules,
    FixFirst,
    fix_first_rule,
    signal_words,
)
from walkbike_routes.analysis.exposure_rules import decayed as decayed
from walkbike_routes.analysis.exposure_rules import flow_noun as flow_noun
from walkbike_routes.analysis.exposure_rules import unit_words as unit_words

SYNTHETIC = "Made-up town: every street, home and person here is invented; nothing is real."
# OpenStreetMap's road classes in the names given to roads with none, and what a reader
# sees: the names themselves stay as scored, since places are joined by them.
_UNNAMED = (
    (re.compile(r"\bunnamed (?:motorway|trunk|primary|secondary|tertiary) link\b"),
     "unnamed ramp or connecting road"),
    (re.compile(r"\bunnamed service\b(?! road)"), "unnamed service road"),
)  # fmt: skip

LOWER_BAR = "a quarter of one for a signal, marked crosswalk or bike lane"
OLDER_RUN = "A run saved without that figure counts everyone whose route gets cheaper."


def place_name(label: str) -> str:
    """A place's label as a reader sees it, with road classes in plain words."""
    for found, said in _UNNAMED:
        label = found.sub(said, label)
    return label


NOT_COUNTS = "Flows show where trips would go, not how many happen: they are not counts."
# Printed at the top of every report and map until the outputs are ready to share.
DRAFT = "Draft: still being checked; treat every figure as provisional."

MODES = ("walk", "bike", "car")  # the order modes are listed in, everywhere
MODE_NAMES = {"walk": "Walking", "bike": "Cycling", "car": "Driving"}
MAP_MODE_NAMES = {**MODE_NAMES, "bike": "Biking"}  # on the maps, as on the site's crash map
MODE_VERBS = {"walk": "walk", "bike": "cycle", "car": "drive"}
FIX_FIRST, WATCH = "priority", "watch"


def homes_counted(study: Mapping[str, Any], destination_id: str) -> str:
    """Whose homes count for a destination, in words; "" when it has no area of its own.

    "in the Blach attendance area", "nearer by street to it than to Hill High
    School", or both. With neither, every home within reach counts, and there
    is no area to take a share of.  ``study`` is the run's settings as its
    manifest records them, so the words are made when the report is drawn.
    """
    destinations = list(study.get("destinations") or ())
    found = [d for d in destinations if str(d["id"]) == destination_id]
    if not found:
        return ""
    destination = found[0]
    parts = []
    outline = destination.get("outline")
    if outline is not None and outline["limits"]:
        name = str(outline["name"])
        parts.append(f"in the {name[0].lower() + name[1:] if name == 'Attendance area' else name}")
    elif destination.get("serves") is not None:
        parts.append("in the area it serves")
    if nearest := destination.get("nearest"):
        others = [str(d["name"]) for d in destinations
                  if d.get("nearest") == nearest and d["id"] != destination["id"]]  # fmt: skip
        listed = others[0] if len(others) == 1 else ", ".join(others[:-1]) + " or " + others[-1]
        parts.append(f"nearer by street to it than to {listed}")
    return ", ".join(parts)


def mode_rank(mode: str) -> int:
    """Where a mode sorts: walking, cycling, driving, then any other."""
    return MODES.index(mode) if mode in MODES else len(MODES)


def title(destination: str, study: str) -> str:
    return destination if not study or study == destination else f"{destination}, {study}"


def number(value: float | None, places: int = 0) -> str:
    """A figure with thousands separators; ``–`` when missing; no trailing ``.0``."""
    if value is None or not math.isfinite(value):
        return "–"
    text = f"{value:,.{places}f}"
    return text[:-2] if places == 1 and text.endswith(".0") else text


def people(value: float | None) -> str:
    """A whole number of people; a part of one person is "fewer than 1", not 0."""
    if value is None or not math.isfinite(value):
        return "–"
    if 0 < value < 0.5:
        return "fewer than 1"
    return f"{value:,.0f}"


def points(value: float | None) -> str:
    """Traffic danger points as set, however fine: 0.75 is not "0.8"."""
    return "–" if value is None or not math.isfinite(value) else f"{value:.12g}"


def percent(share: float) -> str:
    """A share as a whole percentage; a sliver is "under 1%", not "0%"."""
    return "under 1%" if 0 < share < 0.01 else f"{share:.0%}"


def length(metres: float) -> str:
    """A street's length: metres to the nearest ten, or kilometres."""
    if metres >= 1000:
        return f"{metres / 1000:.1f} km"
    return f"{max(round(metres, -1), 10):.0f} m"


def minutes(value: float | None) -> str:
    """Minutes to one decimal, kept even when it is ".0": a column of times lines up."""
    return "–" if value is None or not math.isfinite(value) else f"{value:,.1f}"


def capital(text_: str) -> str:
    return text_[:1].upper() + text_[1:]


def flow_heading(unit: str, is_decayed: bool) -> str:
    """The heading over a place's flow: who is counted there."""
    return "Weighted trips" if is_decayed else capital(unit)


def flow_words(unit: str, is_decayed: bool) -> str:
    """What a place's flow counts, as a phrase: "12 <flow_words>"."""
    return f"weighted trips by {unit}" if is_decayed else unit


def from_each(value: object, labels: Mapping[str, str]) -> str:
    """Each destination's people at a place and its share: "Egan 12 (60%); Almond 8 (40%)"."""
    if not isinstance(value, str) or not value:
        return ""
    found = {str(d): float(v) for d, v in json.loads(value).items()}
    total = sum(found.values())
    if total <= 0:
        return ""
    if len(found) == 1:  # all from one place: its name says so
        only = next(iter(found))
        return labels.get(only, only)
    return "; ".join(
        f"{labels.get(d, d)} {people(v)} ({percent(v / total)})" for d, v in found.items()
    )


MAP_WATCH_ROWS = 10


def on_map(row: Mapping[Any, Any]) -> bool:
    """Whether the map draws a place: every priority place and the first
    ``MAP_WATCH_ROWS`` watch places."""
    return str(row["tier"]) == FIX_FIRST or int(row["tier_rank"]) <= MAP_WATCH_ROWS


def tag(kind: str, rank: int) -> str:
    """A place's short name, the same on the map and in the report: S3, C1."""
    return f"{'S' if kind.startswith('street') else 'C'}{rank}"


def how_to_read(rules: ExposureRules) -> str:
    """How the exposure lists are made and tiered, with the run's own rule; printed once."""
    return (
        "Where a walking or cycling route runs along or across traffic, the place gets traffic "
        "danger points for each factor it has: traffic, speed, lanes, a missing sidewalk, an "
        "unmarked crossing, and drop-off traffic. A signal at a crossing: "
        f"{signal_words(rules.points.signal_factor)}. Places are ranked by flow × traffic "
        "danger points, "
        f"priority places first. {fix_first_rule(rules.fix_first)} Every other place with "
        "points is “watch”. Points come from the systemic safety guides and the level "
        "of traffic stress; they are not crash rates, and flows are potential, not counts."
    )


# The older name, used by the maps' data.
exposure_note = how_to_read


def standard_reason(rule: FixFirst) -> bool:
    """Whether every priority place is one for the same reason: its points and its people."""
    return rule.busiest_share is None


def listed(names: list[str]) -> str:
    """Names in a sentence: "a", "a and b", "a, b and c"."""
    if len(names) <= 1:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"


def count(n: int, one: str, many: str | None = None) -> str:
    """A count with its noun: "1 street", "3 streets"."""
    return f"{n:,} {one if n == 1 else many or one + 's'}"


ROUTE_COST_SAVED = "Route-cost min saved"
REPO = "https://github.com/geoff-davis/walkbike-routes"
# The docs folder as GitHub shows it; a page there is f"{DOCS}/<file>".
DOCS = f"{REPO}/blob/main/docs"
METHODS_DOC = f"{DOCS}/routing-methods.md"
ROUTE_COST_DOC = f"{METHODS_DOC}#route-cost-minutes"
# The plain-language methods pages (docs/methods/), which a site also publishes.
METHODS_PAGES = f"{DOCS}/methods"
HOW_MAPS_DOC = f"{METHODS_PAGES}/index.md"
RISK_DOC = f"{METHODS_PAGES}/risk.md"
PRIORITY_DOC = f"{RISK_DOC}#step-3-priority-and-watch"
BARRIERS_DOC = f"{METHODS_PAGES}/barriers.md"
EXPECTED_TRIPS_DOC = f"{METHODS_PAGES}/routes.md#step-3-adding-it-up"
# How bike-safety-ca's crash model finds the risky intersections a map can draw.
FORECAST_DOC = "https://github.com/geoff-davis/bike-safety-ca/blob/main/docs/forecasting_model.md"
# And how it picks the stand-out corners (more crashes than similar corners).
UNUSUAL_DOC = f"{FORECAST_DOC}#56-more-crashes-than-similar-corners"
# The demo town's credit.  A run made before the line lost its module's name stored
# the old one in its manifest; a map, report or export rebuilt from that run shows
# the line as it is written now (:func:`credits`).
DEMO_CREDIT = "Made-up demo town: no real streets, homes or people"
_REWORDED_CREDITS = {
    "Made-up demo town (walkbike_routes.demo): no real streets, homes or people": DEMO_CREDIT,
}


def credits(manifest: dict[str, Any]) -> list[str]:
    """A run's stored credit lines, as readers see them now."""
    return [_reworded(str(s)) for s in manifest.get("sources", [])]


def _reworded(line: str) -> str:
    """The line in today's words, without the ids of hand corrections older runs stored."""
    line = _REWORDED_CREDITS.get(line, line)
    plain, n = re.subn(r"(?:, )?\boverride [A-Za-z0-9_-]+", "", line)
    if not n or not line.startswith("Traffic counts: "):
        return line
    by_hand = (
        f"corrected by hand at {n} place{'' if n == 1 else 's'}, "
        "to another published count or an estimate from the type of road"
    )
    if re.match(r"Traffic counts:\s*\(", plain):  # no published source was used besides
        return f"Traffic counts: {by_hand}"
    return f"{plain.replace(': , ', ': ')}; {by_hand}"


# The credit of each crash layer a map draws, by the layer's name in a site export.
# A reader of a map does not know the repository's name (bike-safety-ca), so what a
# map shows calls it the crash model and credits it by its site.
CRASH_CREDITS = {
    "forecast": "Risky intersections: the crash model on bikesafetyca.org, its expected bike "
    "crashes at each intersection, from police-recorded crashes",
    "recorded": "Recorded bike crashes: crashes in police reports",
    "unusual": "More crashes than similar intersections: the crash model on bikesafetyca.org, the "
    "intersections with more police-recorded bike crashes than a similar one would usually have",
}
# Whose records the crash layers are made from, credited after the layers on any map
# that draws one: the crash files a study names are exports of these two (the layout
# ``walkbike_routes.switrs`` reads), and bike-safety-ca builds its crash model from them.
CRASH_RECORD_CREDITS = (
    "Crash records: Transportation Injury Mapping System (TIMS), Safe Transportation "
    "Research and Education Center, University of California, Berkeley",
    "Crash records: California Crash Reporting System (CCRS), California Highway Patrol, "
    "via data.ca.gov",
)
# How to read a map and its lists, with pictures (docs/using-the-maps.md).
GUIDE_DOC = f"{DOCS}/using-the-maps.md"
# Every number the routing rests on (docs/assumptions.md): a route model's own text
# calls it "the list of assumptions", and a map or report links it beside that text.
ASSUMPTIONS_DOC = f"{DOCS}/assumptions.md"
ASSUMPTIONS_LINK = "List of assumptions"
# The links a map's page reads from its data (``D.docs``), by name.
MAP_DOCS = {
    "guide": GUIDE_DOC,
    "assumptions": ASSUMPTIONS_DOC,
    "maps": HOW_MAPS_DOC,
    "risk": RISK_DOC,
    "barriers": BARRIERS_DOC,
    "forecast": FORECAST_DOC,
    "unusual": UNUSUAL_DOC,
}
# Each shipped route model's section of the methods page, by mode and name;
# "*" stands for any name of the mode not listed.
MODEL_SECTIONS = {
    "walk/broach-2016": "walking-broach-2016",
    "walk/broach-2016-child": "walking-broach-2016",
    "walk/broach-2016-sidewalks": "walking-broach-2016",
    "walk/shortest": "walking-shortest-distance-walkshortest",
    "bike/broach-2011": "cycling-broach-gliebe-and-dill-2011",
    "bike/broach-2011-child": "cycling-broach-gliebe-and-dill-2011",
    "bike/broach-2011-lanes": "cycling-broach-gliebe-and-dill-2011",
    "bike/broach-2011-commute": "cycling-broach-gliebe-and-dill-2011",
    "bike/furth": "cycling-furths-level-of-traffic-stress-bikefurth",
    "bike/shortest": "cycling-shortest-distance-bikeshortest",
    "car/*": "driving-car",
}


def model_doc(mode: str, name: str) -> str:
    """Where to read how a route model works: its section, or the methods page."""
    section = MODEL_SECTIONS.get(f"{mode}/{name}") or MODEL_SECTIONS.get(f"{mode}/*")
    return f"{METHODS_DOC}#{section}" if section else METHODS_DOC


ROUTE_COST = (
    "Route cost is what the route model keeps low: travel time plus extra minutes for "
    "traffic stress, crossings and turns (often called generalized cost)"
)
UNCONNECTED = (
    "homes with no route on the map: for example, on a one-way street the map does not lead out of"
)


def key_terms(
    rules: ExposureRules, any_decayed: bool, route_cost: bool = False
) -> list[tuple[str, str]]:
    """The few terms a reader needs before the lists, with the run's own rule."""
    rule = fix_first_rule(rules.fix_first).removeprefix("Priority: ")
    terms = [
        (
            "Traffic danger points",
            "A score for how much traffic danger a street or crossing on a route has. Each "
            "factor adds points: traffic, speed, lanes to cross, a missing sidewalk, an "
            "unmarked crossing, cycling stress, drop-off traffic. A signal at a crossing: "
            f"{signal_words(rules.points.signal_factor)}. The values are under “Traffic "
            "danger points used”; they are not crash rates.",
        )
    ]
    if any_decayed:
        terms.append(
            (
                "Weighted trips",
                "How many trips a street or crossing would carry if people here traveled as "
                "far as people do nationally. Each home counts at the usual share of trips of "
                "its length, so the figure is lower than the "
                "number who can get there. A street's figure is at its busiest point. It "
                "shows where trips would go; it is not a count.",
            )
        )
    terms += [
        ("Priority", f"A place with {rule} These are the places this report lists first."),
        ("Watch", "Every other place with traffic danger points."),
        (
            "S1, C1",
            "A street (S) or crossing (C), numbered by flow × traffic danger points, highest first: "
            "priority places first, then the rest. The map uses the same labels.",
        ),
    ]
    if route_cost:
        terms.append(
            (
                "Route-cost minutes",
                "What the route model keeps low when it picks a route: clock minutes plus "
                "extra minutes for what people avoid, such as busy traffic, hills, crossings "
                "and turns. A stressful street can cost more route-cost minutes than a longer "
                "calm one. Barriers are ranked by the route-cost minutes they save. Also "
                "called generalized cost.",
            )
        )
    return terms


FLOW_MEANING = (
    "How many people's routes use each street, if everyone within reach made the trip: "
    "potential flow, not a count."
)
MODEL_RULES = (
    "The rules used to pick each route: how much extra each preset charges for busy "
    "streets, hills, crossings and turns. Each has its source in Method."
)
# Terms readers may not know, defined on hover wherever they appear in report
# or map text (phrases match whole words, ignoring case; keys are lower case).
GLOSSARY: dict[str, str] = {
    "traffic stress": "Level of traffic stress (LTS): how stressful a street is to cycle "
    "on, from 1 (calm enough for children) to 4 (only the most confident adults ride there), judged from "
    "its speed limit, lanes, traffic and bike lanes.",
    "traffic danger points": "How much traffic danger a place has: points for traffic, "
    "speed, lanes to cross, a missing sidewalk or crosswalk, cycling stress and drop-off "
    "traffic, added up. Not a crash rate.",
    "drop-off": "Car trips to the destination, such as parents dropping children at "
    "school. The streets busiest with these trips get extra points; Traffic danger points "
    "used gives the rule.",
    "potential flow": "How many people would use a street if everyone within reach made "
    "the trip by the route the model picks. Not a count of people seen there.",
    "route-cost minutes": ROUTE_COST.replace(" (often called generalized cost)", "")
    + ", in minutes. Also called generalized cost.",
    "generalized cost": ROUTE_COST.replace(" (often called generalized cost)", "") + ".",
    "route model": MODEL_RULES,
    "route-choice model": MODEL_RULES,
    "uncalibrated": "Not fitted to observed trips by the people or in the place studied. "
    "The values may come from published studies or be set by hand; Method explains each "
    "route model.",
    "distance-decay": "How fast trips fall off with distance: the national share of "
    "trips of each length, used to weight homes by how far away they are.",
    "watch": "A place with traffic danger points that does not meet the priority threshold.",
    "flow": FLOW_MEANING,
    "flows": FLOW_MEANING,
    "path-size logit": "A way of sharing each home's trips among several near-best "
    "routes, so routes that overlap a lot are not counted as separate choices.",
    "catchment": "The homes counted for a destination: everyone within the longest trip "
    "counted, or every home connected to it.",
    "decayed": "Weighted by the national share of trips of that length, so far-away "
    "homes count for less.",
    "turn-aware": "Counting the time lost at each turn as well as along each street.",
    "osrm": "Open Source Routing Machine, a widely used routing engine whose car turn "
    "delays these values follow.",
    "trpmiles": "The survey's trip length in miles, measured along the routed path.",
    "stress_scale": "How many times the published traffic and crossing penalties are "
    "multiplied; 2 doubles them.",
}
GLOSS_PATTERN = re.compile(
    r"(?<![\w-])("
    + "|".join(re.escape(t) for t in sorted(GLOSSARY, key=len, reverse=True))
    + r")(?![\w-])",
    re.IGNORECASE,
)


@functools.cache
def model_tip(mode: str, name: str) -> str:
    """What a shipped route model is, for a hover note; "" if it is not shipped."""
    from walkbike_routes.costs import presets  # here, so text stays light to import

    try:
        return f"Route model: {presets.load(mode, name).title}."
    except presets.PresetError:
        return ""


@functools.cache
def model_name(mode: str, name: str) -> str:
    """A route model's short name for readers ("Children, cautious"); its own name if
    it is not shipped."""
    from walkbike_routes.costs import presets  # here, so text stays light to import

    try:
        return presets.load(mode, name).short_name
    except presets.PresetError:
        return name


def biggest_section(part: str, saved: float) -> str:
    """A whole street's single best section, in words, for its barrier row and pop-up."""
    return (
        f"Its biggest single section: {part}, saving {number(saved, 1)} route-cost minutes "
        "on its own"
    )


SAVED_FOR_EACH = "Saved for each destination"
# The all-destinations map, in each map's Destination menu, when its destinations
# are of more than one kind, or of none given.
ALL_DESTINATIONS = "All destinations"


def plural(noun: str) -> str:
    """An English noun's plural by the usual rules: "school" to "schools",
    "library" to "libraries", "bus" to "buses"; in a phrase with "of", its
    head noun: "place of worship" to "places of worship"."""
    head, of, rest = noun.partition(" of ")
    if of:
        return plural(head) + of + rest
    if noun.endswith(("s", "x", "z", "ch", "sh")):
        return noun + "es"
    if noun.endswith("y") and noun[-2:-1] not in ("a", "e", "i", "o", "u", ""):
        return noun[:-1] + "ies"
    return noun + "s"


def joint_name(kinds: Iterable[object]) -> str:
    """The combined map's one name, for its heading, the Destination menu and a
    site's links: "All schools" when every destination is of one kind, else
    "All destinations"."""
    found = {str(k).strip().lower() if k is not None else "" for k in kinds}
    if len(found) != 1 or "" in found:
        return ALL_DESTINATIONS
    return f"All {plural(found.pop())}"


def tips(
    header: tuple[str, ...], flow: str = "", models: Mapping[str, str] | None = None
) -> tuple[str, ...]:
    """What each column of a table means, for the HTML report's hover notes; "" for none.

    ``models`` gives the notes for columns named after route models.
    """
    counted = flow.lower() or "people"
    known = {
        "On the map": "The place's label on the map: S for a street, C for a crossing, "
        "numbered by rank. The link opens the map there.",
        "Traffic danger points": "How much traffic danger the place has: the sum of the "
        "factors in the next column. Not a crash rate.",
        "Length": "The length of the stretch with these traffic danger points.",
        "From each destination": "How many of the place's trips go to each destination. "
        "The place is judged on the total.",
        SAVED_FOR_EACH: "The route-cost minutes the change saves for each destination that "
        "lists it. The place is ranked on the total.",
        "Priority": "Priority or watch, and why.",
        "Longest trip counted": "The longest trip counted for this mode, in minutes.",
        "Can get there": f"Those whose route is within the longest trip counted. Left out: "
        f"{UNCONNECTED}.",
        "Share": "Can get there, as a share of everyone counted; – for a destination with "
        "no area of its own.",
        "Median minutes": "The middle travel time among those who can get there.",
        "Weighted trips": "Trips weighted by distance: each home counts at the usual share "
        "of trips of its length. Not a count.",
        "Change": "The kind of change tried at this place, on its own.",
        "Share of those counted": f"Helped, as a share of all the {counted} to this "
        "destination by this mode.",
        ROUTE_COST_SAVED: "The drop in route cost, added up over everyone, smaller gains too, in "
        f"minutes. {ROUTE_COST}, so it can fall with no change in clock time. Places are "
        "ranked by it within each kind of change.",
        "Peak flow": "The flow on the street's busiest link.",
        "Street": "A stretch of one street, named by the streets at each end.",
        "Crossing": "Where routes cross a road: all its pieces together, named after the "
        "road crossed and the nearest other street.",
        "Why it has these points": "The factors behind the traffic danger points, each with the "
        "points it adds.",
        "Place": "The street, crossing or junction where the change would go.",
        "Route model": GLOSSARY["route model"],
        "Counted": "Everyone of the counted age whose homes count for this destination (its "
        "area, as the line above the table says), whether or not they can get there; – for "
        "a destination with no area of its own.",
        "Factor": "What earns a place traffic danger points.",
        "Points": "The traffic danger points the factor adds.",
        "Mode": "How people travel: walking, cycling or driving.",
        **(models or {}),
    }
    for h in header:
        if m := re.fullmatch(r"≤ (.+) min", h):
            known[h] = f"Those whose trip takes {m.group(1)} minutes or less."
    if flow:
        known.setdefault(
            flow, f"The {counted} whose routes use the place, at its busiest point. Not a count."
        )
        known[f"{flow} helped"] = (
            f"The {counted} whose route gets at least half a route-cost minute cheaper "
            f"({LOWER_BAR}) with the "
            "change: shorter, calmer or with easier crossings. Many would use this place only once it is changed. "
            f"{OLDER_RUN}"
        )
    return tuple(known.get(h, "") for h in header)
