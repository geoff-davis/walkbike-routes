"""A run's outputs, made safe to publish on a public site.

``export_site`` writes ``site/`` in a run folder: ``site.json`` and the files
it names, the joint map, each destination's, and the plain-language methods
pages.  The format is ``docs/site-export.md``; a site reads only the files
``site.json`` names.  A study is exported only when its config sets
``site.publish``, and the map leaves out the crash layers, which come from
crash records.
"""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import pandas as pd

from walkbike_routes.analysis.exposure_lists import ALL_DESTINATIONS
from walkbike_routes.report import text
from walkbike_routes.report.map import read_summary, site_maps
from walkbike_routes.report.scoring import Scored, score
from walkbike_routes.report.tables import _first, _spots

VERSION = 1
FOLDER = "site"
PLACE_FILES = (("street", "exposure_streets.parquet"), ("crossing", "exposure_crossings.parquet"))
AS_PROVIDED = "Data used as provided by each source, without warranty."
JOINT_MAP = "map.html"
# Names a destination's own map may not take, compared without case (a site may
# sit on a disk that ignores it): the joint map's, and the page a web server
# shows for a folder.  Such a destination's map is ``destination.<id>.html``,
# which no id can collide with, as an id has no dots.
RESERVED_NAMES = ("map", "index")
# The methods pages, docs/methods/<key>.md, shipped in the package (docs/ is
# not); a test checks the copies match.  A site publishes them as Markdown.
METHODS = "methods"
METHODS_PAGES = ("index", "routes", "risk", "barriers", "data")


class ExportError(ValueError):
    """A run that cannot be exported for a site."""


def export_site(out: Path, *, offline: bool = False) -> Path:
    """Write ``site/site.json``, ``site/map.html`` and each destination's map for a
    finished run; return the JSON path."""
    manifest = json.loads((out / "manifest.json").read_text())
    settings = manifest.get("settings") or {}
    site = settings.get("site") or {}
    if not site.get("publish"):
        raise ExportError(
            "site.publish is not set in the study config: a study is exported for a public "
            "site only once its author sets it (see docs/site-export.md)"
        )
    summary = read_summary(out)
    if summary.empty:
        raise ExportError("the run has no destinations to export")
    # Worked out from this run's own files, not read from any left in the folder.
    scored = score(out, manifest)
    destinations = [
        {"id": str(d["id"]), "name": str(d["name"]), "kind": d.get("category")}
        for d in settings.get("destinations", [])
    ]
    # The maps link to each other by these names (their Destination menus).
    files = {d["id"]: page_name(d["id"]) for d in destinations}
    joint, own = site_maps(out, files, JOINT_MAP, offline=offline, scored=scored)
    folder = out / FOLDER
    folder.mkdir(exist_ok=True)
    (folder / JOINT_MAP).write_text(joint)
    names = {d: files[d] for d in own}
    for destination_id, page in own.items():
        (folder / names[destination_id]).write_text(page)
    (folder / METHODS).mkdir(exist_ok=True)
    methods = {}
    for key in METHODS_PAGES:
        page = methods_page(key)
        file = f"{METHODS}/{key}.md"
        (folder / file).write_text(page, encoding="utf-8")
        methods[key] = {"file": file, "title": page_title(page)}
    found = {
        "version": VERSION,
        "study": manifest.get("study"),
        "city": site.get("city"),
        "built": str(manifest.get("written", ""))[:10],
        "draft": True,
        "synthetic": bool(manifest.get("synthetic")),
        "destinations": destinations,
        "priority": priority(out, summary, scored),
        "credits": [*manifest.get("sources", []), AS_PROVIDED],
        "files": {"map": JOINT_MAP, "destinations": names, "methods": methods},
    }
    path = folder / "site.json"
    path.write_text(json.dumps(found, indent=2, ensure_ascii=False) + "\n")
    return path


def methods_page(key: str) -> str:
    """A methods page's Markdown, as shipped in the package."""
    return (
        resources.files("walkbike_routes.report")
        .joinpath(METHODS, f"{key}.md")
        .read_text(encoding="utf-8")
    )


def page_title(page: str) -> str:
    """A Markdown page's title: its first line, a ``# `` heading."""
    first = page.split("\n", 1)[0]
    if not first.startswith("# "):
        raise ExportError(f"a methods page must start with its # title, not {first!r}")
    return first[2:].strip()


def page_name(destination_id: str) -> str:
    """The file name of a destination's own map in ``site/``."""
    if destination_id.lower() in RESERVED_NAMES:
        return f"destination.{destination_id}.html"
    return f"{destination_id}.html"


def priority(out: Path, summary: pd.DataFrame, scored: Scored) -> list[dict[str, Any]]:
    """The priority places of each mode's main route model, worst first.

    With several destinations these are the joint lists, every destination's
    routes added up; with one, that destination's own.  The lists are the
    run's :func:`~walkbike_routes.report.scoring.score`.
    """
    together = out / ALL_DESTINATIONS
    first = str(summary.destination_id.iloc[0])
    found: list[dict[str, Any]] = []
    for mode in ("walk", "bike"):
        rows = summary[summary["mode"].astype(str).eq(mode)]
        if rows.empty:
            continue
        run = f"{mode}-{rows.preset.iloc[0]}"
        joint = any(together / run / name in scored for _, name in PLACE_FILES)
        base = together if joint else out / first
        places: list[tuple[float, dict[str, Any]]] = []
        for kind, name in PLACE_FILES:
            path = base / run / name
            if path not in scored:
                continue
            table = _first(scored[path])
            for row, spot in zip(table.to_dict("records"), _spots(table), strict=True):
                places.append(
                    (
                        float(row["exposure"]),
                        {
                            "mode": mode,
                            "tag": text.tag(kind, int(row["rank"])),
                            "where": str(row["label"]),
                            "why": str(row["risk_factors"]),
                            "people": round(float(row["people"])),
                            "at": None if spot is None else [round(spot[0], 5), round(spot[1], 5)],
                        },
                    )
                )
        places.sort(key=lambda p: -p[0])
        found += [place for _, place in places]
    return found
