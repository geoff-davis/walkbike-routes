"""Risk factors as data, and the one place they are put into words.

Scoring (``exposure_streets``, ``exposure_crossings``) gives each place its
factors: a code, the points it adds, and the settings or names its wording
needs.  :func:`factors_text` turns them into the sentence the lists print,
and :func:`factors_json` into the ``factors`` column saved beside it, so the
words can be made again later without scoring again.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from walkbike_routes.analysis.exposure_rules import BAND_WORDS, percent, signal_words, tidy

# The factor codes.  A street walked or cycled along:
BIKE_LTS = "bike_lts"  # level: its traffic stress, 1 to 4
NO_SIDEWALK = "no_sidewalk"  # band, counted: its traffic, and whether from a count
FAST = "fast"  # mph: the speed limit at or over which a street or road is fast
DROP_OFF = "drop_off"  # share: the busiest share of streets for car trips here
# A road crossed:
CROSSING_ROAD = "crossing_road"  # road: the road's name, at a junction; no points
CROSSING_BAND = "crossing_band"  # band, counted
WIDE = "wide"  # lanes: the lanes at or over which a crossing is wide
UNMARKED = "unmarked"  # unknown: true when no crossing is mapped, so the paint is not known
SIGNAL = "signal"  # factor: what a signal multiplies the points by; no points of its own

# Plain words for each factor, so a reader can see why a place has its points.
TRAFFIC_WORDS = BAND_WORDS
# Each level says who it suits, so a reader need not know the scale (bsc#227).
STRESS_WORDS = {
    1: "low traffic stress for cycling (level 1 of 4: suits children)",
    2: "some traffic stress for cycling (level 2 of 4: suits most adults)",
    3: "high traffic stress for cycling (level 3 of 4: suits confident adults)",
    4: "very high traffic stress for cycling (level 4 of 4: suits only the most confident adults)",
}


@dataclass(frozen=True)
class Factor:
    """One reason a place has points: its code, the points it adds, and what its words need.

    ``params`` are (name, value) pairs, so a factor can be hashed and compared:
    two places with equal factors read alike.
    """

    code: str
    points: float = 0.0
    params: tuple[tuple[str, Any], ...] = ()

    def get(self, name: str) -> Any:
        return dict(self.params)[name]


def factor(code: str, points: float = 0.0, **params: Any) -> Factor:
    return Factor(code, float(points), tuple(sorted(params.items())))


def scored(factors: Iterable[Factor]) -> tuple[float, tuple[Factor, ...]]:
    """The total of ``factors`` and those that add points; a factor adding none is not a reason."""
    kept = tuple(f for f in factors if f.points)
    return tidy(sum(f.points for f in kept)), kept


def traffic_words(band: int, counted: bool) -> str:
    """The traffic band in words, saying when it is estimated from the road type."""
    words = TRAFFIC_WORDS[min(max(band, 0), 4)]
    return words if counted else f"{words} (estimated from the road type)"


@dataclass(frozen=True)
class Wording:
    """What a study's reasons may say of it, beyond each place's own factors.

    ``own_sidewalks``: it used a city's or county's own list of sidewalks, so a
    gap is not only the map's.  ``schools``: every destination is a school, so
    the car trips to it are school drop-off.
    """

    own_sidewalks: bool = False
    schools: bool = False


PLAIN = Wording()  # words true of any study


def wording(manifest: Mapping[str, Any]) -> Wording:
    """The wording a run's reasons are drawn with, from its manifest."""
    layers = manifest.get("local_layers") or []
    destinations = manifest.get("settings", {}).get("destinations") or []
    return Wording(
        own_sidewalks=any(layer.get("kind") == "sidewalks" for layer in layers),
        schools=bool(destinations) and all(d.get("category") == "school" for d in destinations),
    )


def factor_words(item: Factor, said: Wording = PLAIN) -> str:
    """One factor's words, without its points.  What the map lacks is said to be
    unrecorded, not absent."""
    code = item.code
    if code == BIKE_LTS:
        level = item.get("level")
        return STRESS_WORDS.get(level, f"traffic stress {level}")
    if code == NO_SIDEWALK:
        recorded = "on record" if said.own_sidewalks else "recorded on the map"
        traffic = traffic_words(item.get("band"), item.get("counted"))
        return f"no sidewalk {recorded} (check on site), on a street with {traffic}"
    if code == FAST:
        return f"{item.get('mph'):.12g} mph or faster"
    if code == DROP_OFF:
        share = percent(item.get("share"))
        if said.schools:
            return f"in the top {share} of streets for school drop-off traffic"
        return (
            f"among the busiest {share} of streets for car trips to the destination "
            "(such as school drop-off)"
        )
    if code == CROSSING_BAND:
        return traffic_words(item.get("band"), item.get("counted"))
    if code == WIDE:
        return f"{item.get('lanes'):.12g} or more lanes to cross"
    if code == UNMARKED:
        if dict(item.params).get("unknown"):
            return "no crosswalk recorded on the map (check on site)"
        return "no marked crosswalk on the map"
    if code == SIGNAL:
        return f"has a signal ({signal_words(item.get('factor'))})"
    raise ValueError(f"no words for risk factor {code!r}")


def factors_text(factors: Iterable[Factor], said: Wording = PLAIN) -> str:
    """A place's factors as the sentence its list prints.

    Each factor with points reads "words (+points)"; a signal adds what it does
    to them, and a junction's road leads: "crossing Main Street: ...".
    """
    items = list(factors)
    lead = "".join(f"crossing {f.get('road')}: " for f in items if f.code == CROSSING_ROAD)
    parts = [f"{factor_words(f, said)} (+{f.points:.12g})" for f in items
             if f.code not in {CROSSING_ROAD, SIGNAL} and f.points]  # fmt: skip
    parts += [factor_words(f, said) for f in items if f.code == SIGNAL]
    return lead + "; ".join(parts)


def reasons(row: Mapping[Any, Any], said: Wording) -> str:
    """A saved place's factors in words: made again from its ``factors`` column,
    so a run scored before a change of wording reads as a new one would.

    A run saved before that column keeps the words it was saved with.
    """
    saved = row.get("factors")
    if isinstance(saved, str) and saved:
        return factors_text(factors_from_json(saved), said)
    return str(row["risk_factors"])


def factors_json(factors: Iterable[Factor]) -> str:
    """A place's factors for the ``factors`` column: a JSON list of
    ``{"code", "points", "params"}``, in the order they read; "[]" for none."""
    return json.dumps(
        [{"code": f.code, "points": f.points, "params": dict(f.params)} for f in factors],
        sort_keys=True,
    )


def factors_from_json(text: str) -> tuple[Factor, ...]:
    """The factors :func:`factors_json` wrote."""
    rows: list[Mapping[str, Any]] = json.loads(text) if text else []
    return tuple(factor(r["code"], r["points"], **r.get("params", {})) for r in rows)
